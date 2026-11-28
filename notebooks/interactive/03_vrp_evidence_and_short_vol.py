# /// script
# requires-python = ">=3.10"
# dependencies = ["marimo>=0.26", "numpy", "pandas", "scipy", "statsmodels", "matplotlib"]
# ///
import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium")


@app.cell
def _():
    import sys

    import marimo as mo
    import matplotlib.pyplot as plt
    import numpy as np
    import pandas as pd

    ROOT = mo.notebook_dir().parents[1]
    sys.path.insert(0, str(ROOT))
    from fxvrp.black76 import greeks, price
    from fxvrp.stats import nonoverlap_t, nw_t

    CONTRACT = 125_000  # EUR per 6E contract
    TICK = 0.00005  # 6E futures tick in USD per EUR (USD 6.25 per contract)

    def md_table(df, fmt="{:,.0f}"):
        """Markdown table from a DataFrame; fmt may be a dict of column -> format."""
        f = {c: (fmt.get(c, "{:,.0f}") if isinstance(fmt, dict) else fmt) for c in df.columns}
        rows = ["| " + " | ".join(map(str, df.columns)) + " |", "|" + "---|" * len(df.columns)]
        rows += ["| " + " | ".join(f[c].format(v) if isinstance(v, (int, float)) else str(v)
                                   for c, v in r.items()) + " |" for _, r in df.iterrows()]
        return "\n".join(rows)

    return (CONTRACT, ROOT, TICK, greeks, md_table, mo, nonoverlap_t, np, nw_t, pd, plt,
            price)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # 3. The volatility risk premium: evidence, then a short-vol simulation

    This notebook has two parts that must not be confused.

    * **Part A, EMPIRICAL.** Read-only exploration of aggregates the pipeline committed to
      `results/` and `results/tables/`. No new data, no new estimation beyond re-computing
      summary statistics on the committed daily series.
    * **Part B, HYPOTHETICAL SIMULATION.** A delta-hedged short straddle on simulated futures
      paths, to show what the empirical payoff proxy leaves out: hedging, costs and tails.

    The empirical payoff proxy is **IV minus the realised volatility that followed**, in annualised
    vol points, averaged over the selected cells each day. It is not P&L: no hedging, no
    costs, no margin, and holding windows overlap from one day to the next.
    """)
    return


@app.cell
def _(ROOT, pd):
    daily = pd.read_csv(ROOT / "results" / "strategy_daily_payoff.csv", parse_dates=["date"])
    summary = pd.read_csv(ROOT / "results" / "robust_strategy_summary_v3.csv",
                          index_col="strategy")
    t1 = pd.read_csv(ROOT / "results" / "tables" / "table_1_vrp_by_root.csv",
                     index_col="economic_root")
    t2 = pd.read_csv(ROOT / "results" / "tables" / "table_2_vrp_by_tenor.csv")
    t4 = pd.read_csv(ROOT / "results" / "tables" / "table_4_yearly_median_vrp_by_root.csv",
                     index_col="year")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    return daily, readme, summary, t1, t2, t4


@app.cell
def _(daily, mo, nw_t, readme, summary, t4):
    # Reproduce README numbers from the committed daily series and assert they match.
    _checks = []
    for _col, _name, _txt in (("static", "static_all_roots_all_tenors", "NW63 t = 1.79"),
                              ("xs_top1", "xs_top1_iv_z_by_date_tenor", "NW63 t = 2.41")):
        _y = daily[_col].dropna().to_numpy()
        _m, _t = round(float(_y.mean()), 4), round(nw_t(_y, 63), 4)
        assert len(_y) == summary.loc[_name, "n_days"]
        assert _m == summary.loc[_name, "mean"], (_m, summary.loc[_name, "mean"])
        assert _t == summary.loc[_name, "t_nw63"], (_t, summary.loc[_name, "t_nw63"])
        assert _txt in readme
        _checks.append(f"| {_name} | {len(_y):,} | {_m:.4f} | {_t:.4f} | `{_txt}` |")
    neg_2022 = int((t4.loc[2022] < 0).sum())
    assert neg_2022 == 7 and "2022 is negative for all seven roots" in readme
    mo.md(f"""
    ## Part A. EMPIRICAL: what the committed results say

    /// details | Reproduction check (asserted in code)
    Recomputed here from `results/strategy_daily_payoff.csv` with `fxvrp.stats.nw_t`, and
    compared with `results/robust_strategy_summary_v3.csv` and the README text:

    | strategy | days | mean (vol pts) | NW63 t | README says |
    |---|---|---|---|---|
    {chr(10).join(_checks)}

    `table_4`: 2022 median VRP is negative for {neg_2022} of 7 roots (README: all seven).
    ///

    **Prior belief (from the README and paper).** The VRP is positive on average (implied above
    realised in 6 of 7 roots), the payoff is left-skewed like selling insurance, 2022 is
    negative for every root, and the static premium is only marginally significant
    (NW63 t = 1.79). The box below shows how much of that depends on the period.
    """)
    return


@app.cell(hide_code=True)
def _(daily, mo, nw_t):
    def _sub(col, a, b):
        _y = daily[(daily.date.dt.year >= a) & (daily.date.dt.year <= b)][col].dropna()
        return _y.mean(), nw_t(_y.to_numpy(), 63), len(_y)

    _s1, _s2 = _sub("static", 2010, 2012), _sub("static", 2013, 2026)
    _x1, _x2 = _sub("xs_top1", 2010, 2012), _sub("xs_top1", 2013, 2026)
    mo.md(f"""
    /// attention | Post-hoc finding: the static premium is almost all in 2010-2012
    Recomputed from `results/strategy_daily_payoff.csv`, mean daily payoff proxy in vol points:

    | series | 2010-2012 | 2013-2026 |
    |---|---|---|
    | static short vol (all roots, all tenors) | {_s1[0]:.2f} (NW63 t = {_s1[1]:.2f}, {_s1[2]:,} days) | {_s2[0]:.2f} (NW63 t = {_s2[1]:.2f}, {_s2[2]:,} days) |
    | top-1 most IV-elevated root | {_x1[0]:.2f} (NW63 t = {_x1[1]:.2f}, {_x1[2]:,} days) | {_x2[0]:.2f} (NW63 t = {_x2[1]:.2f}, {_x2[2]:,} days) |

    The full-sample static mean of 0.28 comes mostly from the first three years (a period that
    includes the euro crisis; why the spread was wider then is not tested here). From 2013 the
    static premium is indistinguishable from zero. The top-1 cross-sectional rule is positive in
    both periods and is the only series significant after 2012.

    **This split was chosen after looking at the yearly means**, so it is a description of the
    sample, not a test, and the 2013 break is not an out-of-sample start date.
    **Belief update:** do not describe the static ATM premium as a persistent feature of CME FX
    options; on this evidence it was a regime. The top-1 rule's after-2012 numbers are the more
    relevant ones for it, but it is still the best of twelve variants, so it needs a genuinely
    new sample (data after 2026-06) before it is believed.
    ///
    """)
    return


@app.cell
def _(mo):
    strat = mo.ui.dropdown({"static short vol (all roots, all tenors)": "static",
                            "top-1 most IV-elevated root per date and tenor": "xs_top1"},
                           value="static short vol (all roots, all tenors)",
                           label="Payoff series")
    years = mo.ui.range_slider(2010, 2026, step=1, value=[2010, 2026],
                               label="Years (first, last)", show_value=True)
    mo.hstack([strat, years], justify="start", gap=3)
    return strat, years


@app.cell
def _(daily, nonoverlap_t, np, nw_t, pd, strat, years):
    _lo, _hi = years.value
    sel = daily[(daily.date.dt.year >= _lo) & (daily.date.dt.year <= _hi)][["date", strat.value]]
    sel = sel.dropna()
    y_sel = sel[strat.value].to_numpy()
    stats_sel = {
        "days": len(y_sel),
        "mean (vol pts)": y_sel.mean(),
        "median": np.median(y_sel),
        "positive days %": 100 * (y_sel > 0).mean(),
        "skew": pd.Series(y_sel).skew(),
        "1% quantile": np.quantile(y_sel, 0.01),
        "NW63 t": nw_t(y_sel, 63) if len(y_sel) > 130 else np.nan,
        "t, 21-day spaced": nonoverlap_t(y_sel)[0] if len(y_sel) > 231 else np.nan,
    }
    return sel, stats_sel, y_sel


@app.cell
def _(mo, np, plt, sel, stats_sel, strat, y_sel):
    _fig, (_a1, _a2) = plt.subplots(1, 2, figsize=(12, 4), gridspec_kw={"width_ratios": [2, 1]})
    _a1.plot(sel.date, sel[strat.value].cumsum(), color="#1d3557", lw=1.4)
    _a1.axvspan(np.datetime64("2022-01-01"), np.datetime64("2022-12-31"), color="#e63946",
                alpha=0.12, label="2022")
    _a1.axhline(0, color="#555", lw=0.7)
    _a1.set_ylabel("cumulative sum of daily proxy (vol pts)")
    _a1.set_title("Cumulative payoff proxy (sum of overlapping IV − RV spreads; not P&L)",
                  fontsize=10)
    _a1.legend(frameon=False, fontsize=8)
    _a1.grid(alpha=0.25)
    _a2.hist(y_sel, bins=60, color="#457b9d")
    _a2.axvline(y_sel.mean(), color="#e63946", lw=1.5, label=f"mean {y_sel.mean():.2f}")
    _a2.axvline(np.median(y_sel), color="black", lw=1, ls="--",
                label=f"median {np.median(y_sel):.2f}")
    _a2.set_xlabel("daily payoff proxy (vol pts)")
    _a2.set_title("Distribution: mean below median = left skew", fontsize=10)
    _a2.legend(frameon=False, fontsize=8)
    _fig.suptitle("EMPIRICAL: results/strategy_daily_payoff.csv", fontsize=11)
    _fig.tight_layout()
    _tbl = "| " + " | ".join(stats_sel) + " |\n|" + "---|" * len(stats_sel) + "\n| " + " | ".join(
        f"{v:,.0f}" if k == "days" else f"{v:.2f}" for k, v in stats_sel.items()) + " |"
    mo.vstack([_fig, mo.md(f"**{strat.selected_key}, {sel.date.dt.year.min()} to "
                           f"{sel.date.dt.year.max()}**\n\n" + _tbl)])
    return


@app.cell
def _(mo, t1):
    root = mo.ui.dropdown(list(t1.index), value="6E", label="Currency root")
    root
    return (root,)


@app.cell
def _(mo, np, plt, root, t1, t2, t4):
    _fig, (_a1, _a2) = plt.subplots(1, 2, figsize=(12, 4), gridspec_kw={"width_ratios": [1, 1.4]})
    _s = t4[root.value]
    _a1.bar(_s.index, _s.values, color=np.where(_s.values < 0, "#e63946", "#2a9d8f"))
    _a1.axhline(0, color="#555", lw=0.7)
    _a1.set_title(f"{root.value}: median IV − RV by year (vol pts), table_4", fontsize=10)
    _a1.set_xlabel("year")
    _a1.set_xticks(_s.index[::2])
    _a1.grid(alpha=0.25, axis="y")
    _vmax = np.nanmax(np.abs(t4.values))
    _im = _a2.imshow(t4.T.values, cmap="RdBu", vmin=-_vmax, vmax=_vmax, aspect="auto")
    _a2.set_yticks(range(len(t4.columns)), t4.columns)
    _a2.set_xticks(range(len(t4.index)), t4.index, rotation=90, fontsize=8)
    _i = list(t4.columns).index(root.value)
    _a2.add_patch(plt.Rectangle((-0.5, _i - 0.5), len(t4.index), 1, fill=False, ec="black",
                                lw=1.5))
    _a2.set_title("All roots: median IV − RV by year (blank = no data)", fontsize=10)
    _fig.colorbar(_im, ax=_a2, label="vol pts")
    _fig.suptitle("EMPIRICAL: results/tables/table_4_yearly_median_vrp_by_root.csv", fontsize=11)
    _fig.tight_layout()
    _r = t1.loc[root.value]
    mo.vstack([_fig, mo.md(f"""
    **{root.value}, full sample (table_1):** median IV {_r.median_iv:.2f}%, median realised
    vol {_r.median_rv:.2f}%, median IV − RV {_r.median_vrp_spread:+.2f} vol points. Median of
    the difference is not the difference of medians, so the last number need not equal
    IV − RV. By tenor (all roots, table_2): 30d {t2.median_vrp_spread[0]:.2f}, 60d
    {t2.median_vrp_spread[1]:.2f}, 90d {t2.median_vrp_spread[2]:.2f} vol points, positive in
    about {t2.positive_pct.mean():.0f}% of cells.
    """)])
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Part B. HYPOTHETICAL SIMULATION: a delta-hedged short straddle

    /// attention | HYPOTHETICAL
    Simulated futures paths (geometric Brownian motion, optional jump), 6E-like contract terms,
    illustrative costs. Nothing in Part B is market data. Fixed random seed.
    ///

    Sell one 30-day ATM straddle at implied vol $\sigma_{imp}$, delta-hedge with futures at
    the chosen interval using Black-76 deltas at $\sigma_{imp}$, hold to expiry. Over each
    hedge interval the hedged short option earns theta and pays gamma:

    $$\Pi \approx \sum_i \tfrac12\,\Gamma_i\left(\sigma_{imp}^2F_i^2\,\Delta t-\Delta F_i^2\right)
    \;\approx\;\sum_i \tfrac12\,\Gamma_iF_i^2\left(\sigma_{imp}^2-\sigma_{real}^2\right)\Delta t
    \;-\;\text{costs}.$$

    The first sum is the **gamma-theta carry** on the realised path. The gap between it and the
    true P&L is **hedging error** (discrete hedging, higher-order terms, jumps). Costs are a
    half-spread in futures ticks paid on every change in the hedge, including set-up and
    unwind.
    """)
    return


