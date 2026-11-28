# Curriculum: from an option payoff to defending the results

Seven short lessons. Each one has a question, the intuition, the minimum maths, a worked
example from this repository, exercises (predict first, then check in the notebook named) and
interview questions with answers that include the limitations.

Every number below comes from `docs/curriculum_numbers.py`, which computes it from committed
files (`results/`), the repository's Black-76 code, or notebook 3's simulation at its default
settings. `tests/test_learning_docs.py` fails if a number here does not match. The four
2024-08 smile numbers in lesson 7 need the derived smile panel and are checked only when it is
present. Hypothetical examples use 6E-like terms: F = 1.08 USD per EUR, IV 7%, 30 days,
EUR 125,000 per contract.

---

## Lesson 1. What does a straddle cost, and what does that say about volatility?

**Open:** notebook 1, the chart (structure *straddle*), then the "Worked example" cell.

**Intuition.** A straddle (a call and a put at the same strike) pays the size of the move,
whichever way it goes. Its price is therefore the market's estimate of how far F will travel.
The buyer pays that estimate up front. If F moves less, the buyer loses.

**Maths.** Black-76 with r = 0 gives the price. Near the money

$$C + P \approx \sqrt{2/\pi}\,F\sigma\sqrt{T} \approx 0.8\,F\sigma\sqrt{T}.$$

The breakevens at expiry are K ± premium.

**Worked example.** The 30-day straddle at 1.08 and IV 7% costs 0.01729 USD per EUR, or
USD 2,161 per contract. Breakevens: 1.0627 and 1.0973.

**Exercises**

1. Predict: if IV at entry rises from 7% to 8%, how far does each breakeven move? Check: notebook 1, *More controls*.
2. Predict: with 15 days left and F still at 1.08, is the dashed line (value today) above or below zero? Why?
3. Predict: a short straddle and a long strangle. Which has unlimited loss?

<details><summary>Answers</summary>

1. The premium becomes USD 2,470, so each breakeven moves out by 0.0025 (the premium change in USD per EUR). On a slope-1 leg a breakeven moves one for one with the premium.
2. Below. Half the time value has decayed but F has not moved, so the long straddle has lost theta and gained nothing from gamma.
3. The short straddle. The long strangle's loss is capped at its premium.
</details>

**Interview questions**

- *Why Black-76 and not Black-Scholes?* The underlying is a futures price with zero drift under the pricing measure. Black-76 is Black-Scholes with F in place of the forward. Limitation: pre-2017 CME FX options were American-style; the repository prices them as European.
- *What does the straddle price tell you?* The market's expected absolute move over the life of the option, under a lognormal model. It is an implied quantity, not a forecast with a track record.

---

## Lesson 2. What is the volatility risk premium, and how is it measured here?

**Open:** notebook 3, Part A (the reproduction check and the root chart).

**Intuition.** Option sellers insure buyers against large moves. If insurance is priced above
its expected payout, implied volatility will on average exceed the volatility that follows.
That gap is the volatility risk premium (VRP).

**Maths.** For each option cell: back out IV from the settlement price with Black-76
(ATM, r = 0, T = days / 365.25). Measure realised volatility (RV) on the *same futures
contract* the option is written on, over the next 30, 60 or 90 calendar days, annualised.
The payoff proxy is

$$\text{VRP} = \sigma_{\text{implied}} - \sigma_{\text{realised}} \quad \text{(vol points)}.$$

Matching the exact contract matters: a continuous front-month series would mix in roll jumps
that the option never sees.

**Worked example.** The IV back-out on a toy price: a 30-day ATM call worth 0.00864 USD per EUR
at F = 1.08 solves to IV = 7.00%. In the data, the static proxy across all roots and tenors has
mean 0.28 vol points, median 0.49, positive on 65.6% of days, NW63 t = 1.79. The yen has the
largest median spread (+0.87), NZD is flat (-0.03). By tenor the 30-day spread is 0.57 and the
90-day 0.49.

**Exercises**

1. Predict: is the naive t-statistic of the static proxy larger or smaller than the NW63 t? By how much? Check: `results/robust_strategy_summary_v3.csv`, column `t_naive`.
2. Predict: why is the mean (0.28) below the median (0.49)?
3. A colleague computes RV on the continuous front-month future. What goes wrong?

