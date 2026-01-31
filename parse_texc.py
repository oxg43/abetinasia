import re
import csv

INPUT = 'texc.txt'
OUTPUT = 'matches_clean.csv'

# Helper: is time
time_re = re.compile(r"^\s*(\d{1,2}:\d{2})\s*$")
# float pattern
float_re = re.compile(r"[0-9]+(?:\.[0-9]+)")

def find_comp(lines, idx):
    # backtrack to find a descriptive competition name
    j = idx-1
    while j >= 0:
        candidate = lines[j].strip()
        if candidate == '' or candidate.lower() in ('1 x 2','markets','competitions','popular','today','position','early','favourites','in-running'):
            j -= 1
            continue
        if re.match(r'^[A-Z]{1,3}$', candidate):
            j -= 1
            continue
        return candidate
    return ''

with open(INPUT, encoding='utf-8') as f:
    lines = [l.rstrip('\n') for l in f]

rows = []

i = 0
while i < len(lines):
    m = time_re.match(lines[i])
    if m:
        time = m.group(1)
        # find next non-empty lines for home and away
        j = i+1
        home = ''
        away = ''
        while j < len(lines) and home == '':
            if lines[j].strip() != '':
                home = lines[j].strip()
            j += 1
        while j < len(lines) and away == '':
            if lines[j].strip() != '':
                away = lines[j].strip()
            j += 1
        comp = find_comp(lines, i)

        # scan the next few lines for numeric odds and tokens (o/u, yes/no)
        odds1 = oddsx = odds2 = handicap = ''
        ou_line = ''
        ou_over = ou_under = ''
        btts = ''
        extra_nums = []
        tokens_block = ' '.join(lines[i:i+12]).lower()
        if 'yes' in tokens_block or 'no' in tokens_block:
            # try find nearest yes/no to this time
            for k in range(i, min(i+12, len(lines))):
                if '\tyes\t' in ('\t'+lines[k]+'\t') or ' yes ' in lines[k].lower():
                    btts = 'yes'
                    break
                if '\tno\t' in ('\t'+lines[k]+'\t') or ' no ' in lines[k].lower():
                    btts = 'no'
                    break
        # find first line with at least 3 floats
        found_line = None
        for k in range(i+1, min(i+12, len(lines))):
            nums = float_re.findall(lines[k])
            if len(nums) >= 3:
                found_line = (k, nums, lines[k])
                break
        if found_line:
            nums = found_line[1]
            odds1 = nums[0]
            oddsx = nums[1] if len(nums) > 1 else ''
            odds2 = nums[2] if len(nums) > 2 else ''
            # try to capture handicap or OU next numbers
            handicap = nums[3] if len(nums) > 3 else ''
            # Over/Under detection: look in the same line for patterns like "o u" or nearby floats that look like OU over/under odds
            rest = found_line[2]
            # Heuristic: after three main odds, the next two floats are o and u
            if len(nums) >= 5:
                ou_over = nums[4]
            if len(nums) >= 6:
                ou_under = nums[5]
            if len(nums) > 6:
                extra_nums = nums[6:]
        # if BTTS wasn't captured, search for explicit 'yes\tno' pattern nearby
        for k in range(i, min(i+8, len(lines))):
            if '\tyes\t' in ('\t'+lines[k]+'\t'):
                btts = 'yes'
            if '\tno\t' in ('\t'+lines[k]+'\t'):
                btts = 'no'
        rows.append({
            'Competition': comp,
            'Time': time,
            'Home': home,
            'Away': away,
            'Odds1': odds1,
            'OddsX': oddsx,
            'Odds2': odds2,
            'Handicap': handicap,
            'OU_over': ou_over,
            'OU_under': ou_under,
            'BTTS': btts,
            'Extra_nums': '|'.join(extra_nums)
        })
        i = found_line[0] + 1 if found_line else i + 3
    else:
        i += 1

# write CSV
with open(OUTPUT, 'w', newline='', encoding='utf-8') as csvfile:
    fieldnames = ['Competition','Time','Home','Away','Odds1','OddsX','Odds2','Handicap','OU_over','OU_under','BTTS','Extra_nums']
    writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
    writer.writeheader()
    for r in rows:
        writer.writerow(r)

print(f"Wrote {len(rows)} cleaned match rows to {OUTPUT}")