@app.cell
def _(mo):
    s_imp = mo.ui.slider(3.0, 15.0, step=0.25, value=7.0, label="Implied vol sold (%)",
                         show_value=True)
    s_real = mo.ui.slider(3.0, 15.0, step=0.25, value=6.5, label="Realised vol of paths (%)",
                          show_value=True)
    hedge = mo.ui.dropdown({"every 5 days": 0.2, "every 2 days": 0.5, "daily": 1.0,
                            "4 times a day": 4.0, "24 times a day": 24.0},
                           value="daily", label="Hedge interval")
    cost_ticks = mo.ui.slider(0.0, 2.0, step=0.25, value=0.5,
                              label="Cost per futures traded (ticks of USD 6.25)",
                              show_value=True)
    jump_p = mo.ui.slider(0.0, 0.5, step=0.01, value=0.05,
                          label="Probability of a jump during the 30 days", show_value=True)
    jump_size = mo.ui.slider(0.0, 6.0, step=0.25, value=3.0, label="Jump size (% of F)",
                             show_value=True)
    seed = mo.ui.number(0, 10_000, value=7, label="Random seed")
    mo.vstack([
        mo.hstack([s_imp, s_real, jump_p], justify="start", gap=2),
        mo.accordion({"More controls: hedge interval, cost, jump size, seed":
                      mo.vstack([hedge, cost_ticks, jump_size, seed])}),
    ])
    return cost_ticks, hedge, jump_p, jump_size, s_imp, s_real, seed


