"""Every number quoted in docs/curriculum.md and START_HERE.md, computed from repository files.

    python docs/curriculum_numbers.py          # prints name = value

tests/test_learning_docs.py checks that each value appears in the documents and that the
documents quote no other decimal, percentage or comma-grouped number.
Groups: committed results (always), hypothetical Black-76 examples (always), the notebook 3
simulation (needs marimo), and the 2024-08 smile snapshot (needs the derived smile panel,
FX_SMILE_DIR, which is licensed-data-derived and not in the repository).
"""
import importlib.util
import os
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.stats import norm

ROOT = Path(__file__).resolve().parents[1]
import sys  # noqa: E402

sys.path.insert(0, str(ROOT))
from fxvrp.black76 import greeks, price  # noqa: E402
from fxvrp.stats import nw_t  # noqa: E402

CONTRACT = 125_000


def f(x, d=2, sign=False):
    return f"{x:+.{d}f}" if sign else f"{x:.{d}f}"


def results():
    s = pd.read_csv(ROOT / "results" / "robust_strategy_summary_v3.csv", index_col=0)
    t1 = pd.read_csv(ROOT / "results" / "tables" / "table_1_vrp_by_root.csv", index_col=0)
    t2 = pd.read_csv(ROOT / "results" / "tables" / "table_2_vrp_by_tenor.csv", index_col=0)
    t4 = pd.read_csv(ROOT / "results" / "tables" / "table_4_yearly_median_vrp_by_root.csv",
                     index_col=0)
    st, top = s.loc["static_all_roots_all_tenors"], s.loc["xs_top1_iv_z_by_date_tenor"]
    p_top = 2 * (1 - norm.cdf(top.t_nw63))
    d = pd.read_csv(ROOT / "results" / "strategy_daily_payoff.csv", parse_dates=["date"])

    def split(col, a, b):
        y = d.loc[d.date.dt.year.between(a, b), col].dropna()
        return y.mean(), nw_t(y.values, 63)

    s1, s2 = split("static", 2010, 2012), split("static", 2013, 2026)
    x1, x2 = split("xs_top1", 2010, 2012), split("xs_top1", 2013, 2026)
    return {
        "static_mean": f(st["mean"]), "static_median": f(st["median"]),
        "static_pos": f(st.positive_pct, 1), "static_t": f(st.t_nw63),
        "static_t21": f(st.t_nonoverlap21), "static_t_naive": f(st.t_naive, 1),
        "static_skew": f(st["skew"]), "static_kurt": f(st.excess_kurtosis, 1),
        "top1_mean": f(top["mean"]), "top1_t": f(top.t_nw63), "top1_t21": f(top.t_nonoverlap21),
        "top1_pos": f(top.positive_pct, 1),
        "n_variants": str(len(s)),
        "best_t_is_top1": str(s.t_nw63.idxmax() == "xs_top1_iv_z_by_date_tenor"),
        "top1_p": f(p_top, 3), "top1_p_bonf": f(min(1, len(s) * p_top), 2),
        "vrp_6J": f(t1.loc["6J", "median_vrp_spread"], sign=True),
        "vrp_6N": f(t1.loc["6N", "median_vrp_spread"]),
        "vrp_30d": f(t2.loc[30, "median_vrp_spread"]),
        "vrp_90d": f(t2.loc[90, "median_vrp_spread"]),
        "y2022_6J": f(t4.loc[2022, "6J"]), "y2022_6E": f(t4.loc[2022, "6E"]),
        "y2022_neg": str(int((t4.loc[2022] < 0).sum())),
        "split_static_early": f(s1[0]), "split_static_early_t": f(s1[1]),
        "split_static_late": f(s2[0]), "split_static_late_t": f(s2[1]),
        "split_top1_early": f(x1[0]), "split_top1_early_t": f(x1[1]),
        "split_top1_late": f(x2[0]), "split_top1_late_t": f(x2[1]),
    }


def smile():
    m = pd.read_csv(ROOT / "results" / "smile" / "smile_monthly_medians.csv")
    m = m[(m.tenor_bucket == "20-45d") & ~((m.root == "6N") & (m.month < "2014-01"))]
    g = m.groupby("root").rr25_volpts
    c = pd.read_csv(ROOT / "results" / "smile" / "smile_checks_summary.csv")
    return {
        "rr25_6J": f(g.median()["6J"], sign=True), "rr25_6E": f(g.median()["6E"]),
        "rr25_6A": f(g.median()["6A"]), "rr25_6S": f(g.median()["6S"], sign=True),
        "rr25_6J_pos": f(100 * (m[m.root == "6J"].rr25_volpts > 0).mean(), 0),
        "rr25_6A_pos": f(100 * (m[m.root == "6A"].rr25_volpts > 0).mean(), 0),
        "parity_exact": str(int((c.parity_nearatm_abs_rel_median < 1e-12).sum())),
        "smile_months": str(len(c)),
    }


