import csv
import re
import math
import requests

RECOMMENDED = 'recommended_bets.csv'
FINAL = 'final_bets.csv'
BANKROLL = 68.89

def fetch_wiki(team_name):
    # construct wiki url
    name = team_name.replace(' ', '_')
    url = f'https://en.wikipedia.org/wiki/{name}'
    try:
        r = requests.get(url, timeout=10)
        if r.status_code == 200:
            return r.text
    except Exception as e:
        return ''
    return ''

# regex to find season rows like: | 2024–25 | 4th | 36 | 17 | 11 | 8 | 59 | 36 | 23 | 62
season_re = re.compile(r"\|\s*(202[0-9]|2024–25|2023–24|2022–23)[^\n]*\|")
# better regex to extract the 2024-25 row values
row_re = re.compile(r"\|\s*2024–25\s*\|\s*([^|]+)\|\s*([0-9]+)\s*\|\s*([0-9]+)\s*\|\s*([0-9]+)\s*\|\s*([0-9]+)\s*\|\s*([0-9]+)\s*\|\s*([0-9]+)")


def parse_season_stats(html):
    m = row_re.search(html)
    if m:
        # m groups: position, P, W, D, L, GF, GA
        try:
            P = int(m.group(2))
            GF = int(m.group(6))
            GA = int(m.group(7))
            return P, GF, GA
        except:
            return None
    # fallback: try any season row with numbers
    generic = re.search(r"\|\s*(20[0-9]{2}–[0-9]{2})[^\n]*?\|\s*([0-9]+)\s*\|[^\n]*?\|\s*([0-9]+)\s*\|\s*([0-9]+)\s*\|\s*([0-9]+)\s*\|\s*([0-9]+)\s*\|\s*([0-9]+)", html)
    if generic:
        try:
            P = int(generic.group(2))
            GF = int(generic.group(6))
            GA = int(generic.group(7))
            return P, GF, GA
        except:
            return None
    return None


def poisson_p0(lmbda):
    return math.exp(-lmbda)


def compute_expected_goals(home_stats, away_stats):
    # home_stats and away_stats: tuples (P, GF, GA)
    if not home_stats or not away_stats:
        return None, None
    P_h, GF_h, GA_h = home_stats
    P_a, GF_a, GA_a = away_stats
    if P_h == 0 or P_a == 0:
        return None, None
    gf_h = GF_h / P_h
    ga_h = GA_h / P_h
    gf_a = GF_a / P_a
    ga_a = GA_a / P_a
    # simple model: expected goals = average of team's scoring and opponent's conceding
    lambda_home = (gf_h + ga_a) / 2 * 1.05  # home advantage
    lambda_away = (gf_a + ga_h) / 2 * 0.95
    return lambda_home, lambda_away


# Read recommended bets
recs = []
with open(RECOMMENDED, encoding='utf-8') as f:
    reader = csv.DictReader(f)
    for r in reader:
        recs.append(r)

final_bets = []

for r in recs:
    home = r['Home']
    away = r['Away']
    html_h = fetch_wiki(home)
    html_a = fetch_wiki(away)
    stats_h = parse_season_stats(html_h) if html_h else None
    stats_a = parse_season_stats(html_a) if html_a else None
    lambda_h, lambda_a = compute_expected_goals(stats_h, stats_a)
    btts_prob = None
    exp_total = None
    if lambda_h is not None and lambda_a is not None:
        p_home_scores = 1 - poisson_p0(lambda_h)
        p_away_scores = 1 - poisson_p0(lambda_a)
        btts_prob = p_home_scores * p_away_scores
        exp_total = lambda_h + lambda_a
    # derive BTTS stake if model strong
    btts_stake = 0
    btts_rec = ''
    if btts_prob and btts_prob >= 0.65:
        # stake between 1 and 5 based on how much >0.65
        btts_stake = round(min(5, 1 + (btts_prob - 0.65) * 20),2)
        btts_rec = 'YES'
    elif btts_prob and btts_prob >= 0.55:
        btts_stake = 1.0
        btts_rec = 'YES-small'
    else:
        btts_rec = 'NO'

    newrow = r.copy()
    newrow['lambda_home'] = round(lambda_h,3) if lambda_h else ''
    newrow['lambda_away'] = round(lambda_a,3) if lambda_a else ''
    newrow['BTTS_model'] = round(btts_prob,3) if btts_prob else ''
    newrow['Exp_total_goals'] = round(exp_total,3) if exp_total else ''
    newrow['BTTS_rec'] = btts_rec
    newrow['BTTS_stake'] = btts_stake
    final_bets.append(newrow)

# write final bets CSV
fieldnames = list(final_bets[0].keys()) if final_bets else []
with open(FINAL, 'w', newline='', encoding='utf-8') as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    for row in final_bets:
        writer.writerow(row)

print(f"Wrote {len(final_bets)} final bets with BTTS estimates to {FINAL}")
for rb in final_bets:
    print(rb)