@app.cell
def _(CONTRACT, TICK, greeks, jump_p, jump_size, np, price, s_imp, s_real, seed):
    DAYS, STEPS_PER_DAY, N_PATHS, F0 = 30, 24, 4000, 1.08
    TAU0 = DAYS / 365.25
    n_steps = DAYS * STEPS_PER_DAY
    dt = TAU0 / n_steps

    # one set of paths on a fine grid; every hedge interval uses the same paths
    _rng = np.random.default_rng(int(seed.value))
    _sr = s_real.value / 100
    _z = _rng.standard_normal((N_PATHS, n_steps))
    _logret = _sr * np.sqrt(dt) * _z - 0.5 * _sr**2 * dt
    has_jump = _rng.random(N_PATHS) < jump_p.value
    _jump_step = _rng.integers(0, n_steps, N_PATHS)
    _jump_sign = np.where(_rng.random(N_PATHS) < 0.5, -1.0, 1.0)
    _logret[has_jump, _jump_step[has_jump]] += np.log1p(
        _jump_sign[has_jump] * jump_size.value / 100)
    paths = F0 * np.exp(np.concatenate([np.zeros((N_PATHS, 1)),
                                        np.cumsum(_logret, axis=1)], axis=1))
    realised_vol = np.sqrt((_logret**2).sum(axis=1) / TAU0)

    def run(hedges_per_day, cost_in_ticks):
        """Short ATM straddle, delta-hedged at sigma_imp. Returns per-path USD arrays."""
        si = s_imp.value / 100
        every = int(round(STEPS_PER_DAY / hedges_per_day))
        idx = np.arange(0, n_steps, every)
        F = paths[:, idx]
        F_next = paths[:, np.r_[idx[1:], n_steps]]
        tau = TAU0 - idx * dt
        g_c = greeks(F, F0, tau, si, 1)
        delta = 2 * g_c["delta"] - 1  # straddle delta (call + put)
        gamma = 2 * g_c["gamma"]
        hold = delta  # short straddle has delta -delta, hedge holds +delta futures
        hedge_pnl = (hold * (F_next - F)).sum(axis=1)
        premium = float(price(F0, F0, TAU0, si, 1) + price(F0, F0, TAU0, si, -1))
        payoff = np.abs(paths[:, -1] - F0)
        pnl_gross = premium - payoff + hedge_pnl
        traded = (np.abs(np.diff(hold, axis=1, prepend=0.0)).sum(axis=1)
                  + np.abs(hold[:, -1]))
        cost = traded * cost_in_ticks * TICK
        h = np.diff(np.r_[idx, n_steps]) * dt
        carry = (0.5 * gamma * (si**2 * F**2 * h - (F_next - F) ** 2)).sum(axis=1)
        expected = (0.5 * gamma * F**2 * (si**2 - realised_vol[:, None] ** 2) * h).sum(axis=1)
        return {k: v * CONTRACT for k, v in dict(
            net=pnl_gross - cost, gross=pnl_gross, cost=cost, carry=carry,
            hedge_error=pnl_gross - carry, expected=expected, premium=premium).items()}

    return F0, TAU0, has_jump, run


