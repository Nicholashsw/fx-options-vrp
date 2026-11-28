"""Daily delta-hedged short straddle on one (root, expiry, strike), marked at settlements (step 19).

All prices are in USD per unit of foreign currency (the futures quote); multiply by the
contract size for USD per straddle. r = 0 and tau = dte / 365.25 as in step 07.
"""
import numpy as np
import pandas as pd

from fxvrp.black76 import greeks, price

# Units of foreign currency per futures (and per option) contract, CME standard sizes.
CONTRACT_SIZE = {"6A": 100_000, "6B": 62_500, "6C": 100_000, "6E": 125_000,
                 "6J": 12_500_000, "6N": 100_000, "6S": 125_000}

TICK_GRID = (1e-4, 5e-5, 1e-5, 5e-6, 1e-6, 5e-7, 1e-7, 5e-8)


def price_grid(values, share=0.99):
    """Coarsest step in TICK_GRID that at least `share` of the positive values sit on."""
    v = np.asarray(values, float)
    v = v[v > 0]
    for t in TICK_GRID:
        if len(v) and (np.abs(np.round(v / t) * t - v) < t * 1e-3).mean() >= share:
            return t
    return np.nan


def straddle_from_otm(otm_price, F, K):
    """Call + put at strike K from the out-of-the-money leg, by parity at r = 0 (C - P = F - K)."""
    return 2.0 * otm_price + np.abs(F - K)


def hedged_path(F, K, tau, iv, otm_price, days):
    """Short one straddle at K, hold delta_t futures from settlement t to t+1.

    F, tau, iv, otm_price: arrays over the trade's dates (entry first, exit last).
    iv / otm_price NaN = no settlement for the strike that day: the last IV is carried and the
    straddle re-marked by Black-76 at that day's F and tau. days: calendar days from each date
    to the next (last entry unused). Everything used for the day-t hedge comes from index t.
    Returns a DataFrame, one row per date, with the P&L of the interval starting that date.
    """
    F, tau, iv = (np.asarray(a, float) for a in (F, tau, iv))
    otm_price = np.asarray(otm_price, float)
    if np.isnan(iv[0]) or np.isnan(otm_price[0]):
        raise ValueError("entry needs a settlement")
    carried = np.isnan(iv) | np.isnan(otm_price)
    sig = pd.Series(iv).ffill().to_numpy()
    gc, gp = greeks(F, K, tau, sig, 1), greeks(F, K, tau, sig, -1)
    model = price(F, K, tau, sig, 1) + price(F, K, tau, sig, -1)
    V = np.where(carried, model, straddle_from_otm(otm_price, F, K))
    delta = gc["delta"] + gp["delta"]
    gamma, vega = gc["gamma"] + gp["gamma"], gc["vega"] + gp["vega"]

    dV, dF = np.diff(V), np.diff(F)
    pnl = -dV + delta[:-1] * dF
    dt = np.asarray(days, float)[:-1] / 365.25
    carry = 0.5 * gamma[:-1] * F[:-1] ** 2 * (sig[:-1] ** 2 * dt - (dF / F[:-1]) ** 2)
    vega_pnl = -vega[:-1] * np.diff(sig)
    pad = lambda a: np.append(a, 0.0)
    # futures bought or sold at each settlement: hedges delta_0..delta_{n-2}, unwind at exit
    traded = np.abs(np.diff(np.concatenate([[0.0], delta[:-1], [0.0]])))
    return pd.DataFrame({"F": F, "iv": sig, "carried": carried, "V": V, "model_V": model,
                         "delta": delta, "gamma": gamma, "vega": vega,
                         "pnl": pad(pnl), "carry": pad(carry), "vega_pnl": pad(vega_pnl),
                         "resid": pad(pnl - carry - vega_pnl), "fut_traded": traded})


def summarize(y, nw_lag=1):
    """Per-trade statistics of a P&L series (ordered in time)."""
    from fxvrp.stats import nw_t
    y = np.asarray(y, float)
    y = y[~np.isnan(y)]
    n = len(y)
    if n < 3:
        return {"n": n, "mean": y.mean() if n else np.nan}
    sd = y.std(ddof=1)
    return {"n": n, "mean": y.mean(), "median": np.median(y), "pos_pct": 100 * (y > 0).mean(),
            "skew": pd.Series(y).skew(), "worst": y.min(), "best": y.max(), "sd": sd,
            "t": y.mean() / (sd / np.sqrt(n)) if sd > 0 else np.nan,
            "t_nw": nw_t(y, nw_lag) if n > nw_lag + 2 else np.nan}
