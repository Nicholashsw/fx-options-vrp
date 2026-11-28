import numpy as np
import pytest

from fxvrp.black76 import greeks, price


def test_hull_put_on_futures():
    # Hull, Options, Futures and Other Derivatives: European put on a futures,
    # F = K = 20, r = 9%, T = 4 months, sigma = 25%, price 1.12.
    assert price(20.0, 20.0, 4 / 12, 0.25, -1, r=0.09) == pytest.approx(1.1166, abs=1e-4)


def test_put_call_parity():
    F, K, tau, s, r = 1.08, np.array([1.00, 1.05, 1.08, 1.12]), 0.25, 0.07, 0.03
    lhs = price(F, K, tau, s, 1, r) - price(F, K, tau, s, -1, r)
    assert lhs == pytest.approx(np.exp(-r * tau) * (F - K), abs=1e-14)


@pytest.mark.parametrize("cp", [1, -1])
def test_greeks_match_finite_differences(cp):
    F, K, tau, s, r, h = 1.08, 1.10, 0.2, 0.07, 0.02, 1e-4
    g = greeks(F, K, tau, s, cp, r)
    p = lambda **kw: price(**{"F": F, "K": K, "tau": tau, "sigma": s, "cp": cp, "r": r, **kw})
    assert g["delta"] == pytest.approx((p(F=F + h) - p(F=F - h)) / (2 * h), rel=1e-6)
    assert g["gamma"] == pytest.approx((p(F=F + h) - 2 * p() + p(F=F - h)) / h**2, rel=1e-4)
    assert g["vega"] == pytest.approx((p(sigma=s + h) - p(sigma=s - h)) / (2 * h), rel=1e-6)
    assert g["theta"] == pytest.approx(-(p(tau=tau + h) - p(tau=tau - h)) / (2 * h), rel=1e-5)


def test_theta_gamma_identity_at_zero_rate():
    F, K, tau, s = 1.08, np.linspace(1.0, 1.16, 9), 30 / 365.25, 0.07
    g = greeks(F, K, tau, s, 1)
    assert g["theta"] == pytest.approx(-0.5 * g["gamma"] * F**2 * s**2, rel=1e-12)


def test_matches_step07_formula():
    # The function step 07 inverts must be unchanged bit for bit at r = 0.
    from scipy.special import ndtr
    rng = np.random.default_rng(1)
    F, K = rng.uniform(0.5, 1.5, 1000), rng.uniform(0.5, 1.5, 1000)
    tau, s = rng.uniform(0.0, 0.5, 1000), rng.uniform(1e-6, 5, 1000)
    cp = np.where(rng.random(1000) < 0.5, 1.0, -1.0)
    st = s * np.sqrt(tau)
    with np.errstate(divide="ignore", invalid="ignore"):
        d1 = (np.log(F / K) + 0.5 * s**2 * tau) / st
    old = cp * (F * ndtr(cp * d1) - K * ndtr(cp * (d1 - st)))
    np.testing.assert_array_equal(price(F, K, tau, s, cp), old)
