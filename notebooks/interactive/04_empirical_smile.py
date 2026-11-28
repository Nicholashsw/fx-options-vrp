# /// script
# requires-python = ">=3.10"
# dependencies = ["marimo>=0.26", "numpy", "pandas", "pyarrow", "scipy", "matplotlib"]
# ///
import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium")


@app.cell
def _():
    import os
    from pathlib import Path

    import marimo as mo
    import matplotlib.pyplot as plt
    import numpy as np
    import pandas as pd
    from scipy.stats import norm

    ROOT = mo.notebook_dir().parents[1]
    AGG = ROOT / "results" / "smile"
    SMILE_DIR = Path(os.environ.get("FX_SMILE_DIR",
                                    Path.home() / "datasets" / "derived" / "fx_options_smile"))
    PANEL = SMILE_DIR / "smile_panel_v3.parquet"
    STRIKES = SMILE_DIR / "strikes" / "2024-08.parquet"

    def runs(months):
        """'2010-06 to 2019-05, 2024-08' from a list of YYYY-MM strings."""
        p = sorted(pd.PeriodIndex(sorted(set(months)), freq="M"))
        out, start = [], p[0]
        for a, b in zip(p, p[1:] + [None]):
            if b is None or (b - a).n != 1:
                out.append(str(start) if start == a else f"{start} to {a}")
                start = b
        return ", ".join(out)

    # Coverage is read from the committed aggregate, so it stays right as months are added.
    AGG_MONTHS = sorted(pd.read_csv(AGG / "smile_monthly_medians.csv").month.unique())
    COVERAGE = f"coverage: {runs(AGG_MONTHS)}"
    return AGG, AGG_MONTHS, COVERAGE, PANEL, ROOT, STRIKES, mo, norm, np, pd, plt


@app.cell(hide_code=True)
def _(COVERAGE, PANEL, STRIKES, mo):
    _have = PANEL.exists()
    mo.md(f"""
    # 4. The empirical FX option smile on CME currency futures

    /// admonition | EMPIRICAL
    Implied volatilities backed out of CME settlement prices for every listed strike (step 18,
    `scripts/18_smile_panel.py`, Black-76, r = 0). **{COVERAGE}** (months in the committed
    aggregate `results/smile/`); every other month is missing, not zero. Every chart states
    this. 6N before 2014 is excluded, as in the main study.
    ///

    Data mode: **{'derived panel found (daily and strike-level charts on)' if _have else 'derived panel not found: committed monthly aggregates only'}**.
    The panel is located through `FX_SMILE_DIR` (default `~/datasets/derived/fx_options_smile`);
    it is licensed-data-derived and not in the repository. The committed files are
    `results/smile/smile_monthly_medians.csv` (monthly medians per root and tenor bucket) and
    `results/smile/smile_checks_summary.csv` (per-month cleaning and put-call parity checks).
    Strike-level file for 2024-08: {'found' if STRIKES.exists() else 'not found'}.

    **Sign convention.** Every CME FX future is quoted in **USD per unit of foreign currency**
    (6J: USD per JPY). A call on 6J pays when the yen strengthens. The 25-delta risk reversal
    here is RR25 = σ(25Δ call) − σ(25Δ put) on the future, so **RR25 > 0 means calls on the
    foreign currency are priced above puts**. For the yen, that is the market paying more for
    protection against a yen rally (a USD/JPY fall). In OTC USD/JPY terms the same smile is a
    negative USD/JPY risk reversal. BF25 = ½[σ(25Δ call) + σ(25Δ put)] − σ(ATM) measures how much
    both wings are priced above the money. All values below are in vol points.
    """)
    return


@app.cell
def _(AGG, PANEL, pd):
    agg = pd.read_csv(AGG / "smile_monthly_medians.csv")
    agg = agg[~((agg.root == "6N") & (agg.month < "2014-01"))]
    checks = pd.read_csv(AGG / "smile_checks_summary.csv")
    panel = None
    if PANEL.exists():
        panel = pd.read_parquet(PANEL)
        panel = panel[~((panel.root == "6N") & (panel.date < "2014-01-01"))]
    return agg, checks, panel


