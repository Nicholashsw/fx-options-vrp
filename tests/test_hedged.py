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
