# /// script
# requires-python = ">=3.10"
# dependencies = ["marimo>=0.26", "numpy", "pandas", "pyarrow", "scipy", "statsmodels", "matplotlib"]
# ///
import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium")


@app.cell
def _():
    import os
    import sys
    from pathlib import Path

    import marimo as mo
    import matplotlib.pyplot as plt
    import numpy as np
    import pandas as pd

    ROOT = mo.notebook_dir().parents[1]
    sys.path.insert(0, str(ROOT))
    from fxvrp.black76 import greeks
    from fxvrp.hedged import CONTRACT_SIZE

    RES = ROOT / "results" / "hedged"
    _work = os.environ.get("FX_VRP_WORK")
    LOCAL = Path(_work) / "clean_v3" / "vrp_v3" / "hedged_step19" if _work else None
    HAVE_LOCAL = bool(LOCAL and (LOCAL / "trades.parquet").exists())

    SURFACE, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
    BLUE, ORANGE, AQUA, GREY = "#2a78d6", "#eb6834", "#1baf7a", "#a3a29d"
    plt.rcParams.update({
        "font.size": 10, "axes.titlesize": 11, "axes.titlelocation": "left",
        "axes.labelsize": 9.5, "axes.labelcolor": INK2, "axes.edgecolor": INK2,
        "axes.linewidth": 0.6, "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
        "axes.facecolor": SURFACE, "figure.facecolor": SURFACE, "xtick.color": INK2,
        "ytick.color": INK2, "legend.frameon": False})
    ROOTS = ["6A", "6B", "6C", "6E", "6J", "6N", "6S"]
    NAMES = {"6A": "AUD", "6B": "GBP", "6C": "CAD", "6E": "EUR", "6J": "JPY", "6N": "NZD",
             "6S": "CHF"}

    def md_table(df, fmt="{:,.2f}"):
        rows = ["| " + " | ".join(map(str, df.columns)) + " |", "|" + "---|" * len(df.columns)]
        rows += ["| " + " | ".join(fmt.format(v) if isinstance(v, (int, float, np.floating))
                                   else str(v) for v in r) + " |" for r in df.itertuples(index=False)]
        return "\n".join(rows)

    return (AQUA, BLUE, CONTRACT_SIZE, GREY, HAVE_LOCAL, INK, INK2, LOCAL, NAMES, ORANGE,
            RES, ROOTS, greeks, md_table, mo, np, pd, plt)


@app.cell
def _(RES, pd):
    summ = pd.read_csv(RES / "summary_by_root_period.csv")
    cost = pd.read_csv(RES / "cost_sensitivity.csv")
    dec = pd.read_csv(RES / "decomposition.csv")
    yearly = pd.read_csv(RES / "yearly_by_root.csv")
    aug = pd.read_csv(RES / "aug2024_trades.csv")
    checks = pd.read_csv(RES / "checks.csv", index_col=0)["value"]

    def S(period, root, measure, col):
        r = summ[(summ.period == period) & (summ.root == root) & (summ.measure == measure)]
        return float(r[col].iloc[0])

    return S, aug, checks, cost, dec, summ, yearly


