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
