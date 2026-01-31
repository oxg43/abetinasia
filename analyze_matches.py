import csv
import math

INPUT = 'matches_clean.csv'
OUTPUT = 'recommended_bets.csv'
BANKROLL = 68.89
MIN_STAKE = 1.0  # minimum euro stake to recommend
MAX_SINGLE_PERCENT = 0.10  # cap per single bet

rows = []
with open(INPUT, encoding='utf-8') as f:
    reader = csv.DictReader(f)
    for r in reader:
        rows.append(r)

recommendations = []

for r in rows:
    try:
        o1 = float(r['Odds1']) if r['Odds1'] else None
        ox = float(r['OddsX']) if r['OddsX'] else None
        o2 = float(r['Odds2']) if r['Odds2'] else None
    except:
        continue
    if not o1 or not ox or not o2:
        continue
    # implied probabilities
    ip1 = 1.0/o1
    ipx = 1.0/ox
    ip2 = 1.0/o2
    sum_ip = ip1 + ipx + ip2
    # remove overround (normalize)
    mp1 = ip1 / sum_ip
    mpX = ipx / sum_ip
    mp2 = ip2 / sum_ip

    # simple model heuristics to estimate p (attempt to find edge)
    # base: market normalized probability
    p1_model = mp1
    # home advantage: if home is favorite (o1 < o2), add small boost
    try:
        o2_compare = float(r['Odds2'])
    except:
        o2_compare = None
    if o2_compare and o1 < o2_compare:
        p1_model += 0.02
    # favorite adjustment: for strong favorites, assume market slightly overprices
    if o1 <= 1.6:
        p1_model += 0.02
    # slight regression toward mean
    p1_model = 0.85 * p1_model + 0.15 * mp1
    # ensure bounds
    p1_model = max(0.01, min(0.99, p1_model))

    # Kelly fraction for backing 1 (fractional Kelly 0.5)
    b = o1 - 1.0
    q = 1 - p1_model
    kelly = ((b * p1_model) - q) / b if b > 0 else 0
    frac_kelly = max(0.0, kelly * 0.5)
    stake = frac_kelly * BANKROLL
    # cap stake
    stake = min(stake, MAX_SINGLE_PERCENT * BANKROLL)

    expected_value = p1_model * (o1 * stake) - (1 - p1_model) * stake if stake > 0 else 0

    if stake >= MIN_STAKE and frac_kelly > 0:
        recommendations.append({
            'Time': r['Time'],
            'Competition': r['Competition'],
            'Selection': f"{r['Home']} (1)",
            'Home': r['Home'],
            'Away': r['Away'],
            'Odds': o1,
            'p_model': round(p1_model,4),
            'frac_kelly': round(frac_kelly,4),
            'stake': round(stake,2),
            'expected_value': round(expected_value,2),
            'BTTS': r.get('BTTS','')
        })

# sort by expected value desc
recommendations.sort(key=lambda x: x['expected_value'], reverse=True)

with open(OUTPUT, 'w', newline='', encoding='utf-8') as f:
    fieldnames = ['Time','Competition','Selection','Home','Away','Odds','p_model','frac_kelly','stake','expected_value','BTTS']
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    for rec in recommendations:
        writer.writerow(rec)

print(f"Wrote {len(recommendations)} recommended bets to {OUTPUT}")
if recommendations:
    for r in recommendations[:10]:
        print(r)