@app.cell(hide_code=True)
def _(S, mo):
    _p = "pooled_monthly_ew"
    mo.md(rf"""
    # 5. Selling volatility for real: a delta-hedged short straddle on CME settlements

    The repo's headline numbers are a **payoff proxy**: implied vol minus the realised vol that
    followed, in vol points. Nobody can trade that number. This notebook trades the position
    instead. Each month, for each currency, sell one 30-day at-the-money straddle at the
    settlement price, delta-hedge it every day with futures, buy it back five days before
    expiry, and pay assumed costs. Built by `scripts/19_hedged_backtest.py`; plan written first
    in `docs/hedged_backtest.md`.

    **The answer in three lines** (EMPIRICAL, equal-weight across currencies each month, vol
    points of entry vega, `results/hedged/summary_by_root_period.csv`):

    * 2010-06 to 2012-12: hedged **{S("2010-06..2012-12", _p, "pnl_vp", "mean"):.2f}** per
      month (NW t {S("2010-06..2012-12", _p, "pnl_vp", "t_nw"):.2f}), against
      {S("2010-06..2012-12", _p, "proxy_vp", "mean"):.2f} for the proxy.
    * 2013-01 to 2026-06: hedged **{S("2013-01..2026-06", _p, "pnl_vp", "mean"):.2f}**
      (t {S("2013-01..2026-06", _p, "pnl_vp", "t_nw"):.2f}), proxy
      {S("2013-01..2026-06", _p, "proxy_vp", "mean"):.2f}. Before any option spread.
    * In 2010-12 the hedged trade keeps a bit over half of the proxy's premium. After 2012 it is gone.
    """)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 1. The mechanism: why a hedged short straddle earns the VRP and loses on jumps

    <div style="border-left:4px solid #eb6834;padding:4px 10px;background:#fff4ee">
    <b>HYPOTHETICAL.</b> A 6E-like straddle: F = K = 1.10 USD per EUR, 30 days, EUR 125,000
    per contract. Not market data.</div>

    Once the delta is hedged, one day's P&L of the short straddle is, to second order,

    $$\text{P\&L}_{day} \approx \tfrac12\,\Gamma F^2\Big(\sigma_{imp}^2\,\Delta t - r^2\Big)
      \;-\; \text{Vega}\cdot\Delta\sigma_{imp}$$

    The first term is the gamma-theta carry. You collect $\tfrac12\Gamma F^2\sigma^2\Delta t$
    (theta) every day and pay $\tfrac12\Gamma F^2 r^2$ when the futures return is $r$. The
    break-even move is one implied daily standard deviation, $\sigma\sqrt{\Delta t}$. A move of
    $m$ standard deviations costs $m^2 - 1$ days of carry. That is the whole story of short
    vol: many small wins, rare quadratic losses. The second term is the mark-to-market of
    implied vol.
    """)
    return


@app.cell
def _(mo):
    iv_sl = mo.ui.slider(4, 16, step=0.5, value=8, label="implied vol (%)", show_value=True)
    m_sl = mo.ui.slider(0, 8, step=0.25, value=3, label="today's move (implied daily SDs)",
                        show_value=True)
    mo.hstack([iv_sl, m_sl], justify="start", gap=2)
    return iv_sl, m_sl


@app.cell
def _(BLUE, INK2, ORANGE, greeks, iv_sl, m_sl, mo, np, plt):
    _F, _tau, _s, _size = 1.10, 30 / 365.25, iv_sl.value / 100, 125_000
    _g = 2 * greeks(_F, _F, _tau, _s, 1)["gamma"]
    _carry = 0.5 * _g * _F**2 * _s**2 / 365.25 * _size          # USD per day if F does not move
    _m = np.linspace(0, 8, 200)
    _pnl = _carry * (1 - _m**2)
    _fig, _ax = plt.subplots(figsize=(7.2, 3.6))
    _ax.plot(_m, _pnl, color=BLUE)
    _ax.axhline(0, color=INK2, lw=0.7)
    _ax.axvline(1, color=INK2, lw=0.7, ls=":")
    _y = _carry * (1 - m_sl.value**2)
    _ax.plot([m_sl.value], [_y], "o", color=ORANGE, ms=8)
    _ax.annotate(f"{m_sl.value:.2f} SD day: {_y:,.0f} USD\n= {m_sl.value**2 - 1:.1f} days of carry",
                 (m_sl.value, _y), xytext=(-12, -14), textcoords="offset points", fontsize=9,
                 va="top", ha="right")
    _ax.text(1.05, _carry * 0.3, "break-even: 1 SD", fontsize=8.5, color=INK2)
    _ax.set_xlabel("absolute futures move today, in implied daily standard deviations")
    _ax.set_ylabel("hedged P&L today, USD per straddle")
    _ax.set_ylim(min(_pnl.min(), -_carry) * 1.05, _carry * 4)
    _ax.set_title(f"Carry {_carry:,.0f} USD a day; losses grow with the square of the move",
                  pad=8)
    _fig.tight_layout()
    mo.vstack([_fig, mo.md(
        f"At {iv_sl.value:.1f}% IV the implied daily SD is "
        f"{100 * _s / np.sqrt(365.25):.2f}% of F, about {_F * _s / np.sqrt(365.25) * 1e4:.0f} "
        f"pips. Raising IV raises theta but lowers ATM gamma: carry per day scales with "
        f"sigma, not sigma squared (gamma ~ 1/sigma).")])
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Summed over the life of the trade with a constant dollar gamma, the carry is
    $\tfrac12\Gamma F^2(\sigma_{imp}^2 - \sigma_{real}^2)T$, which in vega units is
    $(\sigma_{imp}^2-\sigma_{real}^2)/(2\sigma_{imp})$: a **variance** spread, not the vol
    spread $\sigma_{imp}-\sigma_{real}$ that the proxy measures. The two agree for small
    differences. They split when realised vol spikes: if IV is 8% and RV turns out 16%, the
    vol spread is $-8$ points but the variance spread is $(64-256)/16 = -12$ points. Because
    RV is sometimes far above IV and rarely far below, the average variance spread is lower
    than the average vol spread. Section 3 shows how much lower in this sample.

    ## 2. The empirical result: hedged P&L next to the proxy

    <div style="border-left:4px solid #2a78d6;padding:4px 10px;background:#eef5fd">
    <b>EMPIRICAL.</b> 1,256 trades: 7 roots, one per month from 2010-06 to 2026-06 (6N from
    2014-01, the repo's rule), 31 root-months skipped because no 20-45 day expiry was listed.
    Values are means per trade in vol points of entry vega, before option spreads and after no
    futures cost. Files: <code>results/hedged/*.csv</code>.</div>
    """)
    return