def black76():
    F, s, T = 1.08, 0.07, 30 / 365.25
    straddle = float(price(F, F, T, s, 1) + price(F, F, T, s, -1))
    straddle8 = float(price(F, F, T, 0.08, 1) + price(F, F, T, 0.08, -1))
    call = float(price(F, F, T, s, 1))
    iv_back = brentq(lambda v: float(price(F, F, T, v, 1)) - round(call, 5), 0.001, 1.0)
    g = greeks(F, F, T, s, 1)
    vega = 2 * g["vega"] / 100 * CONTRACT
    gamma_cent = 2 * g["gamma"] * 0.01
    theta_day = 2 * g["theta"] / 365.25 * CONTRACT
    theta_id = -0.5 * 2 * g["gamma"] * F**2 * s**2 / 365.25 * CONTRACT
    assert abs(theta_day - theta_id) < 1e-9
    st = pd.read_csv(ROOT / "results" / "robust_strategy_summary_v3.csv",
                     index_col=0).loc["static_all_roots_all_tenors", "mean"]
    one_day = F * s / np.sqrt(365.25)  # 1-sd daily move in USD per EUR at 7%
    return {
        "straddle": f(straddle, 5), "straddle_usd": f"{straddle * CONTRACT:,.0f}",
        "be_lo": f(F - straddle, 4), "be_hi": f(F + straddle, 4),
        "straddle8_usd": f"{straddle8 * CONTRACT:,.0f}",
        "be_shift8": f(straddle8 - straddle, 4),
        "call": f(round(call, 5), 5), "iv_back": f(100 * iv_back, 2),
        "vega_usd": f"{vega:,.0f}", "gamma_cent": f(gamma_cent, 3),
        "theta_day": f(theta_day, 1), "proxy_usd": f"{st * vega:,.0f}",
        "one_day_move": f(one_day, 5),
        "one_day_gain": f"{0.5 * 2 * g['gamma'] * one_day**2 * CONTRACT:,.1f}",
    }


def simulation():
    """Defaults of notebook 3, Part B (IV 7% sold, 6.5% realised, daily hedge, seed 7)."""
    p = ROOT / "notebooks" / "interactive" / "03_vrp_evidence_and_short_vol.py"
    spec = importlib.util.spec_from_file_location("nb3", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    _, d = mod.app.run()
    st, sw = d["sim_stats"], d["sweep"].set_index("hedges per day")
    return {
        "sim_mean": f"{st['mean net P&L (USD)']:+,.0f}", "sim_pos": f(st["positive %"], 0),
        "sim_q1": f"{-st['1% quantile']:,.0f}", "sim_skew": f(st["skew"]),
        "sim_q1_24": f"{-np.quantile(d['run'](24.0, 0.5)['net'], 0.01):,.0f}",
        "sim_err_daily": f"{sw.loc[1.0, 'hedge error std, no-jump paths']:,.0f}",
        "sim_err_24": f"{sw.loc[24.0, 'hedge error std, no-jump paths']:,.0f}",
        "sim_cost_daily": f"{sw.loc[1.0, 'mean cost']:,.0f}",
        "sim_cost_24": f"{sw.loc[24.0, 'mean cost']:,.0f}",
        "sim_jump_err": f"{st['mean hedge error, jump paths']:,.0f}",
    }


def panel():
    """2024-08 6J snapshot from the derived smile panel (not in the repository)."""
    d = Path(os.environ.get("FX_SMILE_DIR",
                            Path.home() / "datasets" / "derived" / "fx_options_smile"))
    pf = d / "smile_panel_v3.parquet"
    if not pf.exists():
        return None
    p = pd.read_parquet(pf, columns=["date", "root", "dte", "atm_iv", "rr25"])
    p = p[(p.root == "6J") & p.date.isin(pd.to_datetime(["2024-08-01", "2024-08-05"]))]
    p = p.assign(d30=(p.dte - 30).abs()).sort_values(["date", "d30"]).groupby("date").first()
    a, b = p.iloc[0], p.iloc[1]
    return {"j_atm_0801": f(100 * a.atm_iv), "j_atm_0805": f(100 * b.atm_iv),
            "j_rr_0801": f(100 * a.rr25, sign=True), "j_rr_0805": f(100 * b.rr25, sign=True)}


def hedged():
    """Delta-hedged short straddles (step 19), equal-weight monthly series, results/hedged."""
    s = pd.read_csv(ROOT / "results" / "hedged" / "summary_by_root_period.csv")
    s = s[(s.root == "pooled_monthly_ew") & (s.measure == "pnl_vp")].set_index("period")
    return {"h_all": f(s.loc["all", "mean"]), "h_all_t": f(s.loc["all", "t_nw"]),
            "h_early": f(s.loc["2010-06..2012-12", "mean"]), "h_early_t": f(s.loc["2010-06..2012-12", "t_nw"]),
            "h_late": f(s.loc["2013-01..2026-06", "mean"]), "h_late_t": f(s.loc["2013-01..2026-06", "t_nw"])}


def all_numbers(with_sim=True, with_panel=True):
    out = {**results(), **smile(), **black76(), **hedged()}
    if with_sim:
        out.update(simulation())
    if with_panel:
        out.update(panel() or {})
    return out


if __name__ == "__main__":
    for k, v in all_numbers().items():
        print(f"{k} = {v}")
