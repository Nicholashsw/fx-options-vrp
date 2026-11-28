"""Tests for the delta-hedged straddle engine (fxvrp/hedged.py, step 19). No data needed."""
import numpy as np
import pytest

from fxvrp.black76 import greeks, price
from fxvrp.hedged import hedged_path, price_grid, straddle_from_otm


def test_parity_straddle_from_either_leg():
    F, tau, s = 1.10, 30 / 365.25, 0.08
    for K in (1.08, 1.10, 1.12):
        st = price(F, K, tau, s, 1) + price(F, K, tau, s, -1)
        otm = price(F, K, tau, s, -1) if K < F else price(F, K, tau, s, 1)
        assert straddle_from_otm(otm, F, K) == pytest.approx(st, abs=1e-14)


def _path(F, iv, K=1.10, dte0=35):
    n = len(F)
    dte = dte0 - np.arange(n)
    tau = dte / 365.25
    cp = np.where(K < np.asarray(F), -1.0, 1.0)
    otm = price(np.asarray(F), K, tau, np.asarray(iv), cp)
    return hedged_path(F, K, tau, iv, otm, np.ones(n)), tau


def test_flat_market_pnl_is_theta_and_matches_carry():
    h, _ = _path(np.full(10, 1.10), np.full(10, 0.08))
    assert (h.pnl[:-1] > 0).all()                      # short straddle earns time decay
    assert h.vega_pnl.abs().max() == 0
    assert np.allclose(h.carry[:-1], h.pnl[:-1], rtol=0.03)


def test_hedge_uses_only_same_day_data():
    F = np.array([1.10, 1.11, 1.09, 1.12, 1.10])
    iv = np.array([0.08, 0.085, 0.09, 0.07, 0.08])
    a, _ = _path(F, iv)
    F2, iv2 = F.copy(), iv.copy()
    F2[3:], iv2[3:] = 1.30, 0.30                       # change the future from day 3 on
    b, _ = _path(F2, iv2)
    assert np.array_equal(a.delta[:3], b.delta[:3])
    assert np.array_equal(a.pnl[:2], b.pnl[:2])


def test_missing_mark_carries_iv_and_reprices():
    F = np.array([1.10, 1.11, 1.12, 1.11])
    iv = np.array([0.08, 0.09, np.nan, 0.085])
    n, K = 4, 1.10
    tau = (35 - np.arange(n)) / 365.25
    otm = price(F, K, tau, np.nan_to_num(iv, nan=0.09), 1)
    otm[2] = np.nan
    h = hedged_path(F, K, tau, iv, otm, np.ones(n))
    assert list(h.carried) == [False, False, True, False]
    expect = price(F[2], K, tau[2], 0.09, 1) + price(F[2], K, tau[2], 0.09, -1)
    assert h.V[2] == pytest.approx(expect, abs=1e-14)


def test_futures_traded_counts_entry_rebalances_and_unwind():
    F = np.array([1.10, 1.12, 1.08, 1.10])
    h, _ = _path(F, np.full(4, 0.08))
    d = h.delta.values
    expect = abs(d[0]) + abs(d[1] - d[0]) + abs(d[2] - d[1]) + abs(d[2])
    assert h.fut_traded.sum() == pytest.approx(expect)


def test_pnl_components_add_up():
    rng = np.random.default_rng(0)
    F = 1.10 * np.exp(np.cumsum(rng.normal(0, 0.005, 20)))
    iv = 0.08 + np.cumsum(rng.normal(0, 0.002, 20))
    h, _ = _path(F, iv)
    assert np.allclose(h.pnl, h.carry + h.vega_pnl + h.resid)


@pytest.mark.parametrize("ratio", [1.0, 0.75])
def test_monte_carlo_hedged_pnl_tracks_variance_spread(ratio):
    # Constant IV 8%, realised vol 8% x ratio, 30 daily steps of 1/365.25 years.
    rng = np.random.default_rng(1)
    s_imp, n, K, dt = 0.08, 31, 1.10, 1 / 365.25
    s_real = ratio * s_imp
    pnl = []
    for _ in range(2000):
        r = rng.normal(-0.5 * s_real**2 * dt, s_real * np.sqrt(dt), n - 1)
        F = K * np.exp(np.concatenate([[0.0], np.cumsum(r)]))
        h, tau = _path(F, np.full(n, s_imp), K=K, dte0=35)
        pnl.append(h.pnl.sum() / (greeks(K, K, tau[0], s_imp, 1)["vega"] * 2 / 100))
    pnl = np.array(pnl)
    se = pnl.std() / np.sqrt(len(pnl))
    if ratio == 1.0:
        assert abs(pnl.mean()) < 3 * se
    else:
        # constant-gamma approximation: (s_imp^2 - s_real^2) / (2 s_imp) over 30 of 35 days
        approx = 100 * (s_imp**2 - s_real**2) / (2 * s_imp) * 30 / 35
        assert pnl.mean() > 0
        assert pnl.mean() == pytest.approx(approx, rel=0.35)