@app.cell
def _(AGG_MONTHS, COVERAGE, agg, checks, mo, np, pd, plt):
    _months = pd.period_range(AGG_MONTHS[0], AGG_MONTHS[-1], freq="M").astype(str)
    _cov = (agg[agg.tenor_bucket == "20-45d"].pivot(index="root", columns="month",
                                                     values="n_days").reindex(columns=_months))
    _fig, _ax = plt.subplots(figsize=(12, 2.6))
    _ax.imshow(_cov.notna().values, aspect="auto", cmap="Greens", vmin=0, vmax=1.4,
               interpolation="nearest")
    _ax.set_yticks(range(len(_cov.index)), _cov.index)
    _ticks = [i for i, m in enumerate(_months) if m.endswith("-01")]
    _ax.set_xticks(_ticks, [_months[i][:4] for i in _ticks])
    _ax.set_title(f"Months with 20-45 day smiles, by root (green = data; {COVERAGE})",
                  fontsize=10)
    _fig.tight_layout()
    _par = checks.parity_nearatm_abs_rel_median
    _exact = int((_par < 1e-12).sum())
    mo.vstack([_fig, mo.md(f"""
    **Quality check** (`smile_checks_summary.csv`). Near-ATM put-call parity on settlements holds
    to machine precision (monthly median residual below 1e-12 of F) in {_exact} of the
    {len(checks)} built months; the largest monthly median is {1e4 * _par.max():.2f} bp of F,
    in {checks.loc[_par.idxmax(), 'month']}. Exact parity is not evidence of liquid trading: it
    says CME sets call and put settlements from one consistent volatility curve. The smile is
    therefore the exchange's end-of-day curve, which is what the study can observe.
    Rows dropped as unsolvable for IV (mostly deep in-the-money, at or below intrinsic):
    {checks.drop_iv_unsolvable.sum():,} of {checks.rows_in.sum():,}.
    """)])
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 1. Smile snapshots: the 2024-08-05 yen carry unwind

    On Monday 5 August 2024 the yen carry trade unwound after the Bank of Japan hike of 31 July.
    The chart shows the strike-level smile of the expiry closest to 30 days for two roots on
    three days. x is log-moneyness ln(K/F) in percent (left = puts on the foreign currency,
    right = calls); the markers are the interpolated 25-delta points.
    """)
    return


@app.cell
def _(mo):
    snap_roots = mo.ui.multiselect(["6A", "6B", "6C", "6E", "6J", "6N", "6S"],
                                   value=["6J", "6E"], label="Roots (two or more)", max_selections=3)
    snap_dates = mo.ui.multiselect(["2024-08-01", "2024-08-02", "2024-08-05", "2024-08-06",
                                    "2024-08-15", "2024-08-30"],
                                   value=["2024-08-01", "2024-08-05", "2024-08-30"],
                                   label="Days")
    mo.hstack([snap_roots, snap_dates], justify="start", gap=3)
    return snap_dates, snap_roots


@app.cell
def _(STRIKES, mo, np, panel, pd, plt, snap_dates, snap_roots):
    snap_out = mo.md("Strike-level file not found: snapshot unavailable in aggregate mode.")
    if STRIKES.exists() and panel is not None and snap_roots.value and snap_dates.value:
        _s = pd.read_parquet(STRIKES)
        _cols = ["#a8dadc", "#e63946", "#1d3557", "#457b9d", "#2a9d8f", "#f4a261"]
        _fig, _axs = plt.subplots(1, len(snap_roots.value), figsize=(6 * len(snap_roots.value), 4),
                                  squeeze=False)
        _rows = []
        for _ax, _r in zip(_axs[0], snap_roots.value):
            for _c, _d in zip(_cols, sorted(snap_dates.value)):
                _p = panel[(panel.root == _r) & (panel.date == _d)]
                if _p.empty:
                    continue
                _e = _p.loc[(_p.dte - 30).abs().idxmin()]
                _g = _s[(_s.economic_root == _r) & (_s.date == _d)
                        & (_s.expiry == _e.expiry)].sort_values("k")
                _ax.plot(100 * _g.k, 100 * _g.iv, "-", color=_c, lw=1.8,
                         label=f"{_d} ({int(_e.dte)}d)")
                for _iv, _cd in ((_e.iv25p, 0.75), (_e.iv25c, 0.25)):
                    if np.isfinite(_iv):
                        _k = 100 * np.interp(_cd, _g.cdelta.values[::-1], _g.k.values[::-1])
                        _ax.plot(_k, 100 * _iv, "o", color=_c, ms=6, mec="black")
                _rows.append({"root": _r, "date": _d, "dte": int(_e.dte),
                              "ATM": 100 * _e.atm_iv, "RR25": 100 * _e.rr25,
                              "BF25": 100 * _e.bf25, "RR10": 100 * _e.rr10,
                              "strikes": int(_e.n_strikes)})
            _ax.axvline(0, color="#999", lw=0.7, ls=":")
            _ax.set_xlim(-6, 6)
            _ax.set_title(f"{_r}: OTM smile, expiry nearest 30 days", fontsize=10)
            _ax.set_xlabel("ln(K/F), %   (left: foreign-currency puts, right: calls)")
            _ax.set_ylabel("implied vol (%)")
            _ax.grid(alpha=0.25)
            _ax.legend(fontsize=8, frameon=False)
        _fig.suptitle("EMPIRICAL: strike-level IV from CME settlements, 2024-08 "
                      "", fontsize=11)
        _fig.tight_layout()
        _t = pd.DataFrame(_rows).round(2)
        snap_out = mo.vstack([_fig, mo.ui.table(_t, selection=None, label="25-delta points of "
                                                "the plotted expiries (vol points)")])
    snap_out
    return


@app.cell(hide_code=True)
def _(mo, panel, pd):
    _txt = "Snapshot numbers need the derived panel."
    if panel is not None:
        _j = panel[(panel.root == "6J")
                   & panel.date.isin(pd.to_datetime(["2024-08-01", "2024-08-05"]))]
        _j = (_j.assign(d30=(_j.dte - 30).abs()).sort_values(["date", "d30"])
              .groupby("date").first())
        _a, _b = _j.iloc[0], _j.iloc[1]
        _c = panel[(panel.root == "6J") & (panel.date == "2024-08-30")]
        _c = _c.loc[(_c.dte - 30).abs().idxmin()]
        _txt = f"""
    **What the snapshot shows.** For 6J the near-30-day ATM vol went from
    {100 * _a.atm_iv:.2f}% on 1 August to {100 * _b.atm_iv:.2f}% on 5 August, and RR25 from
    {100 * _a.rr25:+.2f} to {100 * _b.rr25:+.2f} vol points. The whole smile lifted and tilted
    further toward yen calls: the market paid up for protection against a further yen rally,
    which is the direction the unwind was moving. 6E moved far less. By 30 August 6J was back
    near its 1 August level (ATM {100 * _c.atm_iv:.2f}%, RR25 {100 * _c.rr25:+.2f}).
    """
    mo.md(_txt)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 2. Skew by currency over time

    Monthly median RR25 of 20-45 day smiles (committed aggregate). Grey bands are missing
    months, not zeros.
    """)
    return