@app.cell
def _(cost_ticks, has_jump, hedge, np, pd, run):
    res = run(hedge.value, cost_ticks.value)
    _n = res["net"]
    sim_stats = {
        "premium received (USD)": res["premium"],
        "mean net P&L (USD)": _n.mean(),
        "median net P&L": np.median(_n),
        "std": _n.std(),
        "skew": pd.Series(_n).skew(),
        "1% quantile": np.quantile(_n, 0.01),
        "positive %": 100 * (_n > 0).mean(),
        "mean cost": res["cost"].mean(),
        "mean carry": res["carry"].mean(),
        "mean ½ΓF²(σ²imp − σ²real)Δt": res["expected"].mean(),
        "hedge error std, no-jump paths": res["hedge_error"][~has_jump].std(),
        "mean hedge error, jump paths": (res["hedge_error"][has_jump].mean()
                                         if has_jump.any() else np.nan),
    }
    freqs = [0.2, 0.5, 1.0, 2.0, 4.0, 8.0, 24.0]
    _rows = []
    for _f in freqs:
        _r = run(_f, cost_ticks.value)
        _rows.append({"hedges per day": _f, "mean gross P&L": _r["gross"].mean(),
                      "std of P&L": _r["gross"].std(),
                      "hedge error std, no-jump paths": _r["hedge_error"][~has_jump].std(),
                      "mean cost": _r["cost"].mean(), "mean net P&L": _r["net"].mean()})
    sweep = pd.DataFrame(_rows)
    return res, sim_stats, sweep