@app.cell
def _(mo):
    period = mo.ui.dropdown(["all", "2010-06..2012-12", "2013-01..2026-06", "2022",
                             "all_ex_6S_2015-01"], value="all", label="period of entry")
    period
    return (period,)


@app.cell
def _(BLUE, GREY, INK2, NAMES, ORANGE, ROOTS, md_table, mo, np, period, plt, summ):
    _p = period.value
    _d = summ[summ.period == _p]
    _roots = [r for r in ROOTS if r in set(_d.root)] + ["pooled"]
    _get = lambda r, m: _d[(_d.root == r) & (_d.measure == m)]["mean"].iloc[0]
    _fig, _ax = plt.subplots(figsize=(7.2, 3.9))
    _y = np.arange(len(_roots))[::-1]
    for _m, _c, _lab, _o in [("proxy_vp", GREY, "proxy: IV - RV (repo, 30d cell)", 0.22),
                             ("var_spread_hold_vp", ORANGE, "variance spread over the holding window", 0),
                             ("pnl_vp", BLUE, "delta-hedged P&L (gross)", -0.22)]:
        _v = [_get(r, _m) for r in _roots]
        _ax.barh(_y + _o, _v, height=0.2, color=_c, label=_lab)
    _ax.axvline(0, color=INK2, lw=0.7)
    _ax.set_yticks(_y, [f"{r} {NAMES.get(r, '')}" if r != "pooled" else "all trades" for r in _roots])
    _ax.grid(axis="y", visible=False)
    _ax.set_xlabel("mean per trade, vol points of entry vega")
    _below = sum(_get(r, "pnl_vp") < _get(r, "proxy_vp") for r in _roots if r != "pooled")
    _ax.set_title(f"Hedged P&L is below the proxy in {_below} of {len(_roots) - 1} currencies ({_p})",
                  pad=8)
    _ax.legend(loc="lower left", fontsize=8.5, bbox_to_anchor=(0, -0.42), ncol=2)
    _fig.tight_layout()
    _t = _d[_d.measure == "pnl_vp"][["root", "n", "mean", "median", "pos_pct", "skew", "worst",
                                     "t", "t_nw"]]
    _t = _t.rename(columns={"pos_pct": "% positive", "t_nw": "NW t", "worst": "worst trade"})
    _t = _t.assign(n=_t.n.astype(int).astype(str))
    mo.vstack([_fig, mo.accordion({"Table: hedged P&L per trade, vol points (pooled_monthly_ew "
                                   "= equal-weight average of the roots each month; its NW t "
                                   "uses 3 lags, per-root NW t 1 lag)":
                                   mo.md(md_table(_t))})])
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 3. Where the proxy's premium goes

    Read the bars top to bottom. The first four are levels; carry plus the next three steps
    gives the hedged P&L (hatched). Everything is a mean per trade in vol points of entry vega, pooled over roots,
    for the period chosen above.

    * **IV - RV, holding window**: the same spread as the proxy, but over the days the trade is
      actually held (entry to dte 5) on the exact futures contract.
    * **Variance spread**: $(\sigma^2 - RV^2)/(2\sigma)$, what constant-gamma hedging earns.
    * **Gamma-theta carry**: the summed daily carry term, with the actual gamma each day.
    * **Vega, ATM level**: the straddle's vega times the change in this expiry's ATM IV.
    * **Vega, smile**: the rest of the strike's IV change. The strike is fixed, the futures
      move away from it, and the strike's IV climbs the smile.
    * **Residual**: higher-order terms (mostly vanna: a delta that changes with IV), discrete
      hedging, carried marks.
    """)
    return


@app.cell
def _(AQUA, BLUE, GREY, INK, INK2, ORANGE, dec, mo, period, plt):
    _r = dec[(dec.period == period.value) & (dec.root == "pooled")].iloc[0]
    _levels = [("proxy (repo, 30d cell)", _r.proxy_vp_mean, GREY),
               ("IV - RV, holding window", _r.iv_minus_rv_holding_vp_mean, GREY),
               ("variance spread, holding window", _r.var_spread_holding_vp_mean, ORANGE),
               ("gamma-theta carry", _r.carry_vp_mean, BLUE)]
    _steps = [("+ vega, ATM level", _r.vega_atm_vp_mean), ("+ vega, smile", _r.vega_smile_vp_mean),
              ("+ residual", _r.resid_vp_mean)]
    _fig, _ax = plt.subplots(figsize=(7.2, 4.0))
    _labels, _y = [], 0
    for _lab, _v, _c in _levels:
        _ax.barh(_y, _v, color=_c, height=0.6)
        _ax.text(_v + (0.02 if _v >= 0 else -0.02), _y, f"{_v:+.2f}", va="center",
                 ha="left" if _v >= 0 else "right", fontsize=9, color=INK)
        _labels.append(_lab)
        _y -= 1
    _run = _r.carry_vp_mean
    for _lab, _v in _steps:
        _ax.barh(_y, _v, left=_run, color=AQUA if _v >= 0 else "#c94b4b", height=0.6)
        _ax.text(max(_run, _run + _v) + 0.02, _y, f"{_v:+.2f}", va="center", fontsize=9)
        _run += _v
        _labels.append(_lab)
        _y -= 1
    _ax.barh(_y, _r.pnl_vp_mean, color=BLUE, height=0.6, hatch="//", edgecolor="white")
    _ax.text(max(_r.pnl_vp_mean, 0) + 0.02, _y, f"{_r.pnl_vp_mean:+.2f}", va="center", fontsize=9)
    _labels.append("= delta-hedged P&L")
    _ax.set_yticks(range(0, _y - 1, -1), _labels)
    _ax.axvline(0, color=INK2, lw=0.7)
    _ax.grid(axis="y", visible=False)
    _ax.set_xlabel("mean per trade, vol points of entry vega")
    _ax.set_title(f"Proxy {_r.proxy_vp_mean:+.2f} -> hedged {_r.pnl_vp_mean:+.2f} vol points "
                  f"({period.value}, n = {int(_r.n)})", pad=8)
    _fig.tight_layout()
    mo.vstack([_fig, mo.md(
        f"Most of the gap is the step from vol to variance "
        f"({_r.iv_minus_rv_holding_vp_mean:+.2f} to {_r.var_spread_holding_vp_mean:+.2f}): "
        f"months where RV overshoots IV cost more than calm months pay. The smile term "
        f"({_r.vega_smile_vp_mean:+.2f}) and the residual ({_r.resid_vp_mean:+.2f}) "
        f"roughly cancel. The average strike IV rose {_r.iv_change_mean_vp:.2f} vol points "
        f"from entry to exit, mostly because the strike drifted into the smile, not because "
        f"ATM vol rose. Source: `results/hedged/decomposition.csv`.")])
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 4. Costs: how wide can the option spread be before the premium is gone?

    <div style="border-left:4px solid #eb6834;padding:4px 10px;background:#fff4ee">
    <b>ASSUMED COSTS on EMPIRICAL P&L.</b> Settlements carry no bid-ask, so every cost here is
    an assumption. Futures: a cost per contract traded, in ticks (tick = settlement price grid
    of that root-year). Options: a half-spread per option per side, in vol points of vega,
    paid on the call and the put at entry and at exit.</div>
    """)
    return


