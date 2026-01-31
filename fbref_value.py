import requests
from bs4 import BeautifulSoup
import re
import math
import csv

CANDIDATES = ['Napoli','Beşiktaş JK','Maccabi Haifa FC','Chelsea','Liverpool','Göztepe AŞ','Újpest FC','Servette FC','SV Zulte-Waregem','Napoli','Göztepe']
USER_AGENT = {'User-Agent':'Mozilla/5.0'}

def ddg_search(query):
    url = 'https://html.duckduckgo.com/html/'
    resp = requests.post(url, data={'q': query}, headers=USER_AGENT, timeout=10)
    if resp.status_code != 200:
        return ''
    return resp.text

def find_fbref_url(team):
    q = f"fbref {team} match logs"
    html = ddg_search(q)
    soup = BeautifulSoup(html, 'html.parser')
    links = soup.find_all('a')
    # look for any url containing fbref.com (including redirect params)
    import urllib.parse
    for a in links:
        href = a.get('href','')
        if not href:
            # sometimes actual URL is in data-url or data-redirect
            href = a.get('data-url','') or a.get('data-redirect','') or ''
        # check for direct fbref links
        if 'fbref.com' in href:
            # extract a clean https url if it's a redirect param like /l/?uddg=<url>
            m = re.search(r'uddg=([^&]+)', href)
            if m:
                url = urllib.parse.unquote(m.group(1))
            else:
                url = href
            # prefer squad pages or matchlogs
            if '/squads/' in url or '/en/squads' in url:
                return url
            return url
        # fallback: also search for fbref in the anchor text
        if 'fbref' in a.get_text('').lower():
            # try to find actual url in parent
            m = re.search(r'https?://[^\s\']*fbref\.com[^\s\']*', a.get('href','') or '')
            if m:
                return m.group(0)
    return None

def fetch_team_matchlogs(team):
    url = find_fbref_url(team)
    if not url:
        return None
    # if it's a squads page, we may need to find link to match logs
    r = requests.get(url, headers=USER_AGENT, timeout=10)
    if r.status_code != 200:
        return None
    soup = BeautifulSoup(r.text, 'html.parser')
    # search for match logs links
    for a in soup.find_all('a', href=True):
        href = a['href']
        if '/matchlogs/' in href or 'Match Logs' in a.text:
            full = href if href.startswith('http') else 'https://fbref.com' + href
            return full
    # fallback: return the squads url
    return url

# parse a match logs page to get last N matches home/away goals
def parse_matchlogs(url, last_n=10):
    r = requests.get(url, headers=USER_AGENT, timeout=10)
    if r.status_code != 200:
        return None
    soup = BeautifulSoup(r.text, 'html.parser')
    # fbref often has table with id 'matchlogs_all'
    table = None
    for t in soup.find_all('table'):
        if 'match' in (t.get('id') or '').lower() or 'log' in (t.get('id') or '').lower():
            table = t
            break
    if not table:
        # look for tables with 'Result' header
        for t in soup.find_all('table'):
            ths = [th.get_text(strip=True).lower() for th in t.find_all('th')]
            if any('result' in h or 'date' in h for h in ths):
                table = t
                break
    if not table:
        return None
    rows = table.find_all('tr')
    matches = []
    for tr in rows:
        cols = [td.get_text(strip=True) for td in tr.find_all(['td','th'])]
        if not cols or len(cols) < 5:
            continue
        # heuristic: columns often include Date, Comp, Round, Venue, Opponent, Result, GF, GA
        text = ' '.join(cols).lower()
        # find result like '2-1' or '1–0'
        m = re.search(r'(\d+)[–\-](\d+)', text)
        if m:
            gf = int(m.group(1))
            ga = int(m.group(2))
            # determine venue: home if not contains 'a' or 'away'
            venue = 'H' if not re.search(r'away|a', text) or 'home' in text else 'A'
            matches.append({'GF':gf,'GA':ga,'Venue':venue})
        if len(matches) >= last_n:
            break
    return matches

# compute average GF/GA per match for team (overall and home/away)
def compute_avgs(matches):
    if not matches:
        return None
    total = len(matches)
    gf = sum(m['GF'] for m in matches)
    ga = sum(m['GA'] for m in matches)
    gf_home = sum(m['GF'] for m in matches if m['Venue']=='H')
    ga_home = sum(m['GA'] for m in matches if m['Venue']=='H')
    c_home = sum(1 for m in matches if m['Venue']=='H')
    gf_away = sum(m['GF'] for m in matches if m['Venue']=='A')
    ga_away = sum(m['GA'] for m in matches if m['Venue']=='A')
    c_away = sum(1 for m in matches if m['Venue']=='A')
    return {'avg':gf/total,'concede':ga/total,'home_avg':(gf_home/c_home if c_home else None),'home_concede':(ga_home/c_home if c_home else None),'away_avg':(gf_away/c_away if c_away else None),'away_concede':(ga_away/c_away if c_away else None)}

if __name__ == '__main__':
    teams = sorted(set(CANDIDATES))
    results = {}
    for t in teams:
        try:
            url = fetch_team_matchlogs(t)
            print('Found URL for',t, url)
            logs = parse_matchlogs(url) if url else None
            if logs:
                av = compute_avgs(logs)
                results[t] = {'logs':logs,'av':av}
                print('Parsed',len(logs),'matches ->',av)
            else:
                print('No logs parsed for',t)
        except Exception as e:
            print('Error for',t, e)

    # save diagnostic
    with open('fbref_team_stats.csv','w',newline='',encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['Team','AvgGF','Concede','HomeGF','HomeConcede','AwayGF','AwayConcede','ParsedMatches'])
        for t,v in results.items():
            av = v['av']
            writer.writerow([t,av['avg'],av['concede'],av['home_avg'],av['home_concede'],av['away_avg'],av['away_concede'],len(v['logs'])])
    print('Wrote fbref_team_stats.csv')
