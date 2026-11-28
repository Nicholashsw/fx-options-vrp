# Start here

**The question.** Do CME currency options price more volatility than the futures then deliver
(a volatility risk premium), and does selling the currency whose options look dearest earn more?

**The answer, in three lines** (daily averages, annualised vol points, 2010-06 to 2026-06):

1. Static short vol, all seven currencies: mean 0.28, NW63 t = 1.79. Positive, not significant.
2. Short only the most IV-elevated currency each day: mean 0.51, NW63 t = 2.41, but it is the best of 12 rules tried.
3. The static premium sits almost entirely in 2010-2012 (1.37); from 2013 it is 0.06 (t = 0.41).

These are payoff proxies (IV minus the realised vol that followed), not hedged P&L. A
delta-hedged short straddle marked at settlements (step 19, notebook 5) earns 0.02 vol points
per monthly trade over the whole sample (NW t 0.14), and -0.14 from 2013, before option
bid-ask costs. Read the proxy as a ranking of when options were dear, not as money made.

## What is solid and what is not

| Status | What |
|---|---|
| Validated | Every headline number recomputes from committed files: `pytest tests/` (`test_claims.py` checks the README, paper and report; `test_learning_docs.py` checks this page and the curriculum). Black-76 pricer and greeks are tested against Hull and finite differences. |
| Preliminary | The top-1 rule (chosen among 12, no out-of-sample period). The 2010-2012 split (picked after looking). Everything about the smile in notebook 4 (exploratory). The hedged backtest in notebook 5: settlement marks, assumed costs, one design. |
| Not done | Option bid-ask from exchange data (costs are an assumed grid). The top-1 rule hedged. Any test after 2026-06. |

## A 15-minute path

1. README "Main result" and "What didn't work" (3 min).
2. `notebooks/interactive/03_vrp_evidence_and_short_vol.py`, Part A: the split box and the
   cumulative chart (4 min).
3. Notebook 1: pick *straddle*, move *Days left* to 0, then open *More controls* and raise IV.
   Read the "What changed" line each time (3 min).
4. Notebook 3, Part B: set realised vol above implied, then raise the jump probability (3 min).
5. `docs/curriculum.md`, lesson 5, the interview questions (2 min).

## Launch the notebooks from a fresh clone

Python 3.10 to 3.12. No licensed data is needed for notebooks 1 to 3.

```
git clone <this repository> fx-options-vrp && cd fx-options-vrp
python3 -m venv .venv && . .venv/bin/activate
pip install "marimo>=0.26" "wigglystuff==0.6.2" numpy pandas scipy statsmodels matplotlib pyarrow pytest
marimo edit notebooks/interactive/01_payoffs_and_structures.py   # opens in the browser
```

Use `marimo run ...` for the app view without code. With `uv` installed,
`marimo edit --sandbox notebooks/interactive/01_payoffs_and_structures.py` builds the
environment from the notebook's own header instead.

Notebook 4 reads the derived smile panel through `FX_SMILE_DIR` (default
`~/datasets/derived/fx_options_smile`). That panel is built from licensed CME data and is not
in the repository. Without it, notebook 4 still runs on the committed monthly aggregates in
`results/smile/` and skips the daily and strike-level charts. No other environment variable is
needed for the notebooks. Static copies of notebooks 1 to 3 are in
`notebooks/interactive/html/` (open in a browser, controls stay at their defaults).

Check everything: `pytest tests/` (a few seconds).
