# GitHub Copilot Instructions — abetinasia ⚽️🔧

Purpose: Help AI coding agents become productive quickly by documenting project layout, core workflows, and concrete code patterns discovered in this repo.

## Quick start (most common local steps)
1. Parse raw text to structured matches:
   - python parse_texc.py  # produces `matches_clean.csv`
2. Generate value bets and diagnostics:
   - python find_value_bets.py  # produces `value_bets.csv`, `value_parlays.csv`, `diagnostic_outcomes.csv`
3. Alternative single recommendation flow:
   - python btss_and_stats.py  # produces `recommended_bets.csv`
   - python improve_model_wiki.py  # enriches `recommended_bets.csv` -> `final_bets.csv`
4. Optionally fetch team stats from FBref (network required):
   - python fbref_value.py  # writes `fbref_team_stats.csv`

Run order examples are in the scripts' top-level constants and prints; inspect their constants if you need to reproduce a run with specific bankroll/thresholds.

## Big-picture architecture & data flow
- This is a small, script-driven analytics pipeline (no web server or packaging). Data flows via CSV files in the repository root.
- Core pipeline examples:
  - `texc.txt` -> `parse_texc.py` -> `matches_clean.csv` -> model scripts -> `recommended_bets.csv`, `value_bets.csv` -> post-processing scripts -> `final_bets.csv`.
- Scrapers (network): `fbref_value.py` and `parse_texc.py` (local text parsing) use requests/BeautifulSoup and plain regex heuristics.

## Key files and responsibilities
- `parse_texc.py`: Heuristic parsing of `texc.txt` into `matches_clean.csv` (time, home/away, odds, BTTS flags). Look here to adjust parsing heuristics.
- `find_value_bets.py`: Core value model. Implements market normalization (removes overround), adjustments (home advantage, favorite correction), fractional Kelly staking (0.5), and thresholds: `MIN_STAKE`, `MAX_SINGLE_PERCENT`. Writes `value_bets.csv`, `value_parlays.csv`, and `diagnostic_outcomes.csv`.
- `btss_and_stats.py`: Alternate heuristic for recommending single bets (produces `recommended_bets.csv`). Uses similar home bias and fractional Kelly.
- `improve_model_wiki.py`: Enriches `recommended_bets.csv` with Wikipedia-derived season stats and computes BTTS probability / stakes → `final_bets.csv`.
- `fbref_value.py`: FBref scraping utilities to produce `fbref_team_stats.csv` (uses duckduckgo + bs4 heuristics to find match logs).
- Data files: `matches.csv`, `matches_clean.csv`, `diagnostic_outcomes.csv`, `fbref_team_stats.csv`, and output CSVs listed above.

## Project-specific conventions & patterns
- No virtualenv or requirements file exists in the repo currently. Adding dependencies should include a `requirements.txt` (typical deps: `requests`, `beautifulsoup4`).
- Constants at the top of scripts control model behavior (BANKROLL, MIN_STAKE, MAX_SINGLE_PERCENT, Kelly fraction multipliers). Prefer changing these constants rather than deep refactors for quick experiments.
- Models are deterministic, heuristic-driven and intentionally simple: expect small arithmetic changes (additive adjustments to probabilities, normalization via overround) rather than complex ML pipelines.
- CSV-first interface: scripts accept and emit CSVs as the canonical integration surface — use `csv.DictReader/DictWriter` patterns when editing or adding tools.

## Debugging & development tips
- Reproduce a pipeline by running scripts in the Quick start order; inspect intermediate CSVs when diagnosing discrepancies.
- Diagnostics worth checking:
  - `diagnostic_outcomes.csv` (model vs market probabilities)
  - `value_bets.csv` and `recommended_bets.csv` (stakes, EV, Kelly fractions)
- To test changes quickly, modify constants (top of file), run the script, and compare the CSVs.
- Scrapers require network access and are brittle to site layout changes; unit tests should mock HTTP responses if you add automated tests.

## Tests & CI
- There are currently no tests or CI config in the repo. For model changes, add small unit tests around transformation functions (parsing, probability normalization, Kelly calc) and a lightweight `make test` or GitHub Actions workflow.

## Concrete examples from code (for pattern matching)
- Overround normalization: implemented as normalization of implied probs (e.g., mp1 = ip1 / (ip1+ipx+ip2)).
- Home advantage/ favorite bias: scripts add +0.025 or +0.02 to model probabilities when home is favorite or odds <= 1.6.
- Staking: fractional Kelly with multiplier 0.5 and stake capped at `MAX_SINGLE_PERCENT * BANKROLL`.

---
If any part is unclear or you want the file expanded with step-by-step run examples (Windows PowerShell commands, or a `requirements.txt` and a small GitHub Actions sample), tell me which section to expand and I'll update the file. ✅