@app.cell
def _(mo):
    skew_roots = mo.ui.multiselect(["6A", "6B", "6C", "6E", "6J", "6N", "6S"],
                                   value=["6A", "6E", "6J", "6S"], label="Roots")
    skew_metric = mo.ui.dropdown({"25-delta risk reversal": "rr25_volpts",
                                  "10-delta risk reversal": "rr10_volpts",
                                  "25-delta butterfly": "bf25_volpts",
                                  "10-delta butterfly": "bf10_volpts",
                                  "ATM vol": "atm_iv_volpts"},
                                 value="25-delta risk reversal", label="Series")
    mo.hstack([skew_roots, skew_metric], justify="start", gap=3)
    return skew_metric, skew_roots


@app.cell
def _(AGG_MONTHS, COVERAGE, agg, mo, pd, plt, skew_metric, skew_roots):
    _a = agg[agg.tenor_bucket == "20-45d"].copy()
    _a["m"] = pd.PeriodIndex(_a.month, freq="M").to_timestamp()
    _full = pd.date_range(AGG_MONTHS[0] + "-01", AGG_MONTHS[-1] + "-01", freq="MS")
    _missing = [m for m in _full if m.strftime("%Y-%m") not in set(AGG_MONTHS)]
    _pal = {"6A": "#e76f51", "6B": "#8d99ae", "6C": "#2a9d8f", "6E": "#1d3557",
            "6J": "#e63946", "6N": "#f4a261", "6S": "#6a4c93"}
    _roots = skew_roots.value or ["6E"]
    # one panel per root, shared y axis: overlaid monthly lines were hard to tell apart
    _fig, _axs = plt.subplots(len(_roots), 1, figsize=(12, 0.4 + 1.7 * len(_roots)),
                              sharex=True, sharey=True, squeeze=False)
    for _ax, _r in zip(_axs[:, 0], _roots):
        _s = _a[_a.root == _r].set_index("m")[skew_metric.value].reindex(_full)
        _ax.fill_between(_s.index, _s.values, 0, color=_pal[_r], alpha=0.25, step="mid")
        _ax.plot(_s.index, _s.values, color=_pal[_r], lw=1.3, marker=".", ms=3)
        _ax.axhline(0, color="#555", lw=0.7)
        for _m in _missing:
            _ax.axvspan(_m, _m + pd.offsets.MonthBegin(1), color="#ddd", alpha=0.6, lw=0)
        _ax.text(0.005, 0.92, f"{_r}: median {_s.median():+.2f}", transform=_ax.transAxes,
                 fontsize=9, va="top", color=_pal[_r], fontweight="bold")
        _ax.grid(alpha=0.25)
    _axs[len(_roots) // 2, 0].set_ylabel(f"{skew_metric.selected_key} (vol pts)")
    _axs[0, 0].set_title(f"EMPIRICAL: monthly median, 20-45 day smiles ({COVERAGE}; grey = "
                         "no data)", fontsize=10)
    _fig.tight_layout()

    _t = (_a.groupby("root").agg(months=("month", "nunique"),
                                 atm=("atm_iv_volpts", "median"),
                                 rr25=("rr25_volpts", "median"),
                                 rr10=("rr10_volpts", "median"),
                                 bf25=("bf25_volpts", "median"),
                                 bf10=("bf10_volpts", "median"),
                                 rr25_positive_pct=("rr25_volpts", lambda x: 100 * (x > 0).mean()))
          .round(2).reset_index())
    skew_table = _t
    mo.vstack([_fig, mo.ui.table(_t, selection=None,
                                 label="Median of monthly medians, 20-45 day bucket, vol points "
                                       f"({COVERAGE}; 6N from 2014)")])
    return (skew_table,)


@app.cell(hide_code=True)
def _(mo, skew_table):
    _t = skew_table.set_index("root")
    mo.md(f"""
    **Which side is rich.** Commodity and European currencies have negative RR25: their puts
    (a fall against the USD) are dearer than calls. AUD is the most skewed
    ({_t.loc['6A', 'rr25']:+.2f} vol points, RR25 positive in {_t.loc['6A', 'rr25_positive_pct']:.0f}%
    of months), then GBP, CAD and EUR (about {_t.loc['6E', 'rr25']:+.2f}). The yen is the
    exception: RR25 {_t.loc['6J', 'rr25']:+.2f}, positive in {_t.loc['6J', 'rr25_positive_pct']:.0f}%
    of months, so yen calls are rich. This is the funding-currency pattern: in risk-off episodes
    carry trades unwind and the yen rallies, so protection against a yen rise costs more. CHF sits
    near zero ({_t.loc['6S', 'rr25']:+.2f}) and changes sign ({_t.loc['6S', 'rr25_positive_pct']:.0f}%
    of months positive), consistent with a partial safe haven. NZD (from 2014) has put skew like AUD
    (RR25 {_t.loc['6N', 'rr25']:+.2f}, BF25 {_t.loc['6N', 'bf25']:+.2f}). An earlier build that stopped in
    2019-05 showed 6N almost flat; over the full sample it looks like the other commodity
    currencies.
    """)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 3. Term structure: does ATM vol invert on stress days?

    For each day and root, slope = median ATM IV of 75-105 day expiries minus 20-45 day
    expiries (vol points). Negative slope = inverted (short-dated vol above long-dated).
    """)
    return


@app.cell
def _(mo, panel):
    ts_root = mo.ui.dropdown(["6A", "6B", "6C", "6E", "6J", "6N", "6S"], value="6J",
                             label="Root")
    _dates = (sorted(panel.date.dt.strftime("%Y-%m-%d").unique()) if panel is not None
              else ["2024-08-05"])
    ts_dates = mo.ui.multiselect(_dates, value=[d for d in ["2024-08-01", "2024-08-05", "2024-08-30"]
                                                if d in _dates], label="Days")
    mo.hstack([ts_root, ts_dates], justify="start", gap=3)
    return ts_dates, ts_root


@app.cell
def _(COVERAGE, mo, np, panel, pd, plt, ts_dates, ts_root):
    ts_out = mo.md("Daily term structure needs the derived panel (aggregate mode).")
    slopes = None
    if panel is not None:
        _b = np.select([(panel.dte >= 20) & (panel.dte < 45),
                        (panel.dte >= 75) & (panel.dte < 105)], ["s", "l"], "x")
        _t = (panel[_b != "x"].assign(b=_b[_b != "x"])
              .groupby(["date", "root", "b"]).atm_iv.median().unstack().dropna())
        _t["slope"] = 100 * (_t.l - _t.s)
        _t["stress"] = _t.groupby("root").s.transform(lambda x: x >= x.quantile(0.9))
        slopes = _t.reset_index()
        _fig, (_a1, _a2) = plt.subplots(1, 2, figsize=(12, 4))
        for _d in ts_dates.value:
            _p = panel[(panel.root == ts_root.value) & (panel.date == _d)].sort_values("dte")
            _p = _p[_p.dte <= 400]
            _a1.plot(_p.dte, 100 * _p.atm_iv, "o-", ms=4, label=_d)
        _a1.set_xlabel("days to expiry")
        _a1.set_ylabel("ATM IV (%)")
        _a1.set_title(f"{ts_root.value}: ATM IV across listed expiries", fontsize=10)
        _a1.legend(fontsize=8, frameon=False)
        _a1.grid(alpha=0.25)
        _r = slopes[slopes.root == ts_root.value]
        _a2.scatter(100 * _r.s, _r.slope, s=4, alpha=0.4,
                    c=np.where(_r.stress, "#e63946", "#457b9d"))
        _a2.axhline(0, color="#555", lw=0.7)
        _a2.set_xlabel("20-45 day ATM IV (%)  (red: top 10% of days for this root)")
        _a2.set_ylabel("slope 75-105d minus 20-45d (vol pts)")
        _a2.set_title(f"{ts_root.value}: higher short-dated vol, flatter or inverted curve",
                      fontsize=10)
        _a2.grid(alpha=0.25)
        _fig.suptitle(f"EMPIRICAL ({COVERAGE})", fontsize=11)
        _fig.tight_layout()
        _inv = (slopes.groupby(["root", "stress"]).slope.apply(lambda x: 100 * (x < 0).mean())
                .unstack().round(0).rename(columns={False: "inverted % other days",
                                                     True: "inverted % top-10% days"}))
        _inv["days"] = slopes.groupby("root").size()
        _all = slopes.groupby("stress").slope.apply(lambda x: 100 * (x < 0).mean())
        ts_out = mo.vstack([_fig, mo.md(f"""
    /// admonition | Exploratory, post hoc
    "Stress" = the top 10% of days by 20-45 day ATM IV within each root, a cut chosen for this
    notebook. Days are overlapping and roots are correlated, so no significance is claimed.
    ///
    Across roots, the curve is inverted on {_all[True]:.0f}% of top-10% days and on
    {_all[False]:.0f}% of other days ({len(slopes):,} root-days with both buckets).
    """), mo.ui.table(_inv.reset_index(), selection=None, label="Share of inverted days by root")])
    ts_out
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 4. Wings and the VRP: is the ATM premium the whole story?

    The main study measures the VRP at the money only. A seller of strangles or risk reversals
    is paid on the wings, which are priced at ATM plus the butterfly and plus or minus half the
    risk reversal. The question is whether the wings carry an extra premium.
    """)
    return