def test_price_grid():
    assert price_grid([0.7805, 0.7810, 0.78155]) == 5e-5
    assert price_grid([0.7800, 0.7810, 0.7820]) == 1e-4
    assert price_grid([0.0091235, 0.009124]) == 5e-7


# --- numbers quoted in docs/hedged_backtest.md, checked against results/hedged -------------
import os  # noqa: E402

import pandas as pd  # noqa: E402

_R = os.path.join(os.path.dirname(__file__), "..", "results", "hedged")
_DOC = open(os.path.join(os.path.dirname(__file__), "..", "docs", "hedged_backtest.md"),
            encoding="utf-8").read()


def _s(period, root, measure, col):
    d = pd.read_csv(os.path.join(_R, "summary_by_root_period.csv"))
    return d[(d.period == period) & (d.root == root) & (d.measure == measure)][col].iloc[0]


def _dec(period, col):
    d = pd.read_csv(os.path.join(_R, "decomposition.csv"))
    return d[(d.period == period) & (d.root == "pooled")][col].iloc[0]


def _cost(period, col):
    d = pd.read_csv(os.path.join(_R, "cost_sensitivity.csv"))
    return d[(d.period == period) & (d.root == "pooled") & (d.fut_cost_ticks == 0.5)][col].iloc[0]


def _chk(name):
    return pd.read_csv(os.path.join(_R, "checks.csv"), index_col=0)["value"][name]


M = "pooled_monthly_ew"
DOC_CLAIMS = [
    ("| 2010-06 to 2012-12 | 31 | 0.83 | 2.58 | 1.44 | 3.52 |",
     [(0.83, lambda: _s("2010-06..2012-12", M, "pnl_vp", "mean")),
      (2.58, lambda: _s("2010-06..2012-12", M, "pnl_vp", "t_nw")),
      (1.44, lambda: _s("2010-06..2012-12", M, "proxy_vp", "mean")),
      (3.52, lambda: _s("2010-06..2012-12", M, "proxy_vp", "t_nw"))]),
    ("| 2013-01 to 2026-06 | 158 | -0.14 | -1.02 | 0.27 | 1.79 |",
     [(-0.14, lambda: _s("2013-01..2026-06", M, "pnl_vp", "mean")),
      (-1.02, lambda: _s("2013-01..2026-06", M, "pnl_vp", "t_nw")),
      (0.27, lambda: _s("2013-01..2026-06", M, "proxy_vp", "mean")),
      (1.79, lambda: _s("2013-01..2026-06", M, "proxy_vp", "t_nw"))]),
    ("| all | 189 | 0.02 | 0.14 | 0.46 | 2.98 |",
     [(0.02, lambda: _s("all", M, "pnl_vp", "mean")),
      (0.14, lambda: _s("all", M, "pnl_vp", "t_nw")),
      (0.46, lambda: _s("all", M, "proxy_vp", "mean")),
      (2.98, lambda: _s("all", M, "proxy_vp", "t_nw"))]),
    ("| Variance version, (IV^2 - RV^2) / (2 IV) | -0.06 |",
     [(-0.06, lambda: _dec("all", "var_spread_holding_vp_mean"))]),
    ("| Vega P&L from the strike moving along the smile | -0.31 |",
     [(-0.31, lambda: _dec("all", "vega_smile_vp_mean"))]),
    ("| Residual (higher order, mostly vanna; discrete hedging; carried marks) | +0.34 |",
     [(0.34, lambda: _dec("all", "resid_vp_mean"))]),
    ("| 2010-06 to 2012-12 | 256 | 0.63 | 10.1 |",
     [(256, lambda: _cost("2010-06..2012-12", "gross_mean_usd")),
      (0.63, lambda: _cost("2010-06..2012-12", "breakeven_hs_vp")),
      (10.1, lambda: _cost("2010-06..2012-12", "breakeven_hs_ticks"))]),
    ("Per trade, same root and month: 0.91 (Spearman 0.89)",
     [(0.91, lambda: _chk("corr_hedged_vp_proxy_vp")),
      (0.89, lambda: _chk("spearman_hedged_vp_proxy_vp"))]),
    ("825 of 26,227 trade-days (289 trades)",
     [(825, lambda: _chk("carried_mark_days")), (26227, lambda: _chk("trade_days")),
      (289, lambda: _chk("trades_with_carried_mark"))]),
    ("correlation 0.984, slope 0.98",
     [(0.984, lambda: _chk("quiet_days_corr_pnl_carry")),
      (0.98, lambda: _chk("quiet_days_slope_pnl_on_carry"))]),
    ("lost 25,271 USD (-82 vp)",
     [(-25271, lambda: _s("all", "pooled", "pnl_usd", "worst")),
      (-82, lambda: _s("all", "pooled", "pnl_vp", "worst"))]),
]


@pytest.mark.parametrize("text,pairs", DOC_CLAIMS, ids=[c[0][:40] for c in DOC_CLAIMS])
def test_doc_numbers_match_results(text, pairs):
    assert text in _DOC
    for printed, src in pairs:
        dec = len(str(printed).split(".")[1]) if "." in str(printed) else 0
        assert round(float(src()), dec) == pytest.approx(printed), (text, printed, src())
