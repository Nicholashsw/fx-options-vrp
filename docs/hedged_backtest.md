# Delta-hedged short straddles from CME settlements (step 19)

## Why this exists

Every result in the README is a payoff proxy: implied volatility minus the realised
volatility that followed on the same futures contract, in vol points. It has no delta hedge,
no transaction costs, no position, no contract size. A volatility seller does not earn
"IV minus RV". She sells options at a price, hedges the delta with futures at prices she can
trade, pays spreads, and closes or holds the options. This step builds that position from the
settlement prices the repo already has and asks whether the proxy's conclusions survive.

## Plan (written and committed before any result was computed)

This section was committed before the backtest was run. Results are added below it, in a later
commit, without changing the plan. Any deviation is listed under "Deviations from the plan".

### Data

- Strike-level settlements from step 18 (`$FX_SMILE_DIR/strikes/YYYY-MM.parquet`, 193 months,
  2010-06 to 2026-06) and the per-(date, root, expiry) smile panel (`smile_panel_v3.parquet`).
  Both are derived from licensed Databento data and stay outside git.
- The strike files keep only the out-of-the-money leg of each strike (puts below F, calls at
  or above F), after step 18's cleaning (dte >= 5, price >= 2 ticks, IV in [1%, 60%]). At the
  ATM strike only one of the call and the put is present on a given day, and which one flips
  as F crosses K.
- Missing leg: put-call parity at r = 0, C - P = F - K, so the straddle is
  `C + P = 2 * OTM leg + |F - K|`. Black-76 with r = 0 satisfies parity exactly, so the
  completed leg has the same IV as the observed one. Check: parity residuals on settlements
  near ATM, from step 18's checks (computed before the OTM filter) and directly on the trade
  strikes where the repo's option-level VRP panel has both legs.
- 6N: the repo's rule is applied (6N enters from 2014-01-01; the 2013 legacy 6N settlements
  are anomalous, see README). 6N has no options 2017-01 to 2018-09.

### Position

- Roots: 6A, 6B, 6C, 6E, 6J, 6N, 6S.
- Schedule: one new position per root per month, entered at the settlement of the root's first
  trading date of the month (first date the smile panel has a row for that root).
- Expiry: among that day's expiries, the one with dte nearest 30 calendar days within 20 to 45.
  CME FX options expire between the 2nd and 9th of the month (the Friday two weeks before the
  third Wednesday), so this is the next month's expiry, about 30 to 40 days out.
- Strike: the listed strike nearest the futures settlement F that day.
- Trade: sell 1 call and 1 put (one contract each, each on one futures contract) at that
  day's settlement marks.
- Hedge: hold `h_t = delta_straddle(F_t, K, tau_t, sigma_t)` futures, where delta comes from
  `fxvrp/black76.greeks` at that strike's day-t settlement IV, r = 0, tau = dte / 365.25 (step
  07's convention). Rebalanced once a day at the futures settlement. Fractional contracts are
  allowed (think of 100 straddles; rounding is ignored).
- Exit: at the settlement of the last trading date with dte >= 5 (settlements nearer expiry are
  thin and step 18 drops them). Options bought back, hedge unwound.
- Overlap: with entry on the first trading day and exit about five days before an expiry that
  falls on the 2nd to 9th, each trade ends within a few days of the next one starting. Per root
  the trades are close to sequential (one position at a time, a few days of overlap at most).
  I keep the fixed calendar schedule rather than "enter when the last one closes" because a
  fixed schedule cannot be tuned on outcomes, and it lines trades up across roots by month for
  pooling. The overlap is measured and reported.
- Missing days: the same (expiry, strike) is tracked every day. If F exists for that expiry but
  the strike's OTM leg is missing (for example it fell below 2 ticks after a big move), the last
  IV is carried and the straddle is re-marked with Black-76 at today's F and tau. The day is
  flagged and counted. A carried mark is not a market price. If F for the expiry is missing,
  the day is skipped (no rebalance) and counted.

### P&L