@app.cell
def _(COVERAGE, ROOT, mo, pd, skew_table):
    _t1 = pd.read_csv(ROOT / "results" / "tables" / "table_1_vrp_by_root.csv",
                      index_col="economic_root")
    _w = skew_table.set_index("root")[["bf25", "bf10", "rr25"]].join(
        _t1["median_vrp_spread"].round(2).rename("ATM IV - RV (table_1)"))
    _w["10d put above ATM"] = (_w.bf10 - skew_table.set_index("root").rr10 / 2).round(2)
    mo.vstack([mo.ui.table(_w.reset_index(), selection=None,
                           label=f"Vol points. bf/rr: 20-45d smiles, {COVERAGE}. "
                                 "ATM IV - RV: table_1, full 2010-2026 ATM panel."),
               mo.md("""
    Compare the bf10 column with the ATM IV − RV column: the wing mark-ups are of the same
    order as the ATM premium, and the 10-delta put on AUD is priced furthest above ATM. The
    smile and ATM tables cover the same 2010-2026 span but different filters, and implied wing
    vol is not a realised wing premium: read this as a size comparison, not a decomposition.
    """)])
    return


@app.cell
def _(mo, norm, np, panel, pd):
    exc_out = mo.md("Exceedance check needs the derived panel.")
    if panel is not None:
        # one smile per (root, expiry): the observation closest to 30 days, 25-40 days out;
        # the end point is the last settlement in the panel for that expiry (5-10 days before it)
        _last = (panel.sort_values("dte").groupby(["root", "expiry"]).first()
                 [["F", "dte"]].rename(columns={"F": "F_end", "dte": "dte_end"}))
        _st = panel[(panel.dte >= 25) & (panel.dte <= 40)].copy()
        _st["d30"] = (_st.dte - 30).abs()
        _st = (_st.sort_values("d30").groupby(["root", "expiry"]).first().join(_last)
               .dropna(subset=["iv25p", "iv25c"]))
        _st = _st[_st.dte_end <= 10]
        _z = norm.ppf(0.75)
        _rows = []
        for _side, _iv, _sg in (("put", "iv25p", -1), ("call", "iv25c", 1)):
            _s, _T = _st[_iv], _st["T"]
            _h = (_st.dte - _st.dte_end) / 365.25
            _K = _st.F * np.exp(_sg * _z * _s * np.sqrt(_T) + 0.5 * _s**2 * _T)
            _d2 = (np.log(_st.F / _K) - 0.5 * _s**2 * _h) / (_s * np.sqrt(_h))
            _imp = norm.cdf(-_d2) if _side == "put" else norm.cdf(_d2)
            _hit = (_st.F_end < _K) if _side == "put" else (_st.F_end > _K)
            _n = len(_hit)
            _rows.append({"wing": f"25-delta {_side}", "expiries": _n,
                          "implied probability %": 100 * _imp.mean(),
                          "realised frequency %": 100 * _hit.mean(),
                          "binomial s.e. %": 100 * np.sqrt(_imp.mean() * (1 - _imp.mean()) / _n)})
        _r = pd.DataFrame(_rows).round(1)
        exc_out = mo.vstack([mo.md("""
    /// admonition | Exploratory, post hoc
    How often did the futures price finish beyond the 25-delta strikes, compared with the
    probability the wing IV implied? One smile per root and expiry (closest to 30 days), end
    point = last settlement 5-10 days before expiry, implied probability from the wing IV over
    that horizon. The standard error ignores correlation across roots, so it is too small. This
    counts crossings only; it says nothing about how far beyond the strike the price went,
    which is what a wing seller pays.
    ///
    """), mo.ui.table(_r, selection=None, label=f"{COVERAGE}; all roots (6N from 2014)")])
    exc_out
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## The eight questions

    **1. Mechanism.** The smile prices the shape of the distribution of F_T, not only its width.
    Risk reversals price asymmetry (which way crashes go), butterflies price fat tails. Both are
    set by hedging demand: who needs protection against which move.

    **2. Prior belief.** Commodity currencies (AUD, CAD, NZD) have rich puts; the yen and perhaps
    CHF have rich calls because they rally in risk-off; wings are priced above ATM (BF > 0);
    short-dated vol rises above long-dated vol in stress. Before this panel the repository had no
    evidence on any of it: the main study is ATM only.

    **3. Change the assumptions.** Pick roots and days in the snapshot, series and roots in the
    skew chart, a root and days for the term structure.

    **4. Why.** Carry-funding currencies are bought back in a sell-off of risk assets, so their
    upside is the crash direction; for AUD the crash direction is down. Event risk is front-loaded
    in time, so on stress days the front of the vol curve jumps more than the back.

    **5. Historical evidence (this panel).** Monthly median RR25 (20-45 days)
    is negative in almost every month for AUD, CAD and GBP, mostly negative for EUR, mostly
    positive for JPY and split for CHF (exact shares in the section 2 table); NZD has put skew
    like AUD. BF25 and BF10 are positive for every root. The ATM curve is inverted
    on most top-decile vol days. On 2024-08-05 the 6J smile lifted and tilted toward yen calls.
    In the crossing check the put wing was crossed a little more often than its IV implied and
    the call wing a little less, each by under two (too small) standard errors. A drift in the
    futures over the sample would produce that pattern too, so it is not evidence of mispricing.

    **6. Limitations.** 2017-06 (symbol migration) has no 20-105 day smiles. Settlement prices, not trades; far wings are
    settled by the exchange, not traded every day. Linear interpolation in delta, no
    extrapolation, so 10-delta points are often missing for short expiries. Delta is forward
    Black-76 delta without premium adjustment, unlike OTC FX conventions. 6N has thin open interest.

    **7. Belief update.** The ATM VRP is not the whole story: wings carry extra implied vol of a
    similar size, with currency-specific direction. Whether that is a premium (sold for more
    than it pays out) is not answered here; the crossing check is weak and ignores magnitude.

    **8. Next.** Compute a hedged P&L for 25-delta strangles
    and risk reversals, by root, out of sample from 2013, with settlement-based costs.

    /// admonition | Interview defence
    **Q: 6J RR25 is positive. Which side is rich?** 6J is USD per JPY, so its calls pay when the
    yen strengthens. Positive RR25 means yen calls are dearer: the market pays for protection
    against a yen rally, which is what happens when carry trades unwind. In USD/JPY quoting that
    is a negative risk reversal.

    **Q: Why is AUD skew so negative?** AUD is a risk-on, commodity-linked currency; in sell-offs
    it falls, so demand for AUD puts is persistent.

    **Q: How do you know these IVs are clean?** Partly. Near-ATM put-call parity on settlements
    holds to machine precision in most months, which shows the settlements come from one
    consistent CME curve, not that every strike traded. Prices at or below intrinsic and below
    two ticks are dropped, IV is restricted to 1-60%, and 6N before 2014 is excluded.

    **Q: Does a positive butterfly mean selling wings makes money?** No. It means wings are priced
    above a flat-vol lognormal. Whether they pay out less than they cost needs realised tail
    outcomes, which this notebook only checks crudely.

    **Q: What is missing from the term-structure claim?** Full coverage (see the map),
    a stress definition chosen here, overlapping days. It is a description, not a test.
    ///
    """)
    return


if __name__ == "__main__":
    app.run()