@app.cell
def _(
    has_jump,
    hedge,
    md_table,
    mo,
    np,
    pd,
    plt,
    res,
    s_imp,
    s_real,
    sim_stats,
    sweep,
):
    _n = res["net"]
    _q1 = np.quantile(_n, 0.01)
    _fig, _ax = plt.subplots(1, 3, figsize=(13, 4.2), gridspec_kw={"width_ratios": [1.3, 1, 1]})
    _lo, _hi = np.quantile(_n, [0.002, 0.998])
    _ax[0].hist(np.clip(_n, _lo, _hi), bins=70, color="#457b9d")
    _ax[0].axvline(0, color="#555", lw=0.8)
    _ax[0].axvline(_n.mean(), color="#e63946", lw=1.8, label=f"mean {_n.mean():,.0f} USD")
    _ax[0].axvline(_q1, color="black", ls="--", lw=1.2, label=f"worst 1% of paths: below {_q1:,.0f}")
    _ax[0].set_xlabel("net P&L per straddle at expiry (USD)")
    _ax[0].set_ylabel("number of paths (of 4,000)")
    _ax[0].set_title("P&L across simulated paths", fontsize=10)
    _ax[0].legend(frameon=False, fontsize=8.5, loc="upper left")
    _ax[0].xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    _ax[1].scatter(res["carry"][~has_jump], res["gross"][~has_jump], s=3, alpha=0.3,
                   color="#1d3557", label="no jump")
    _ax[1].scatter(res["carry"][has_jump], res["gross"][has_jump], s=10, alpha=0.8,
                   color="#e76f51", label="path with a jump")
    _ax[1].legend(frameon=False, fontsize=8)
    _ax[1].xaxis.set_major_locator(plt.MaxNLocator(4))
    _ax[1].xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    _ax[1].yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    _l = np.quantile(np.r_[res["carry"], res["gross"]], [0.001, 0.999])
    _ax[1].plot(_l, _l, color="#e63946", lw=1)
    _ax[1].text(_l[1], _l[1], "actual = carry ", ha="right", va="bottom", fontsize=8,
                color="#e63946")
    _ax[1].set_xlabel("gamma-theta carry (USD)")
    _ax[1].set_ylabel("actual P&L before costs (USD)")
    _ax[1].set_title("Carry explains P&L, except on jumps", fontsize=10)
    _ax[1].grid(alpha=0.25)
    _ax[2].plot(sweep["hedges per day"], sweep["hedge error std, no-jump paths"], "^-",
                color="#457b9d", label="hedging noise (std, no-jump paths)")
    _ax[2].plot(sweep["hedges per day"], sweep["mean cost"], "s-", color="#e63946",
                label="mean futures cost")
    _ax[2].set_xscale("log")
    _ax[2].set_xticks([0.2, 1, 4, 24], ["every\n5 days", "daily", "4 a day", "24 a day"])
    _ax[2].set_ylabel("USD per straddle")
    _ax[2].set_title("Hedge more: less noise, more cost", fontsize=10)
    _ax[2].legend(frameon=False, fontsize=8)
    _ax[2].grid(alpha=0.25)
    _fig.suptitle(f"HYPOTHETICAL simulation: short 30-day ATM straddle, IV {s_imp.value}% sold, "
                  f"realised {s_real.value}%, hedged {hedge.selected_key}", fontsize=11)
    _fig.tight_layout()
    _head = (f"**Selling at {s_imp.value}% when paths realise {s_real.value}%:** premium "
             f"{sim_stats['premium received (USD)']:,.0f} USD, mean net P&L "
             f"{_n.mean():+,.0f} USD per straddle, positive on "
             f"{sim_stats['positive %']:.0f}% of paths, but the worst 1% of paths lose more "
             f"than {-_q1:,.0f} USD (skew {sim_stats['skew']:.2f}).")
    _tbl = md_table(pd.DataFrame({"statistic (USD per straddle unless stated)": list(sim_stats),
                                  "value": [f"{v:,.2f}" if k == "skew" else f"{v:,.0f}"
                                            for k, v in sim_stats.items()]}))
    mo.vstack([mo.md(_head), _fig, mo.accordion({
        "All statistics and the hedge-frequency table": mo.vstack([
            mo.md(_tbl),
            mo.md("*Carry* is Σ ½Γ(σ²imp F²Δt − ΔF²) on each path. *Hedge error* is actual "
                  "P&L before costs minus carry. The ½ΓF²(σ²imp − σ²real)Δt line uses each "
                  "path's own realised variance (jumps included) in place of ΔF²."),
            mo.md("**Hedge-frequency sweep** (same paths, same cost per tick, USD per "
                  "straddle)\n\n" + md_table(sweep, {"hedges per day": "{:g}"}))])})])
    return