- USD per straddle = price change (USD per unit of foreign currency) times contract size:
  6E EUR 125,000; 6J JPY 12,500,000; 6B GBP 62,500; 6A AUD 100,000; 6C CAD 100,000;
  6S CHF 125,000; 6N NZD 100,000. The repo states only the 6E size (notebook 01); the others
  are CME's standard sizes. 6J settlements are in USD per JPY (about 0.009), so the same
  formula applies.
- Daily P&L of the short straddle plus hedge from t to t+1:
  `-(V_{t+1} - V_t) + h_t (F_{t+1} - F_t)`.
- In vol points: USD P&L divided by the entry straddle vega in USD per vol point. Compared
  with the repo's proxy for the same root and entry date (the 30-day cell of
  `daily_vrp_panel_v3`, IV - RV, vol points).
- Unhedged version: `V_entry - V_exit`, same trades, no futures.

### Decomposition (per day, summed per trade)

- Gamma-theta carry: `0.5 * Gamma_t * F_t^2 * (sigma_t^2 * dt - (dF/F)^2)`, dt = calendar days
  / 365.25. This is the VRP channel: positive when the day's squared return is below what IV
  charged for.
- Vega P&L: `-Vega_t * (sigma_{t+1} - sigma_t)`. IV moves.
- Residual: total minus the two. Higher-order terms, the shift in strike-specific IV as the
  strike moves through the smile, and marks.

### Costs (ASSUMPTIONS, settlements carry no bid-ask)

- Futures: half a tick per futures contract traded (initial hedge, every rebalance, unwind),
  plus a sensitivity at one full tick. Tick proxy per root and year: the coarsest grid in
  {1e-4, 5e-5, 1e-5, 5e-6, 1e-6, 5e-7, 1e-7} that 99% of that root-year's futures
  settlements sit on. This picks up the tick reductions (for example 0.0001 to 0.00005 for
  several roots) if the settlement grid follows the trading tick, which is itself an
  assumption.
