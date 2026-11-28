"""Black-76 price and greeks for European options on futures.

F futures price, K strike, tau years to expiry, sigma annual volatility,
cp = +1 for a call and -1 for a put, r continuously compounded rate.
With r = 0 (the convention used in step 07) the price is undiscounted.
Theta is per year of calendar time, vega per 1.00 of volatility (divide by
100 for one vol point). Works on scalars and numpy arrays.
"""
import numpy as np
from scipy.special import ndtr

SQRT_2PI = np.sqrt(2.0 * np.pi)


def _d1(F, K, tau, sigma):
    st = sigma * np.sqrt(tau)
    with np.errstate(divide="ignore", invalid="ignore"):
        d1 = (np.log(F / K) + 0.5 * sigma**2 * tau) / st
    return d1, d1 - st


def price(F, K, tau, sigma, cp, r=0.0):
    d1, d2 = _d1(F, K, tau, sigma)
    return np.exp(-r * tau) * (cp * (F * ndtr(cp * d1) - K * ndtr(cp * d2)))


def greeks(F, K, tau, sigma, cp, r=0.0):
    """Return dict with delta (dV/dF), gamma, vega, theta (dV/dt, per year)."""
    d1, d2 = _d1(F, K, tau, sigma)
    df = np.exp(-r * tau)
    pdf = np.exp(-0.5 * d1**2) / SQRT_2PI
    sq = np.sqrt(tau)
    gamma = df * pdf / (F * sigma * sq)
    vega = df * F * pdf * sq
    theta = (-df * F * pdf * sigma / (2.0 * sq)
             + r * price(F, K, tau, sigma, cp, r))
    return {"delta": df * cp * ndtr(cp * d1), "gamma": gamma,
            "vega": vega, "theta": theta}
