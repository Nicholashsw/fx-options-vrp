# Interactive notebooks (marimo)

Three [marimo](https://marimo.io) notebooks on CME currency futures options, priced with the
repository's Black-76 function (`fxvrp/black76.py`, r = 0, the convention step 07 uses).

| Notebook | Content | Data |
|---|---|---|
| `01_payoffs_and_structures.py` | calls, puts, call and put spreads, straddles, strangles, butterfly, risk reversal; expiry P&L vs Black-76 mark-to-market; exact max profit, max loss and breakevens, and how they move with IV | HYPOTHETICAL (6E-like defaults) |
| `02_greeks_lab.py` | delta, gamma, theta, vega against F, expiry and IV; theta = −½ΓF²σ² checked in code; a smile section (ATM, 25-delta RR and BF, or a free-hand curve) with strangle and risk-reversal prices and the implied distribution | HYPOTHETICAL |
| `03_vrp_evidence_and_short_vol.py` | Part A: the committed results (`results/`, `results/tables/`) by series, period and root, with README numbers recomputed and asserted. Part B: a delta-hedged short straddle simulation with realised vol, implied vol, hedge interval, cost per hedge and jumps as controls | Part A EMPIRICAL, Part B HYPOTHETICAL |
| `04_empirical_smile.py` | strike-level smiles on 2024-08-05 (yen carry unwind) vs calm days, RR25/RR10/BF by root over time, ATM term structure and its inversion on high-vol days, wing mark-ups next to the ATM VRP, an exploratory 25-delta crossing check | EMPIRICAL, partial coverage (2010-06..2019-05 daily + 2024-08) |

Every notebook ends with the eight research questions and an interview-defence box.
Hypothetical sections carry a HYPOTHETICAL banner; the empirical section names the file each
chart reads. No raw or licensed data is read: Part A uses only the committed aggregates.

## Run

```
pip install "marimo>=0.26" wigglystuff==0.6.2 numpy pandas scipy statsmodels matplotlib
marimo edit notebooks/interactive/02_greeks_lab.py      # or: marimo run ...
```

Or, with `uv`, `marimo edit --sandbox notebooks/interactive/02_greeks_lab.py` installs the
dependencies listed in each notebook's `# /// script` header. The notebooks add the repository
root to `sys.path` to import `fxvrp`, so run them from a checkout. `wigglystuff` is used only
by notebook 2 and never by the core package.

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

| Element | Tried | Kept | Why |
|---|---|---|---|
| Strike and spot input on the payoff chart (nb 1) | wigglystuff `ChartPuck` (drag strikes on the chart) vs marimo sliders | sliders | ChartPuck dragging worked in a live session, but its chart must be rebuilt when any other control (IV, days, structure) changes, and rebuilding resets the dragged strikes to their defaults (checked with a scripted drag, then an IV change: strikes went from 1.039 back to 1.06). Dragged strikes also land off the 0.005 strike grid. Sliders keep state and show exact values. |
| Spot and time-to-expiry point (nb 2) | wigglystuff `Slider2D` vs two sliders | Slider2D | Both rendered. The pad has the same axes (F, days) as the gamma map beside the greek curves, so a drag traces a path through that map, for example time passing at the strike, where gamma explodes. Two sliders are more precise but move one axis at a time. Weakness: the pad has no axis labels, so the text and the map carry them. |
| Smile input (nb 2) | wigglystuff `CurveEditor` (free-hand knots) vs three sliders for market quotes (ATM, 25-delta RR, BF) | both, quotes by default | The quote sliders match how FX vols are quoted and give arbitrage-free smiles over normal ranges. The free-hand curve is kept as a second mode because drawing a steep wing is the quickest way to see a smile that implies a negative density. A first version that was quadratic in log-moneyness was dropped: its wings grew without bound and produced arbitrage at default values. |
| Charts | matplotlib | matplotlib | Renders identically in the live notebook and in the static export; legible in screenshots. |
| Period selection (nb 3) | `range_slider` | range_slider | Exact year bounds, works in the static export at its default. An Altair brush was not tried. |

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