- Options, per option per side (entry and exit, call and put): a grid of half-spreads of
  0, 0.1, 0.25, 0.5, 1.0 vol points of vega, and of 0, 0.5, 1, 2 option ticks (option tick
  proxy: settlement grid of that root-month's option settlements, same 99% rule).
- Break-even option half-spread: the half-spread at which mean net P&L is zero, in vol points
  and in option ticks.

### Statistics

- Per trade: mean, median, share positive, skew, worst trade, plain t, Newey-West t
  (`fxvrp/stats.nw_t`, lag 1 per root because trades barely overlap).
- Groups: per root; pooled (equal-weight average across roots of each entry month, in vol
  points, NW t lag 3, plus the plain per-trade pooled statistics); by period of entry,
  2010-06 to 2012-12 and 2013-01 to 2026-06; 2022; the trades open on 5 August 2024.
- The 2010-12 / 2013-26 split was chosen post hoc on the proxy (README). Here it is applied
  unchanged to a different P&L measure: if the hedged P&L is also concentrated in 2010-12,
  that is consistency, not an independent test.
- Correlation of per-trade hedged P&L (vol points) with the proxy for the same root and month.

### Sanity checks

1. Parity residual at the ATM strikes of the trades.
2. On days with almost no IV change (|d sigma| < 0.05 vol points), hedged P&L ~ carry term.
3. No look-ahead: delta and IV used for the day-t hedge come from day-t settlements only
   (unit test that changing day t+1 data leaves the day-t hedge unchanged).
4. Reproduce existing numbers: entry IV vs the smile panel's ATM IV for that date, root and
   expiry, and vs the option-level IV in `vrp_panel_v3` for the same contract.

### Outputs

- `results/hedged/*.csv`: summaries only (per root x period, cost sensitivity, decomposition,
  checks). No settlement prices and no per-trade rows are committed.
- Per-trade results go to `$FX_VRP_WORK/clean_v3/vrp_v3/hedged_step19/` (outside git), which
  notebook 05 reads when present.

### What this cannot show

Settlement marks are not trade prices; legacy options before mid-2017 are American-style
(Black-76 treats them as European; the early-exercise premium is small at near-zero rates but
not zero, and rates were not zero in 2018-19 and 2022-26); no margin or financing; costs are
assumed; this is one design among many (tenor, strike, hedge frequency, exit rule), so it is
evidence about the premium, not a strategy.

## Results (added after the run; the plan above is unchanged)

Run: `FX_VRP_WORK=... python scripts/19_hedged_backtest.py` (about 50 seconds). All numbers
below come from `results/hedged/*.csv`; `tests/test_hedged.py` checks the ones quoted here
against those files. "vp" = vol points of entry vega: USD P&L divided by the straddle's vega
at entry in USD per vol point. USD figures are per straddle (one call plus one put, one
contract each).

### Sample

1,256 trades out of 1,287 root-months (`checks.csv`). 31 were skipped because no expiry 20-45
days out was listed on the entry day: 2016-12, 2017-01, 2017-03, 2017-04 and 2017-06 for the
six legacy roots, and 6N 2018-10. Entry dte ranged from 30 to 39 days; the entry strike was
0.13% from F at the median, 0.40% at most. Consecutive trades of a root overlap by at most
1 calendar day (median gap 3 days), so per root they are effectively sequential.

### Headline: hedged P&L against the proxy

Equal-weight average across roots of each entry month, vp, before option spreads
(`summary_by_root_period.csv`, rows `pooled_monthly_ew`; NW t with 3 lags):

| Entry period | Months | Hedged mean | Hedged NW t | Proxy mean (same months) | Proxy NW t |
|---|---|---|---|---|---|
| 2010-06 to 2012-12 | 31 | 0.83 | 2.58 | 1.44 | 3.52 |
| 2013-01 to 2026-06 | 158 | -0.14 | -1.02 | 0.27 | 1.79 |
| 2022 | 12 | -0.77 | -2.86 | -0.60 | -2.03 |
| all | 189 | 0.02 | 0.14 | 0.46 | 2.98 |

The 2022 t-statistics rest on 12 monthly observations and mean little.

Per trade, pooled over roots and months (`pooled` rows): mean 12 USD, median 54 USD, 56.4%
positive, skew -16.7, worst trade -25,271 USD (6S, January 2015). In vp: mean -0.00,
median 0.24. The proxy for the same 1,256 trades: mean 0.44 vp, median 0.73, 65.4% positive.

Per root, all periods, vp mean (t): 6A 0.03 (0.17), 6B 0.15 (0.93), 6C 0.21 (2.04),
6E 0.23 (1.81), 6J 0.31 (1.68), 6N -0.73 (-2.94), 6S -0.44 (-0.93). Hedged P&L is below the
proxy for every root. 2022 is negative for all seven roots, as it is for the proxy.

**Correlation with the proxy.** Per trade, same root and month: 0.91 (Spearman 0.89).
The unhedged straddle correlates only 0.37 with the proxy. The proxy ranks months well; it
overstates the level.

### Decomposition: where the proxy's 0.44 vp goes

Pooled means per trade, vp (`decomposition.csv`, period `all`):

| Step | vp |
|---|---|
| Proxy (repo's 30-day cell on the entry date) | 0.44 |
| IV - RV over the actual holding window, same contract | 0.38 |
| Variance version, (IV^2 - RV^2) / (2 IV) | -0.06 |
| Gamma-theta carry (sum of daily terms) | -0.04 |
| Vega P&L from the expiry's ATM IV level | +0.01 |
| Vega P&L from the strike moving along the smile | -0.31 |
| Residual (higher order, mostly vanna; discrete hedging; carried marks) | +0.34 |
| Delta-hedged P&L | -0.00 |

- **The main gap is vol versus variance.** A delta-hedged option earns, roughly, a variance
  spread. Months when RV overshoots IV cost more in variance terms than calm months pay, so the
  average variance spread is far below the average vol spread. Per trade, carry correlates
  0.95 with the variance spread. Excluding the SNB trade: IV - RV 0.42, variance spread 0.08,
  carry 0.06, hedged 0.06 vp.
- **The VRP is carry, and it is small.** Carry is 0.70 vp per trade in 2010-12 and -0.17 in
  2013-26. In 2010-12 carry explains most of the hedged P&L (0.83).
- **IV moves.** The expiry's ATM IV barely moved on average (+0.01 vp of P&L). The strike's IV
  rose 1.06 vol points from entry to exit, because the strike drifted away from F and climbed
  the smile; that costs -0.31 vp, and the vanna-type residual gives back +0.34. Net, IV
  changes are close to zero on average and large trade by trade.

### Costs (assumptions)

Delta hedging trades about 3.0 futures contracts per straddle per trade. At half a tick that
is 11.8 USD per trade on average, at a full tick 23.5 USD (`cost_sensitivity.csv`).

Break-even option half-spread per option per side, after half-tick futures costs:

| Entry period | Gross mean, USD | Break-even, vp | Break-even, option ticks |
|---|---|---|---|
| all | 12 | 0.00 | 0.0 |
| 2010-06 to 2012-12 | 256 | 0.63 | 10.1 |
| 2013-01 to 2026-06 | -30 | below zero | below zero |
| all except 6S 2015-01 | 32 | 0.07 | 0.9 |

A 0.1 vp half-spread costs about 31 USD per straddle round trip (mean entry plus exit vega
310 USD per vol point). An option tick is about 5.9 USD per contract. So over the full sample
the hedged trade does not survive any realistic option spread; in 2010-12 it survives half-spreads
up to about 0.6 vol points.

### Unhedged straddles

Same trades, no futures: mean -23 USD per trade (-0.12 vp), median 348 USD, 60.2% positive,
worst -12,839 USD. Unhedged, the median is high because the whole premium is kept whenever F
ends near K; the mean is still negative, and the dispersion is much larger (the trade is a
bet on the size of the move, not on volatility).

### Jumps

- **SNB, 15 January 2015.** EUR/CHF floor removed; the 6S futures moved about 28 implied daily
  standard deviations in one day. The 6S January 2015 straddle lost 25,271 USD (-82 vp). That
  single trade turns the full-sample pooled mean from 32 USD to 12 USD per trade.
- **Yen carry unwind, 5 August 2024** (`aug2024_trades.csv`, one trade per root, entered
  1 August): six of seven hedged trades lost; 6J -617 USD, 6S -1,023 USD, 6E -447 USD. The
  hedged losses were mostly carry (large daily moves), while the unhedged 6J straddle made
  794 USD because the futures ended near the strike.

### Checks (`checks.csv`)

1. **Parity.** At the entry strikes where the repo's option-level panel has both legs (1,256
   pairs), |(C - P) - (F - K)| / F has median 6e-17 (exact to rounding), p95 7.7e-5, max
   1.5e-4. Step 18's near-ATM parity residuals: median of monthly medians 9e-17, of monthly
   p95s 1.1e-4. Caveat: at the ATM strike F - K is tiny, so this confirms the settlement legs
   are consistent with each other; it says nothing about the rate.
2. **Carried marks.** 825 of 26,227 trade-days (289 trades) use a carried IV; the exit day is
   carried in 262 trades. These are almost all cases where the strike's out-of-the-money leg
   fell below two ticks near expiry after F moved away. The model value of the missing leg on
   those days is 0.49 option ticks at the median, 2.1 at the 90th percentile, so the mark error
   is a few USD per straddle.
3. **Quiet IV days.** On 3,617 days with |dIV| < 0.05 vol points, daily hedged P&L against the
   carry term: correlation 0.984, slope 0.98.
4. **No look-ahead.** The day-t hedge uses only day-t settlements; `test_hedge_uses_only_same_day_data`
   changes everything after day t and checks the day-t delta and P&L are unchanged.
5. **Reproduction.** Entry IV minus the smile panel's ATM IV (interpolated at k = 0): median
   -0.001 vol points, |.| p95 0.09. Entry IV minus the step-07 IV of the same contract in
   `vrp_panel_v3`: at most 0.13 vol points (the OTM leg versus the other leg of a pair that
   does not satisfy parity exactly). The model straddle at the settlement IV matches the
   settlement straddle to 4e-14 relative.
6. **Month-end duplicates.** Step 18's strike files repeat month-end dates in two adjacent
   monthly files (23,404 keys); all but one have identical settlements. The script keeps the
   row from the date's own month.
7. **Monte Carlo.** `tests/test_hedged.py` simulates GBM paths: with realised vol equal to
   implied, mean hedged P&L is zero within 3 standard errors; with realised at 75% of implied,
   it is within 35% of the constant-gamma variance-spread approximation.

### Futures and option tick proxies

Settlement price grids: futures 0.0001 early in the sample for 6A, 6C, 6E, 6N, 6S, then
0.00005; 6B 0.0001 throughout; 6J 1e-6, then 5e-7. Option grids (median): 5e-5 for
6A, 6C, 6E, 6N, 6S; 1e-4 for 6B; 5e-7 for 6J. Whether the trading tick equals the settlement
grid is an assumption.

### What surprised me

- The gap between the proxy and the tradeable P&L is mostly arithmetic (vol versus variance),
  not costs. Costs then remove what is left after 2012.
- The fixed-strike straddle's IV rises about a vol point between entry and exit on average,
  without any rise in ATM vol. A fixed strike drifts into the smile.
- 6N, flat on the proxy, is the worst root hedged (-0.73 vp per trade, t -2.94).

### What is not validated

- Costs: no bid-ask is used. The Databento pull has bid and ask statistics (stat types 7 and 8)
  that the pipeline has not processed; they would replace the cost grid.
- Settlement-to-settlement hedging is not executable at those prices.
- Legacy American options before mid-2017 are priced as European.
- The decomposition's residual is large on jump days (6S January 2015: about +20,000 USD of
  the -25,271); the total is exact, the split is a second-order approximation.