@app.cell
def _(mo):
    hs = mo.ui.slider(0, 1.0, step=0.05, value=0.1, label="option half-spread (vol points)",
                      show_value=True)
    ft = mo.ui.slider(0, 2, step=0.25, value=0.5, label="futures cost (ticks per contract)",
                      show_value=True)
    cper = mo.ui.dropdown(["all", "2010-06..2012-12", "2013-01..2026-06", "all_ex_6S_2015-01"],
                          value="all", label="period of entry")
    mo.hstack([hs, ft, cper], justify="start", gap=2)
    return cper, ft, hs


@app.cell
def _(BLUE, GREY, INK, INK2, NAMES, ROOTS, cost, cper, ft, hs, mo, np, plt):
    _c = cost[(cost.period == cper.value) & (cost.fut_cost_ticks == 0.5)].set_index("root")
    _roots = [r for r in ROOTS if r in _c.index] + ["pooled"]
    _c = _c.loc[_roots]
    _fut = _c.fut_cost_mean_usd * ft.value / 0.5
    _net = _c.gross_mean_usd - _fut - hs.value * _c.vega_sum_mean_usd
    _be = (_c.gross_mean_usd - _fut) / _c.vega_sum_mean_usd
    _fig, _ax = plt.subplots(figsize=(7.2, 3.8))
    _y = np.arange(len(_roots))[::-1]
    _ax.barh(_y, _net, color=[BLUE if v >= 0 else "#c94b4b" for v in _net], height=0.55)
    _ax.plot(_c.gross_mean_usd, _y, "|", color=INK, ms=16, mew=2.5, label="gross, before costs")
    _ax.margins(x=0.08)
    _ax.text(1.02, 1.0, "net USD   break-even\nhalf-spread", transform=_ax.transAxes,
             fontsize=8, color=INK2, va="bottom")
    for _yy, _n, _b in zip(_y, _net, _be):
        _ax.text(1.02, _yy, f"{_n:+5.0f}      {_b:+.2f} vp", va="center", fontsize=8.5,
                 color=INK, transform=_ax.get_yaxis_transform())
    _ax.axvline(0, color=INK2, lw=0.7)
    _ax.set_yticks(_y, [f"{r} {NAMES.get(r, '')}" if r != "pooled" else "all trades" for r in _roots])
    _ax.grid(axis="y", visible=False)
    _ax.set_xlabel("mean net P&L per straddle per trade, USD")
    _ax.set_title(f"Net of {hs.value:.2f} vp option half-spread and {ft.value:.2f}-tick futures cost",
                  pad=8)
    _ax.legend(loc="lower left", fontsize=8.5, bbox_to_anchor=(0, -0.32))
    _fig.tight_layout()
    mo.vstack([_fig, mo.md(
        f"Break-even option half-spread for all trades: **{_be['pooled']:+.2f} vol points** at "
        f"{ft.value:.2f} futures ticks. For scale, one option tick on these contracts is "
        f"about USD {_c.opt_tick_usd_mean['pooled']:.2f}, and a half-spread of 0.1 vol points costs "
        f"about USD {0.1 * _c.vega_sum_mean_usd['pooled']:.0f} per straddle round trip. Delta "
        f"hedging trades about {_c.fut_contracts_traded_mean['pooled']:.1f} futures contracts per "
        f"straddle per month. Source: `results/hedged/cost_sensitivity.csv`.")])
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 5. Through time, and the jumps

    Cumulative gross P&L of one straddle per currency per month, summed over currencies, USD.
    Source: `results/hedged/yearly_by_root.csv`.
    """)
    return


@app.cell
def _(BLUE, GREY, INK2, ORANGE, mo, plt, yearly):
    _y = yearly.groupby("year")[["pnl_usd", "net_usd"]].sum().cumsum()
    _fig, _ax = plt.subplots(figsize=(7.2, 3.4))
    _ax.axvspan(2009.5, 2012.5, color="#eeeeea", lw=0)
    _ax.text(2009.7, _y.pnl_usd.max() * 1.02, "2010-12", color=INK2, fontsize=8.5)
    _ax.plot(_y.index, _y.pnl_usd, color=BLUE, marker="o", ms=4, label="gross")
    _ax.plot(_y.index, _y.net_usd, color=GREY, marker="o", ms=4,
             label="after half-tick futures cost (no option spread)")
    _ax.axhline(0, color=INK2, lw=0.7)
    _ax.annotate("SNB drops the EUR/CHF floor\n(6S, Jan 2015)", (2015, _y.pnl_usd.loc[2015]),
                 xytext=(2016.3, _y.pnl_usd.max() * 0.85), fontsize=8.5,
                 arrowprops=dict(arrowstyle="->", color=INK2))
    _ax.annotate("2022: all 7 roots lose", (2022, _y.pnl_usd.loc[2022]),
                 xytext=(2019.2, _y.pnl_usd.max() * 0.6), fontsize=8.5, color=ORANGE,
                 arrowprops=dict(arrowstyle="->", color=ORANGE))
    _ax.set_ylabel("cumulative P&L, USD")
    _ax.set_xlabel("year of entry")
    _ax.set_xticks(range(2010, 2027, 2))
    _ax.set_title("Gains to 2014, about half given back in 2015, a slow bleed after", pad=8)
    _ax.legend(fontsize=8.5, loc="upper left", bbox_to_anchor=(0, -0.2), ncol=2)
    _fig.tight_layout()
    _fig
    return


@app.cell
def _(HAVE_LOCAL, INK2, LOCAL, mo, np, pd, plt, BLUE, ORANGE, AQUA, CONTRACT_SIZE):
    if not HAVE_LOCAL:
        _out = mo.md("_Per-trade paths need the local step-19 output (`$FX_VRP_WORK/clean_v3/"
                     "vrp_v3/hedged_step19/`, licensed-data-derived, not in git). Skipped._")
    else:
        _t = pd.read_parquet(LOCAL / "trades.parquet")
        _d = pd.read_parquet(LOCAL / "daily.parquet")
        _id = _t[(_t.root == "6S") & (_t.month == "2015-01")].trade_id.iloc[0]
        _x = _d[_d.trade_id == _id].copy()
        _sz = CONTRACT_SIZE["6S"]
        _fig, _ax = plt.subplots(figsize=(7.2, 3.4))
        for _c, _col, _lab in [("pnl", BLUE, "total"), ("carry", ORANGE, "gamma-theta carry"),
                               ("vega_pnl", AQUA, "vega"), ("resid", "#888", "residual")]:
            _ax.plot(_x.date, (_x[_c] * _sz).cumsum().shift(1, fill_value=0), color=_col,
                     label=_lab, lw=2 if _c == "pnl" else 1.3)
        _r = np.log(_x.F.values[1:] / _x.F.values[:-1])
        _sd = _x.iv.values[:-1] / np.sqrt(365.25)
        _k = int(np.argmax(np.abs(_r)))
        _ax.axhline(0, color=INK2, lw=0.7)
        _ax.set_ylabel("cumulative P&L, USD per straddle")
        _ax.set_title(f"6S Jan 2015: one day's move was {abs(_r[_k]) / _sd[_k]:.0f} implied daily SDs",
                      pad=8)
        _ax.legend(fontsize=8.5, loc="lower left")
        _fig.autofmt_xdate()
        _fig.tight_layout()
        _out = mo.vstack([_fig, mo.md(
            f"Total on this trade: USD {_x.pnl.sum() * _sz:,.0f} per straddle, "
            f"{_t.loc[_t.trade_id == _id, 'pnl_vp'].iloc[0]:.0f} vol points of entry vega. "
            f"A {abs(_r[_k]) / _sd[_k]:.0f}-SD day erases about {(_r[_k] / _sd[_k])**2 - 1:,.0f} "
            f"days of carry. The second-order formula breaks down here (the residual is large); "
            f"the total is exact, the split is not. Settlements after the jump are partly "
            f"carried marks (the strike's OTM leg fell below two ticks).")])
    _out
    return


@app.cell
def _(aug, md_table, mo):
    _a = aug[["root", "pnl_usd", "unhedged_usd", "carry_usd", "vega_pnl_usd", "resid_usd",
              "pnl_vp", "proxy_vp"]]
    mo.md("**The yen carry unwind, 5 August 2024.** The trades open that day (entered "
          "1 August 2024, one per root), USD per straddle and vol points. "
          "Source: `results/hedged/aug2024_trades.csv` (one trade per root, so these rows are "
          "per-trade P&L, no prices).\n\n" + md_table(_a, "{:,.1f}") +
          f"\n\nSix of seven hedged trades lost; the yen straddle lost "
          f"USD {-_a.set_index('root').pnl_usd['6J']:,.0f} hedged, while the unhedged short yen "
          f"straddle made money because the futures ended the trade not far from the strike. "
          f"The hedged position paid for the large daily moves along the way (the carry "
          f"column).")
    return


@app.cell
def _(checks, md_table, mo, pd):
    _rows = [
        ("Trades run / attempted", f"{checks['trades_run']:.0f} / {checks['trades_attempted']:.0f}"),
        ("Days with a carried mark (strike missing that day)",
         f"{checks['carried_mark_days']:.0f} of {checks['trade_days']:.0f}; exit carried in "
         f"{checks['exit_carried_trades']:.0f} trades"),
        ("Model value of the missing OTM leg on carried days, option ticks (median, p90)",
         f"{checks['carried_leg_model_value_ticks_median']:.2f}, "
         f"{checks['carried_leg_model_value_ticks_p90']:.2f}"),
        ("Put-call parity at the entry strike, |(C-P)-(F-K)|/F (median, p95, max)",
         f"{checks['parity_abs_resid_rel_median']:.0e}, {checks['parity_abs_resid_rel_p95']:.1e}, "
         f"{checks['parity_abs_resid_rel_max']:.1e} ({checks['parity_pairs_at_trade_strikes']:.0f} pairs)"),
        ("Entry IV minus smile-panel ATM IV, vol points (median, abs p95)",
         f"{checks['entry_iv_minus_panel_atm_median_vp']:.3f}, "
         f"{checks['entry_iv_minus_panel_atm_abs_p95_vp']:.3f}"),
        ("Entry IV minus step-07 IV for the same contract, max abs, vol points",
         f"{checks['entry_iv_minus_step07_iv_abs_max_vp']:.3f}"),
        ("Quiet-IV days (|dIV| < 0.05 vp): corr and slope of daily P&L on carry",
         f"{checks['quiet_days_corr_pnl_carry']:.3f}, {checks['quiet_days_slope_pnl_on_carry']:.3f} "
         f"({checks['quiet_days']:.0f} days)"),
        ("Correlation, hedged P&L vs proxy, same root and month (vol points)",
         f"{checks['corr_hedged_vp_proxy_vp']:.2f} (unhedged: {checks['corr_unhedged_vp_proxy_vp']:.2f})"),
        ("Overlap between consecutive trades of a root, calendar days (median, max)",
         f"{checks['overlap_calendar_days_median']:.0f}, {checks['overlap_calendar_days_max']:.0f}"),
    ]
    mo.accordion({"Sanity checks (results/hedged/checks.csv)":
                  mo.md(md_table(pd.DataFrame(_rows, columns=["check", "value"])))})
    return


@app.cell(hide_code=True)
def _(S, checks, mo):
    _p = "pooled_monthly_ew"
    mo.md(rf"""
    ## Limitations

    * **Settlement marks are not trade prices.** Entry and exit at the settlement assume you can
      trade there. The cost sliders are the only spread model.
    * **American-style legacy options before mid-2017.** Black-76 treats them as European. The
      early-exercise premium is small at near-zero rates, larger in 2018-19 and 2022-26.
    * **Parity is checked where it is weakest.** At the ATM strike F - K is tiny, so parity
      holds to rounding whatever the rate is. It confirms the settlement legs are consistent;
      it does not test r = 0.
    * **Carried marks.** {checks['carried_mark_days']:.0f} days in {checks['trades_with_carried_mark']:.0f}
      trades use a carried IV, mostly when the strike's OTM leg fell below two ticks after a big
      move. The missing leg is then worth well under a few ticks, so the error per straddle is
      a few dollars, but the IV used for those days' delta is stale.
    * **No margin, no financing, fractional hedges, one contract per leg.**
    * **One design among many.** 30-day ATM, daily hedging at settlement, exit at dte 5, fixed
      strike. Other choices (delta-neutral strangles, hedge bands, hold to expiry) give other
      numbers. Treat this as evidence on the premium, not as a strategy.
    * **The 2010-12 / 2013-26 split was chosen after looking at the proxy.** The hedged P&L
      follows the same split, which is consistency, not a test. 31 root-months in 2016-12 to
      2017-06 (and 6N 2018-10) had no 20-45 day expiry in the data and are skipped.

    ## The eight questions

    1. **Mechanism.** A delta-hedged short straddle earns gamma-theta carry when realised
       variance is below implied variance, and loses quadratically on large moves.
    2. **Prior.** The README's proxy: 30-day static mean positive (NW63 t = 2.40), concentrated
       in 2010-12. Prior for the hedged version: positive but smaller, and smaller again after
       costs.
    3. **Change the assumptions.** Option half-spread and futures cost (section 4); IV and the
       size of today's move (section 1).
    4. **Why it changes.** Costs are linear in vega and in futures traded; carry is linear in
       $\sigma^2 - r^2$, so a few large days dominate. Vol vs variance: averaging
       $(\sigma^2-RV^2)/2\sigma$ penalises high-RV months more than $\sigma - RV$ does.
    5. **Evidence.** Hedged, equal-weight monthly: {S("2010-06..2012-12", _p, "pnl_vp", "mean"):.2f}
       vol points in 2010-12 (NW t {S("2010-06..2012-12", _p, "pnl_vp", "t_nw"):.2f}),
       {S("2013-01..2026-06", _p, "pnl_vp", "mean"):.2f} in 2013-26
       (t {S("2013-01..2026-06", _p, "pnl_vp", "t_nw"):.2f}), {S("all", _p, "pnl_vp", "mean"):.2f}
       overall. Per-trade correlation with the proxy {checks['corr_hedged_vp_proxy_vp']:.2f}: the
       proxy ranks months correctly but overstates the level.
    6. **Limitations.** Above.
    7. **Update.** The proxy's ~0.4 vol point premium is mostly a vol-versus-variance artefact
       plus 2010-12. A settlement-based seller with even 0.1 vol point half-spreads loses money
       over 2010-26. The premium that survives is the 2010-12 one.
    8. **Next.** Use the bid/ask statistics in the Databento pull (stat types 7/8, unused so
       far) for real spreads; delta-hedged 25-delta strangles (the wings carry most of the
       smile premium, notebook 4); a hedge band to cut futures costs; IV-conditioned entry
       tested out of sample from 2013.

    ## Interview defence

    * **"Your proxy said 0.44 vol points. Why is the tradeable number zero?"** Three things.
      Hedged P&L earns a variance spread, and $(\sigma^2-RV^2)/2\sigma$ averages 0.34 vol
      points below $\sigma-RV$ here (0.44 with the SNB trade) because RV overshoots are large. The strike drifts into the
      smile and its IV rises, roughly offset by vanna in the residual. And one day, the SNB
      on 15 January 2015, costs about USD 25,000 on one straddle.
    * **"Isn't excluding the SNB day cheating?"** I don't exclude it from the headline; the
      "all_ex_6S_2015-01" rows are a labelled sensitivity. Short vol sells exactly that risk.
    * **"How do you know the backtest has no look-ahead?"** The day-t hedge uses day-t futures
      settle and day-t IV of the strike only; a unit test changes all data after day t and
      checks the day-t delta is unchanged. Entry strike and expiry use entry-day data only.
    * **"Settlements aren't tradeable."** Correct; the cost grid and break-even half-spread
      make that explicit. With 0.1 vol point half-spreads the 2013-26 mean is negative.
    * **"Why does the unhedged straddle look different?"** It is a directional bet on |move|
      versus the premium; its correlation with the proxy is only
      {checks['corr_unhedged_vp_proxy_vp']:.2f}, against {checks['corr_hedged_vp_proxy_vp']:.2f}
      for the hedged one. Hedging is what turns the option into a volatility trade.
    """)
    return


if __name__ == "__main__":
    app.run()
