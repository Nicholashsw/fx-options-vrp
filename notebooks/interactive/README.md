# Interactive notebooks (marimo)

Five [marimo](https://marimo.io) notebooks on CME currency futures options, priced with the
repository's Black-76 function (`fxvrp/black76.py`, r = 0, the convention step 07 uses).

| Notebook | Content | Data |
|---|---|---|
| `01_payoffs_and_structures.py` | calls, puts, spreads, straddle, strangle, butterfly, risk reversal; expiry P&L vs value today; max profit, max loss and breakevens drawn on the chart; a sentence that says what the last change did and why | HYPOTHETICAL (6E-like defaults) |
| `02_greeks_lab.py` | delta, gamma, theta, vega against F, expiry and IV; theta = −½ΓF²σ² checked in code; a smile section (ATM, 25-delta RR and BF, or a free-hand curve) with strangle and risk-reversal prices and the implied distribution | HYPOTHETICAL |
| `03_vrp_evidence_and_short_vol.py` | Part A: the committed results (`results/`, `results/tables/`) by series, period and root, with README numbers recomputed and asserted. Part B: a delta-hedged short straddle simulation with realised vol, implied vol, hedge interval, cost per hedge and jumps as controls | Part A EMPIRICAL, Part B HYPOTHETICAL |
| `04_empirical_smile.py` | strike-level smiles on 2024-08-05 (yen carry unwind) vs calm days, RR25/RR10/BF by root over time, ATM term structure and its inversion on high-vol days, wing mark-ups next to the ATM VRP, an exploratory 25-delta crossing check | EMPIRICAL, 2010-06 to 2026-06 (2017-06 has no 20-105 day smiles) |
| `05_hedged_short_vol.py` | delta-hedged short ATM straddles from settlements (step 19): per-root and per-period results, the proxy-to-hedged decomposition, cost sliders with break-evens, the SNB day and August 2024 | EMPIRICAL (settlement marks, assumed costs); one hypothetical mechanism chart |

Every notebook ends with the eight research questions and an interview-defence box.
Hypothetical sections carry a HYPOTHETICAL banner; the empirical section names the file each
chart reads. No raw or licensed data is read: Part A uses only the committed aggregates.

## Run

```
pip install "marimo>=0.26" wigglystuff==0.6.2 numpy pandas scipy statsmodels matplotlib pyarrow
marimo edit notebooks/interactive/02_greeks_lab.py      # or: marimo run ...
```

Or, with `uv`, `marimo edit --sandbox notebooks/interactive/02_greeks_lab.py` installs the
dependencies listed in each notebook's `# /// script` header. The notebooks add the repository
root to `sys.path` to import `fxvrp`, so run them from a checkout. `wigglystuff` is used only
by notebook 2 (the drag pad on the gamma map and the free-hand smile) and never by the core package.

Notebook 4 needs the derived smile panel from step 18 (licensed-data-derived, not in the repo),
found through `FX_SMILE_DIR` (default `~/datasets/derived/fx_options_smile`). Without it the
notebook falls back to the committed monthly aggregates in `results/smile/` and skips the daily
and strike-level charts.

Static exports (code included) for notebooks 1 to 3 are in `html/`. Notebook 4's export embeds
row-level values from the derived panel, so it is gitignored; its screenshots are in
`docs/interactive/nb4_*.png`. Rebuild an export with

```
marimo export html notebooks/interactive/03_vrp_evidence_and_short_vol.py -o notebooks/interactive/html/03_vrp_evidence_and_short_vol.html
```

The static pages show each control at its default value; moving a control needs a running
kernel (`marimo edit` or `marimo run`). Part B uses a fixed seed (7, editable) and 4,000
paths, so its numbers reproduce exactly.

Screenshots: `docs/interactive/nb1_payoff.png`, `nb2_greeks.png`, `nb2_smile.png`,
`nb3_empirical.png`, `nb3_simulation.png`, `nb4_snapshot_2024-08.png`, `nb4_rr25_by_root.png`,
`nb4_term_structure.png`.

## Visual choices (what was tried, what was kept)

Each choice was rendered live (`marimo run`, headless Chromium), clicked or dragged by a
script, and screenshotted.

| Element | Tried | Kept | Why |
|---|---|---|---|
| Strike input on the payoff chart (nb 1) | (a) wigglystuff `ChartPuck`, redone: built once with `from_callback`, other controls call `redraw()`, strikes kept in a dict across rebuilds and snapped to a 0.0025 grid; (b) sliders with strikes held in `mo.state`; (c) an Altair chart with the same sliders and a hover read-out | (b) sliders + matplotlib | (a) now works: a scripted drag from 1.08 to 1.0912 landed on 1.0900, and the strike survived an IV change and a switch to strangle and back. It still lost: `from_callback` fixes the axis limits, so the chart cannot zoom to the structure; the dot sits on the zero line, not on the payoff kink; every drag step re-renders a PNG in Python. (b) shows exact strike values, keeps them across structures (checked: 1.06/1.11 survived IV and structure changes), and lets the chart re-zoom and re-place the max profit, max loss and breakeven labels. (c) gives a useful hover read-out of P&L at any F, but its text labels collided with the lines and it needs about twice the code for the same annotations. |
| Controls on nb 1 | 10 sliders visible at once (old) vs structure, side, 1-2 strikes and days left, with IV, IV change and entry price in an accordion | the second | A first-time reader needs only "which structure, which strikes, how much time"; IV is one click away. The old midpoint rule for single-strike structures is gone: a straddle has one *Strike* slider. |
| "What changed" line (nb 1) | none vs one sentence built from the previous and current state (`mo.state`) | sentence | It names the input that moved and the mechanism: premium change, breakeven shift equal to the premium change on slope-1 legs, theta for time, vega for IV. |
| Spot and time-to-expiry point (nb 2) | `Slider2D` beside the map (old) vs two sliders vs `ChartPuck` on the gamma map itself | `ChartPuck` on the map | The old pad was a blank grey square with no axes. Dragging the dot on the labelled map (F in USD per EUR, days to expiry, gamma contours) puts the control where the explanation is. Built once; strike, IV and position changes call `redraw()`, so the dot does not reset (checked: dragged to 4 days, then IV 7% to 9%, dot stayed). |
| Smile input (nb 2) | quote sliders and a free-hand `CurveEditor` side by side with a mode radio (old) vs quote sliders visible, free-hand curve in an accordion | the second | Three visible sliders; the CurveEditor's own play bar and curve dropdown confused the page and are now behind "Advanced". The construction maths moved below the chart. |
| Part B simulation (nb 3) | 7 controls, 3 small charts, a 12-row and a 7-row table (old) vs 3 controls (IV sold, realised vol, jump probability), a one-line headline, the same 3 charts relabelled, tables in an accordion | the second | The headline sentence states mean, share positive and the 1% tail before any chart. The sweep chart now shows only hedging noise and cost against labelled hedge intervals. |
| RR25 over time (nb 4) | 4 roots overlaid on one axis vs one panel per root with a shared y axis | panels | Overlaid monthly lines crossed constantly; separate panels show each root's sign and the 2020 yen spike at a glance. |
| Period selection (nb 3) | `range_slider` | range_slider | Now shows the selected years. |

## Validation

* `marimo export html` runs every notebook without cell errors; a headless-browser check of
  each export finds no traceback text. The only console message is an SVG `height="auto"`
  warning from the CurveEditor widget's JavaScript.
* Notebook 3 asserts that the static mean (0.2766), the top-1 mean (0.5126) and their NW63
  t-statistics (1.7906, 2.4139), recomputed from `results/strategy_daily_payoff.csv` with
  `fxvrp.stats.nw_t`, equal `results/robust_strategy_summary_v3.csv`, that the README states
  them, and that `table_4` has all seven roots negative in 2022.
* `tests/test_black76.py` checks the pricer against Hull's put-on-futures example (1.12),
  put-call parity, finite-difference greeks, the theta-gamma identity, and bit-for-bit
  equality with the formula step 07 used before it moved to `fxvrp/black76.py`.