@app.cell(hide_code=True)
def _(CONTRACT, F0, TAU0, greeks, mo, s_imp, s_real, sim_stats, summary, sweep):
    _sw = sweep.set_index("hedges per day")
    _si = s_imp.value / 100
    _vega = 2 * float(greeks(F0, F0, TAU0, _si, 1)["vega"]) / 100 * CONTRACT
    _static = summary.loc["static_all_roots_all_tenors", "mean"]
    _daily_cost = float(sweep.loc[sweep["hedges per day"] == 1.0, "mean cost"].iloc[0])
    mo.md(f"""
    ### Reading the simulation

    * With IV {s_imp.value}% sold and paths realising {s_real.value}%, the mean gross P&L is
      {sim_stats['mean net P&L (USD)'] + sim_stats['mean cost']:,.0f} USD and the mean
      gamma-theta carry is {sim_stats['mean carry']:,.0f} USD. On paths without a jump the two
      agree up to hedging noise (hedging error std {sim_stats['hedge error std, no-jump paths']:,.0f}
      USD, mean close to 0). On jump paths the second-order carry overstates the loss, because
      gamma falls as F moves away from the strike: the mean gap there is
      {sim_stats['mean hedge error, jump paths']:,.0f} USD.
    * The straddle's vega is about {_vega:,.0f} USD per vol point per contract. A rough
      translation of the empirical static mean of {_static:.2f} vol points is
      {_static:.2f} × {_vega:,.0f} ≈ {_static * _vega:,.0f} USD per 30-day straddle, before costs.
      Daily futures hedging at the current cost setting costs about {_daily_cost:,.0f} USD per
      straddle in this simulation ({100 * _daily_cost / (_static * _vega):.0f}% of that rough
      premium). Futures hedging is cheap next to the premium; the cost that decides the trade
      is the option bid-ask spread, which is not in this repository. If crossing it costs
      0.1 vol point per straddle, it removes {0.1 * _vega:,.0f} USD. This is an
      order-of-magnitude comparison, not an estimate: the proxy is in vol, not variance, its
      windows overlap and it is not hedged.
    * Jumps add a left tail: the hedge cannot trade inside a jump, so the seller takes the
      full convexity loss on it, and no hedge frequency removes that. Set the jump
      probability to 0 to see the skew shrink.
    * Hedging more often shrinks the hedging error on jump-free paths (std
      {_sw.loc[1.0, 'hedge error std, no-jump paths']:,.0f} USD daily, {_sw.loc[24.0, 'hedge error std, no-jump paths']:,.0f}
      USD at 24 times a day), but costs rise ({_sw.loc[1.0, 'mean cost']:,.0f} to
      {_sw.loc[24.0, 'mean cost']:,.0f} USD) because the delta is traded more often. The spread
      of P&L across all paths does not fall to zero: what remains is path risk (how much the
      futures actually moved, and jumps), which hedging cannot remove.
    """)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## The eight questions

    **1. Mechanism.** Option sellers are paid for bearing variance risk. If IV exceeds the
    volatility that follows, a hedged seller earns ½ΓF²(σ²imp − σ²real) per unit time; the
    unhedged proxy in this repository measures IV − RV directly.

    **2. Prior belief.** From the README: IV above RV in 6 of 7 roots; the static proxy mean is
    0.28 vol points with NW63 t = 1.79 (marginal); the top-1 cross-sectional rule 0.51 with
    t = 2.41; skew negative everywhere; 2022 negative for all seven roots.

    **3. Change the assumptions.** Part A: change the period and series. Part B: move realised
    vol above implied (the mean flips sign), add jumps (left tail grows), raise costs or hedge
    more often (mean net P&L falls).

    **4. Why.** The hedged P&L is a gamma-weighted sum of the variance spread; gamma is largest
    near the strike and near expiry, so the path matters, not only the average realised vol.
    Costs scale with the total change in delta, which grows with hedge frequency.

    **5. Historical evidence (repo files only).** The full-sample numbers above reproduce exactly
    from `results/strategy_daily_payoff.csv`. The static premium is concentrated in 2010 to
    2012; after 2012 the static proxy is close to zero while the top-1 rule stays positive.
    There is no executable, hedged or cost-adjusted P&L in this repository.

    **6. Limitations.** Part A: settlement prices, ATM only, payoff proxy not P&L, overlapping
    windows, the top-1 rule is the best of twelve variants, the 6N cut-off and the sub-period
    split were chosen with hindsight. Part B: GBM with a single optional jump, constant IV,
    r = 0, no option bid-ask, no margin, costs only on futures.

    **7. Belief update.** Implied vol has exceeded realised on average in this sample, but the
    edge is small (a fraction of a vol point) and unevenly spread through time. The evidence for a large, easily harvested premium is
    weak; the evidence for a modest premium with insurance-like losses is better. Whether it
    survives option bid-ask spreads is untested here.

    **8. Next.** Build a hedged, cost-adjusted P&L from settlement data (daily delta hedge in
    futures, CME fees, a bid-ask estimate) and test it out of sample from 2013. Use the
    all-strike data to price 25-delta strangles and add the wing premium.

    /// admonition | Interview defence
    **Q: Is 0.28 vol points worth trading?** On a 30-day 6E ATM straddle it is roughly
    0.28 × vega ≈ 85 USD per contract before costs. In the simulation daily futures hedging
    at half a tick costs much less than that; the option bid-ask spread, which this repository
    does not measure, decides whether anything is left. Unknown, not proven.

    **Q: Why Newey-West at 63 lags?** Each day's payoff uses a forward window of up to 90
    calendar days (about 63 trading days), so consecutive observations share most of their
    realised-vol window; the naive t of 10.4 for the static proxy overstates significance.

    **Q: Why is the payoff left-skewed?** The seller collects a small premium most days and
    loses a lot when realised vol spikes (2020, 2022). Mean below median in all twelve variants.

    **Q: Why does realised vol above implied lose money even if F ends where it started?** The
    hedged seller pays ½Γ(ΔF)² on every move along the path; the terminal price alone does not
    determine P&L.

    **Q: What would make you believe the top-1 rule?** Out-of-sample performance after costs
    from a pre-registered start date, and a reason why the most IV-elevated currency is
    systematically overpriced rather than facing real event risk.
    ///
    """)
    return


if __name__ == "__main__":
    app.run()