<details><summary>Answers</summary>

1. Much larger: 10.4 against 1.79. Consecutive days share most of their forward RV window, so the observations are not independent. Newey-West with 63 lags (about 90 calendar days of trading) allows for that.
2. Left skew. Most days pay a little; a few days lose a lot. Skew is -1.69.
3. Roll dates create artificial jumps in the series, which inflate RV and understate the VRP. The option settles on one contract, so RV must come from that contract.
</details>

**Interview questions**

- *Is 0.28 vol points worth trading?* On a 30-day 6E ATM straddle the vega is about USD 309 per vol point, so 0.28 vol points is roughly USD 85 per contract before costs. The option bid-ask spread, which this repository does not measure, decides whether anything is left. Unknown, not shown.
- *Why is this a proxy and not P&L?* It is in vol, not variance; it is unhedged; there are no costs or margin; holding windows overlap. Lesson 3 shows what a hedged seller actually earns.

---

## Lesson 3. Delta hedging: why gamma pays for theta

**Open:** notebook 2 (drag the dot on the gamma map; read the "At the dot" table), then
notebook 3, Part B, the middle chart.

**Intuition.** A delta-hedged option has no exposure to the direction of F, only to how much it
moves. The long side pays time decay (theta) every day and earns from each move through gamma.
The short side is the mirror image. Over the option's life the seller wins if the market moves
less than implied volatility said it would.

**Maths.** For Black-76 with r = 0, exactly:

$$\Theta = -\tfrac12\,\Gamma F^2\sigma^2 .$$

Over one hedge interval the hedged long option earns $\tfrac12\Gamma(\Delta F)^2 + \Theta\,\Delta t$.
That is zero when $(\Delta F)^2 = \sigma^2F^2\Delta t$, a move of exactly one implied standard
deviation. Summed over the life:

$$\Pi_{\text{short, hedged}} \approx \sum_i \tfrac12\,\Gamma_i F_i^2\,(\sigma_{imp}^2 - \sigma_{real}^2)\,\Delta t .$$

**Worked example.** The 30-day ATM straddle at 7%: gamma 0.368 delta per 1 cent, theta
-36.0 USD per day, vega USD 309 per vol point. A one-standard-deviation day is a move of
0.00396 USD per EUR; it earns ½Γ(ΔF)² = USD 36.0, which cancels the theta exactly. In the
notebook 3 simulation, hedging daily leaves a hedging-error standard deviation of USD 68 on
paths without a jump; hedging 24 times a day cuts it to USD 7, but futures costs rise from
USD 13 to USD 54.

**Why the repository's proxy is not this P&L.** The proxy weights every day equally and uses
volatility (σ), not variance (σ²). The hedged P&L weights each day by $\Gamma F^2$, which is
largest near the strike and near expiry, and depends on variance, so a few large days count far
more than in the proxy. The proxy also ignores costs and the path.

**What a hedged seller actually earned.** Step 19 sells a one-month ATM straddle in every
currency each month, hedges it daily at the futures settle and marks it at settlements
(`docs/hedged_backtest.md`, notebook 5). Averaged across currencies each month, it earns 0.02
vol points per trade over the whole sample (NW t 0.14): 0.83 (t 2.58) from 2010 to 2012 and
-0.14 (t -1.02) from 2013, before any option bid-ask. Most of the proxy's premium goes in the
step from volatility to variance, not in costs. Treat this as one design with assumed costs,
not as a tradeable record.

**Exercises**

1. Predict: raise IV from 7% to 9% in notebook 2. Does ATM gamma go up or down? Theta?
2. Predict: drag the dot to 4 days at the strike. What happens to gamma, theta and vega?
3. Predict: in notebook 3, set realised vol to 8% with 7% sold and no jumps. Sign of the mean P&L?

<details><summary>Answers</summary>

1. Gamma falls (Γ is proportional to 1/σ at the money: a wider distribution, less curvature at the strike). Theta rises in size, because it scales with Γσ², so with σ overall.
2. Gamma and theta grow (Γ grows like 1/√T at the money); vega shrinks (it grows like √T).
3. Negative. The seller pays ½Γ(ΔF)² on moves larger than the theta it collects.
</details>