- This is one design. Different tenor, strike, hedge frequency or exit would give other numbers.

### Deviations from the plan

- Added after seeing the first run, as diagnostics (they do not change any trade): the split
  of vega P&L into ATM-level and smile parts, the variance-spread comparison, the
  "all except 6S 2015-01" rows (labelled as a sensitivity, never as the headline), and the
  model value of carried legs.
- Month-end duplicate rows in the strike files were found during the run and deduplicated
  (no effect on results: the duplicates were identical).

### Files

- `scripts/19_hedged_backtest.py`, `fxvrp/hedged.py`, `tests/test_hedged.py`
- `results/hedged/`: `summary_by_root_period.csv`, `cost_sensitivity.csv`,
  `decomposition.csv`, `yearly_by_root.csv` (per year and root sums), `aug2024_trades.csv`
  (one row per root: these are per-trade P&L, no prices), `checks.csv`. No per-trade rows
  otherwise and no prices are committed.
- Per-trade and per-day output: `$FX_VRP_WORK/clean_v3/vrp_v3/hedged_step19/` (not in git).
- Notebook: `notebooks/interactive/05_hedged_short_vol.py`; screenshots
  `docs/interactive/nb5_*.png`. Its HTML export would embed per-trade values from the local
  output, so it is not committed.

### Notebook visual choices

Rendered live with `marimo run` and headless Chromium, sliders and dropdowns moved, then
screenshotted. Alternatives were drawn from the same CSVs and compared by eye.

| Element | Tried | Kept | Why |
|---|---|---|---|
| Costs | net bars per root at the slider setting, gross marker, break-even column; vs net P&L against half-spread as one line per root | bars | the eight lines cross and overlap in the 0 to 0.3 vp region that matters; the bars plus the break-even column give exact values and react to the slider |
| Decomposition | one waterfall (pooled) with a period dropdown; vs stacked signed bars per root | waterfall | with signed parts stacked above and below zero the total needs a separate marker and the reader has to add bars by eye; the waterfall reads top to bottom as a bridge from proxy to hedged. Per-root parts stay in `decomposition.csv` |
| Mechanism annotation | label to the right of the marker; to the lower left | lower left | on the right it sat on the curve in the live render |
| Cumulative chart legend | inside the axes; below them | below | inside, it collided with the SNB annotation |
| Charts | matplotlib | matplotlib | same output live and in the static export; the other notebooks use it |
