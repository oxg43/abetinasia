import csv
import math

INPUT = 'matches_clean.csv'
OUT_SINGLES = 'value_bets.csv'
OUT_PARLAY = 'value_parlays.csv'
BANKROLL = 68.89
MIN_STAKE = 1.0
MAX_SINGLE_PERCENT = 0.10

# load matches
matches = []
with open(INPUT, encoding='utf-8') as f:
    reader = csv.DictReader(f)
    for r in reader:
        matches.append(r)

value_bets = []

for m in matches:
    try:
        o1 = float(m['Odds1']) if m['Odds1'] else None
        ox = float(m['OddsX']) if m['OddsX'] else None
        o2 = float(m['Odds2']) if m['Odds2'] else None
    except:
        continue
    if not (o1 and ox and o2):
        continue
    # implied probabilities
    ip1 = 1.0/o1
    ipx = 1.0/ox
    ip2 = 1.0/o2
    overround = ip1 + ipx + ip2
    mp1 = ip1 / overround
    mpX = ipx / overround
    mp2 = ip2 / overround

    # model adjustments (more robust than first script)
    # base: market normalized
    # adjustments:
    # - home advantage: if o1 < o2 add +0.025
    # - strong favorite correction: if o <= 1.6 add +0.02
    # - draw tendency: if odds are tight (max-min < 0.6) increase draw probability slightly
    p1 = mp1
    pX = mpX
    p2 = mp2
    # home adv
    if o1 < o2:
        p1 += 0.025
    # favorites
    if o1 <= 1.6:
        p1 += 0.02
    if o2 <= 1.6:
        p2 += 0.02
    # draw bump if markets tight
    if max(o1, ox, o2) - min(o1, ox, o2) < 0.6:
        pX += 0.02
    # normalize
    s = p1 + pX + p2
    p1 /= s; pX /= s; p2 /= s

    # evaluate each outcome for value
    outcomes = [
        ('1', o1, ip1, p1),
        ('X', ox, ipx, pX),
        ('2', o2, ip2, p2),
    ]
    for sel, o, ip, pm in outcomes:
        market_prob = ip / overround * overround / overround  # simply ip/overround = mp, but here ip already
        # use simple value metric: value = pm - mp
        mp = 1.0/o / overround * overround / overround
        mp = 1.0/o / overround
        value = pm - mp
        # expected value per euro = pm*(o-1) - (1-pm)
        ev_per_euro = pm * (o - 1) - (1 - pm)
        # Kelly
        b = o - 1
        q = 1 - pm
        kelly = ((b * pm) - q) / b if b > 0 else 0
        frac_kelly = max(0.0, kelly * 0.5)
        stake = frac_kelly * BANKROLL
        stake = min(stake, MAX_SINGLE_PERCENT * BANKROLL)
        # relaxed thresholds: include smaller edges and small positive EV
        if stake >= MIN_STAKE and (value > 0.01 and ev_per_euro > 0.005):
            value_bets.append({
                'Time': m['Time'],
                'Competition': m['Competition'],
                'Home': m['Home'],
                'Away': m['Away'],
                'Selection': sel,
                'Odds': o,
                'MarketProb': round(1.0/o,4),
                'ModelProb': round(pm,4),
                'Value': round(value,4),
                'EV_per_euro': round(ev_per_euro,4),
                'Kelly_frac': round(frac_kelly,4),
                'Stake': round(stake,2)
            })

# sort by EV_per_euro * Odds approx
value_bets.sort(key=lambda x: x['EV_per_euro']*x['Odds'], reverse=True)

# write singles (may be empty)
with open(OUT_SINGLES, 'w', newline='', encoding='utf-8') as f:
    fieldnames = ['Time','Competition','Home','Away','Selection','Odds','MarketProb','ModelProb','Value','EV_per_euro','Kelly_frac','Stake']
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    for row in value_bets:
        writer.writerow(row)

# diagnostic: export all outcomes with model vs market differences
DIAG = 'diagnostic_outcomes.csv'
all_outcomes = []
for m in matches:
    try:
        o1 = float(m['Odds1']) if m['Odds1'] else None
        ox = float(m['OddsX']) if m['OddsX'] else None
        o2 = float(m['Odds2']) if m['Odds2'] else None
    except:
        continue
    if not (o1 and ox and o2):
        continue
    ip1 = 1.0/o1
    ipx = 1.0/ox
    ip2 = 1.0/o2
    overround = ip1 + ipx + ip2
    mp1 = ip1 / overround
    mpX = ipx / overround
    mp2 = ip2 / overround
    p1 = mp1
    pX = mpX
    p2 = mp2
    if o1 < o2:
        p1 += 0.025
    if o1 <= 1.6:
        p1 += 0.02
    if o2 <= 1.6:
        p2 += 0.02
    if max(o1, ox, o2) - min(o1, ox, o2) < 0.6:
        pX += 0.02
    s = p1 + pX + p2
    p1 /= s; pX /= s; p2 /= s
    outcomes = [
        ('1', o1, mp1, p1),
        ('X', ox, mpX, pX),
        ('2', o2, mp2, p2),
    ]
    for sel,o,mp,pm in outcomes:
        value = pm - mp
        ev_per_euro = pm*(o-1) - (1-pm)
        all_outcomes.append({'Time':m['Time'],'Home':m['Home'],'Away':m['Away'],'Sel':sel,'Odds':o,'MarketProb':round(mp,4),'ModelProb':round(pm,4),'Value':round(value,4),'EV_per_euro':round(ev_per_euro,4)})

all_outcomes.sort(key=lambda x: x['Value'], reverse=True)
with open(DIAG,'w',newline='',encoding='utf-8') as f:
    fn = ['Time','Home','Away','Sel','Odds','MarketProb','ModelProb','Value','EV_per_euro']
    w = csv.DictWriter(f, fieldnames=fn)
    w.writeheader()
    for r in all_outcomes:
        w.writerow(r)

# create parlays (pairs) from top N singles (even if none matched threshold)
parlays = []
TOP = all_outcomes[:60]
for i in range(len(TOP)):
    for j in range(i+1, len(TOP)):
        a = TOP[i]; b = TOP[j]
        # avoid same match
        if a['Home'] == b['Home'] and a['Away'] == b['Away']:
            continue
        pa = float(a['ModelProb'])
        pb = float(b['ModelProb'])
        comb_prob = pa * pb
        comb_odds = float(a['Odds']) * float(b['Odds'])
        ev = comb_prob * (comb_odds - 1) - (1 - comb_prob)
        stake = round(min(5, BANKROLL * 0.05 * max(0.5, ev+0.5)),2) if ev>0 else 0
        if ev > 0.02 and stake >= 1:
            parlays.append({'LegA': f"{a['Home']} {a['Sel']}@{a['Odds']}", 'LegB': f"{b['Home']} {b['Sel']}@{b['Odds']}", 'CombinedOdds': round(comb_odds,3), 'CombProb': round(comb_prob,4), 'EV': round(ev,4), 'Stake': stake})

parlays.sort(key=lambda x: x['EV'], reverse=True)
with open(OUT_PARLAY, 'w', newline='', encoding='utf-8') as f:
    fieldnames = ['LegA','LegB','CombinedOdds','CombProb','EV','Stake']
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    for p in parlays:
        writer.writerow(p)

print(f"Found {len(value_bets)} single value bets and {len(parlays)} parlay pairs. Outputs: {OUT_SINGLES}, {OUT_PARLAY}, diagnostic: {DIAG}")
print('Top diagnostic values:')
for x in all_outcomes[:10]:
    print(x)
print('Top parlays:')
for x in parlays[:10]:
    print(x)