**Interview questions**

- *Why does theta equal −½ΓF²σ²?* The Black-76 PDE with r = 0 is $\partial_t V + \tfrac12\sigma^2F^2\partial_{FF}V = 0$: no drift or carry term, so time decay and curvature balance.
- *Can you hedge away the risk of a short straddle?* Only the direction. The variance risk remains, and jumps cannot be hedged by trading futures between them.

---

## Lesson 4. Selling volatility is short a jump

**Open:** notebook 3, Part B (headline line and left chart), and Part A (the heat map, 2022 column).

**Intuition.** A short option position earns a small premium most days and loses a lot when the
market gaps. The hedge cannot trade inside the gap, so the seller takes the full convexity
loss. This is selling insurance.

**Maths.** Over a jump of size J the hedged short position loses about ½ΓF²J², and more
precisely the full change in option value minus the delta times the move. No hedge frequency
changes that.

**Worked example.** Simulation defaults (HYPOTHETICAL: 7% sold, 6.5% realised, 5% chance of a 3%
jump, daily hedge): mean net P&L +43 USD per straddle, positive on 66% of paths, but the worst
1% lose more than USD 2,913, skew -3.80. On jump paths the gamma-theta carry misstates the loss
by USD 505 on average (gamma falls as F moves away from the strike). In the data, the static
proxy has skew -1.69 and excess kurtosis 7.0, and 2022 was negative for 7 of 7 roots (6J
-1.69, 6E -0.99 vol points in that year's median).

**Exercises**

1. Predict: set the jump probability to 0. Does the skew get closer to zero? Does the mean rise?
2. Predict: hedge 24 times a day. Does the 1% tail shrink?
3. Why was 2022 bad for every currency at once?

<details><summary>Answers</summary>

1. Yes to both: the left tail came from the jump paths. Read the new numbers off the headline line.
2. Barely: the worst 1% still lose more than USD 2,781. More frequent hedging reduces noise on paths without jumps, not the loss inside a jump.
3. Realised volatility rose across currencies together (plausibly the rate-hiking cycle and the dollar rally; not tested here), so the premium collected was smaller than the moves paid out everywhere. Diversifying across roots does not help when the shock is common.
</details>

**Interview questions**

- *Why is the payoff left-skewed?* The seller is short convexity: gains are capped at the premium, losses grow with the square of the move.
- *How would you size a short-vol book?* By the tail, not the mean: stress the position with a jump and with a 2022-type year. The repository does not do this with real P&L.

---

## Lesson 5. The cross-sectional rule and the best-of-twelve problem

**Open:** notebook 3, Part A, *Payoff series* = top-1.

**Intuition.** If one currency's IV is far above its own recent history, the market may be
over-paying for protection there. Selling only that currency each day should earn more than
selling all of them.

**Maths.** Signal: IV z-score against the trailing 252 observations, known at t−1. Each day and
tenor, short the root with the highest z-score.

**Worked example.** The top-1 rule has mean 0.51 vol points (static: 0.28), positive on 67.2%
of days, NW63 t = 2.41 and 2.71 on 21-day-spaced observations. It has the highest NW63 t of
the 12 variants in `results/robust_strategy_summary_v3.csv`. A t of 2.41 alone gives a
two-sided p of 0.016. A Bonferroni correction for 12 tries multiplies it to 0.19.

**Exercises**

1. Predict: is top-2 better or worse than top-1? Check the summary CSV.
2. Predict: after correcting for 12 tries, is the top-1 rule still significant at 5%?
3. What would convince you the rule is real?

<details><summary>Answers</summary>

1. Worse: the premium is concentrated in the single most elevated root.
2. No. Bonferroni is conservative (the 12 variants are highly correlated, so the true correction is milder), but the honest statement is "promising, not established".
3. A start date fixed in advance and data the rule has never seen (after 2026-06), after option bid-ask costs, plus an economic reason why the most elevated currency is overpriced rather than facing real event risk.
</details>

**Interview questions**

- *Isn't this data mining?* Partly. 12 variants were tried and the best is reported. The repository says so, shows all 12, and treats the result as a hypothesis for out-of-sample testing.
- *Why might the most IV-elevated currency be the right one to sell?* Fear tends to overshoot after shocks, so IV stays high after realised vol has calmed. The alternative is that its IV is high because a real event is coming, in which case selling it is selling the jump of lesson 4.

---

## Lesson 6. The 2010-2012 versus 2013-2026 split

**Open:** notebook 3, Part A, the "Post-hoc finding" box, then move *Years* to 2013-2026.

**Intuition.** A full-sample average can be carried by one period. Checking sub-periods shows
whether a premium is a persistent feature or a regime.

**Worked example.** Static proxy: 1.37 vol points in 2010-2012 (NW63 t = 3.86) and 0.06 in
2013-2026 (t = 0.41). Top-1 rule: 0.69 (t = 0.67) and 0.49 (t = 2.61).

**What it means.** The static premium is almost all euro-crisis era. From 2013 it is zero for
practical purposes. The top-1 rule is positive in both periods and is the only series
significant after 2012. The split was chosen after looking at yearly means, so it describes
the sample and is not a test.

**Exercises**

1. Predict: with years 2013-2026, is the static mean above or below its median?
2. Predict: which is more robust across the split, static or top-1?
3. Why is "significant after 2012" not an out-of-sample result?

<details><summary>Answers</summary>

1. Below (the table under the chart shows both). Left skew persists after 2012 for both series.
2. Top-1: positive in both halves; static collapses after 2012.
3. The 2013 date was picked by looking at the same data, and the top-1 rule was itself picked from 12 on the full sample.
</details>

**Interview questions**

- *So is there a VRP in CME FX options?* Over the full sample, positive but not significant (t = 1.79), and since 2013 near zero. I would not call the static premium persistent.
- *Why was 2010-2012 different?* Not tested here. The euro crisis raised implied vol more than the vol that followed, but that is a hypothesis.

---

## Lesson 7. The smile: risk reversals by currency

**Open:** notebook 4, sections 1 and 2; notebook 2's smile section for the mechanics.

**Intuition.** IV differs by strike. The 25-delta risk reversal RR25 = σ(25Δ call) − σ(25Δ put)
says which tail the market pays more to insure. Each CME future is quoted in USD per unit of
foreign currency, so a call on 6J pays when the yen strengthens.

**Worked example.** Median monthly RR25, 20-45 day smiles, 2010-06 to 2026-06: yen +0.83
(positive in 87% of months), CHF +0.17, EUR -0.46, AUD -1.01 (positive in 0% of months).
Yen calls are dear because the yen rallies when carry trades unwind. On 2024-08-05 the 6J
near-30-day ATM vol was 15.69% against 11.30% on 2024-08-01, and RR25 went from +2.09 to +3.92.

**Caveat: these are settlement curves.** Near-ATM put-call parity holds to machine precision in
108 of 193 months, which shows CME sets calls and puts from one curve. It does not show that the
wings traded. The smile is the exchange's end-of-day curve.

**Exercises**

1. Predict: in OTC USD/JPY terms, is the yen's risk reversal positive or negative?
2. Predict: in notebook 2, set RR to -3 and BF to 0. What happens to the left tail of the implied distribution?
3. Why might AUD skew be persistently negative?

<details><summary>Answers</summary>

1. Negative. A yen call is a USD/JPY put, so the same smile is a negative USD/JPY risk reversal.
2. It gets heavier: puts are priced at higher vol, so the implied density puts more mass in the far left tail. Push further and the density can turn negative, an arbitrage.
3. AUD is a risk-on, commodity-linked currency. It falls in sell-offs, so demand for AUD puts is steady.
</details>

**Interview questions**

- *Does a positive butterfly mean selling wings makes money?* No. It means wings are priced above flat vol. Whether they pay out less than they cost needs realised tail outcomes; notebook 4's crossing check is weak and ignores how far beyond the strike the price went.
- *How do you know the IVs are clean?* Partly. Parity holds on settlements, prices below two ticks or at intrinsic are dropped, IV is kept between 1% and 60%. Settlements are not trades.
