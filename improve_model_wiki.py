import re
import requests
import csv
import math

DIAG = 'diagnostic_outcomes.csv'
OUT = 'improved_singles.csv'
BANKROLL = 68.89
MIN_STAKE = 1.0
MAX_SINGLE_PERCENT = 0.10

season_row_regexes = [
    re.compile(r"\|\s*2024–25\s*\|\s*[^|]*?\|\s*([0-9]+)\s*\|\s*([0-9]+)\s*\|\s*([0-9]+)\s*\|\s*([0-9]+)\s*\|\s*([0-9]+)\s*\|\s*([0-9]+)"),
    re.compile(r"\|\s*(20[0-9]{2})–([0-9]{2})\s*\|[^\n]*?\|\s*([0-9]+)\s*\|[^\n]*?\|\s*([0-9]+)\s*\|\s*([0-9]+)\s*\|\s*([0-9]+)\s*\|\s*([0-9]+)")
]


def fetch_wiki(team):
    name = team.replace(' ', '_')
    url = f'https://en.wikipedia.org/wiki/{name}'
    try:
        r = requests.get(url, timeout=10, headers={'User-Agent':'Mozilla/5.0'})
        if r.status_code == 200:
            return r.text
    except:
        return ''
    return ''


def parse_season(html):
    for reg in season_row_regexes:
        m = reg.search(html)
        if m:
            # try to extract P, GF, GA from groups
            # depending on regex, groups vary
            groups = m.groups()
            # find first occurrence of P, W, D, L, GF, GA -> we expect last groups to contain GF and GA
            nums = [int(g) for g in groups if g and g.isdigit()]
            if len(nums) >= 6:
                # heuristically: last two are GF, GA; one earlier is P
                P = nums[1]
                GF = nums[-2]
                GA = nums[-1]
                return P, GF, GA
    # fallback: search for any table row with "Season | Pos | P | W | D | L | GF | GA"
    m = re.search(r"\|\s*(?:[0-9]{4}–[0-9]{2})[^\n]*?\|\s*([0-9]+)\s*\|[^\n]*?\|[^\n]*?\|[^\n]*?\|\s*([0-9]+)\s*\|\s*([0-9]+)", html)
    if m:
        try:
            P = int(m.group(1)); GF = int(m.group(2)); GA = int(m.group(3))
            return P, GF, GA
        except:
            return None
    return None


def poisson_dist(lam, maxg=6):
    probs = [math.exp(-lam) * (lam**k) / math.factorial(k) for k in range(maxg+1)]
    return probs


def score_probs(lambda_h, lambda_a, maxg=6):
    ph = poisson_dist(lambda_h, maxg)
    pa = poisson_dist(lambda_a, maxg)
    win = draw = loss = 0.0
    for i in range(maxg+1):
        for j in range(maxg+1):
            p = ph[i]*pa[j]
            if i>j:
                win += p
            elif i==j:
                draw += p
            else:
                loss += p
    return win, draw, loss

# read diagnostic top outcomes
outcomes = []
with open(DIAG, encoding='utf-8') as f:
    reader = csv.DictReader(f)
    for r in reader:
        outcomes.append(r)

# unique matches to analyse: take top 40 outcomes
top = outcomes[:40]

improved = []

for o in top:
    home = o['Home']
    away = o['Away']
    odds = float(o['Odds'])
    sel = o['Sel']

    html_h = fetch_wiki(home)
    html_a = fetch_wiki(away)

    stats_h = parse_season(html_h) if html_h else None
    stats_a = parse_season(html_a) if html_a else None

    if not stats_h or not stats_a:
        # skip if cannot parse
        continue

    P_h, GF_h, GA_h = stats_h
    P_a, GF_a, GA_a = stats_a
    if P_h == 0 or P_a == 0:
        continue

    gf_h = GF_h / P_h
    ga_h = GA_h / P_h
    gf_a = GF_a / P_a
    ga_a = GA_a / P_a

    # expected goals
    lambda_home = (gf_h + ga_a) / 2 * 1.07
    lambda_away = (gf_a + ga_h) / 2 * 0.95

    win, draw, loss = score_probs(lambda_home, lambda_away)
    if sel == '1':
        pm = win
    elif sel == 'X':
        pm = draw
    else:
        pm = loss

    mp = 1.0/odds
    value = pm - mp
    ev_per_euro = pm*(odds-1) - (1-pm)

    # kelly
    b = odds - 1
    q = 1-pm
    kelly = ((b*pm)-q)/b if b>0 else 0
    frac_kelly = max(0.0, kelly*0.5)
    stake = round(min(MAX_SINGLE_PERCENT*BANKROLL, frac_kelly*BANKROLL),2)

    if stake >= MIN_STAKE and value > 0.02 and ev_per_euro > 0:
        improved.append({'Time': o['Time'], 'Home': home, 'Away': away, 'Sel': sel, 'Odds':odds, 'PM': round(pm,4), 'MP': round(mp,4), 'Value': round(value,4), 'EV': round(ev_per_euro,4), 'Stake': stake, 'lambda_h': round(lambda_home,3), 'lambda_a': round(lambda_away,3)})

# write
with open(OUT, 'w', newline='', encoding='utf-8') as f:
    fn = ['Time','Home','Away','Sel','Odds','PM','MP','Value','EV','Stake','lambda_h','lambda_a']
    w = csv.DictWriter(f, fieldnames=fn)
    w.writeheader()
    for r in improved:
        w.writerow(r)

print(f"Wrote {len(improved)} improved singles to {OUT}")
for r in improved:
    print(r)
