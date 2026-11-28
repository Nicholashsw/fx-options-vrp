# /// script
# requires-python = ">=3.10"
# dependencies = ["marimo>=0.26", "numpy", "scipy", "matplotlib"]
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

    ROOT = mo.notebook_dir().parents[1]
    sys.path.insert(0, str(ROOT))
    from fxvrp.black76 import price

    CONTRACT = 125_000  # EUR per 6E contract, so USD per EUR x 125,000 = USD per contract
    return CONTRACT, mo, np, plt, price


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # 1. Option payoffs and structures on a currency future (Black-76)

    /// attention | HYPOTHETICAL
    Every number in this notebook is illustrative. Defaults are 6E-like (EUR/USD futures near
    1.08, implied volatility near 7%, contract size EUR 125,000), not market data. Prices come
    from the repository's Black-76 function (`fxvrp/black76.py`, r = 0, the same convention
    the empirical pipeline uses).
    ///

    An option on a futures contract pays `max(F_T - K, 0)` (call) or `max(K - F_T, 0)` (put)
    in USD per EUR. Multiply by 125,000 for USD per contract. Black-76 prices it today as

    $$C = F\,N(d_1) - K\,N(d_2),\quad P = K\,N(-d_2) - F\,N(-d_1),\quad
    d_{1,2} = \frac{\ln(F/K) \pm \tfrac12\sigma^2 T}{\sigma\sqrt{T}}.$$

    Pick a structure and move the controls. The solid line is P&L at expiry; the dashed line is
    the mark-to-market P&L before expiry (Black-76 at the days remaining and current IV).
    """)
    return


@app.cell
def _(mo):
    structure = mo.ui.dropdown(
        ["call", "put", "call spread", "put spread", "straddle", "strangle",
         "butterfly (calls)", "risk reversal"],
        value="straddle", label="Structure")
    side = mo.ui.radio(["long", "short"], value="long", label="Side", inline=True)
    k1 = mo.ui.slider(1.00, 1.16, step=0.005, value=1.06, label="Lower strike K1",
                      show_value=True)
    k2 = mo.ui.slider(1.00, 1.16, step=0.005, value=1.10, label="Upper strike K2",
                      show_value=True)
    f0 = mo.ui.slider(1.00, 1.16, step=0.001, value=1.08, label="Futures at entry F0",
                      show_value=True)
    iv0 = mo.ui.slider(2.0, 20.0, step=0.5, value=7.0, label="IV at entry (%)",
                       show_value=True)
    days0 = mo.ui.slider(1, 180, value=30, label="Days to expiry at entry", show_value=True)
    f_now = mo.ui.slider(1.00, 1.16, step=0.001, value=1.08, label="Futures now F",
                         show_value=True)
    iv_now = mo.ui.slider(2.0, 20.0, step=0.5, value=7.0, label="IV now (%)",
                          show_value=True)
    days_left = mo.ui.slider(0, 180, value=15, label="Days remaining now", show_value=True)
    mo.vstack([
        mo.hstack([structure, side], justify="start", gap=2),
        mo.md("Single-strike structures (call, put, straddle) use the **midpoint** of K1 and "
              "K2 (1.08 with the defaults). Butterfly: long K1, short 2 at the midpoint, long K2."),
        mo.hstack([mo.vstack([k1, k2, f0, iv0, days0]),
                   mo.vstack([f_now, iv_now, days_left])], justify="start", gap=3),
    ])
    return days0, days_left, f0, f_now, iv0, iv_now, k1, k2, side, structure


@app.cell
def _(np, price):
    def legs_for(name, ka, kb, sign):
        """Legs as (cp, strike, quantity). cp = +1 call, -1 put. ka <= kb."""
        km = round(0.5 * (ka + kb), 6)
        table = {
            "call": [(1, km, 1)],
            "put": [(-1, km, 1)],
            "call spread": [(1, ka, 1), (1, kb, -1)],
            "put spread": [(-1, kb, 1), (-1, ka, -1)],
            "straddle": [(1, km, 1), (-1, km, 1)],
            "strangle": [(-1, ka, 1), (1, kb, 1)],
            "butterfly (calls)": [(1, ka, 1), (1, km, -2), (1, kb, 1)],
            "risk reversal": [(1, kb, 1), (-1, ka, -1)],
        }
        return [(cp, k, sign * q) for cp, k, q in table[name]]

    def value(legs, F, tau, sigma):
        """Sum of Black-76 values of the legs (USD per EUR). tau = 0 gives intrinsic."""
        F = np.asarray(F, float)
        out = np.zeros_like(F)
        for cp, k, q in legs:
            if tau <= 0:
                out = out + q * np.maximum(cp * (F - k), 0.0)
            else:
                out = out + q * price(F, k, tau, sigma, cp)
        return out

    def expiry_profile(legs, premium):
        """Exact max profit, max loss and breakevens of the piecewise-linear expiry P&L.

        Kinks sit at the strikes; F_T >= 0. Beyond the top strike the slope is the
        net number of calls, so a positive (negative) slope means unlimited profit (loss).
        """
        ks = sorted({k for _, k, _ in legs})
        xs = np.array([0.0] + ks)
        ys = value(legs, xs, 0, 0) - premium
        slope = sum(q for cp, _, q in legs if cp == 1)
        hi = np.inf if slope > 1e-12 else ys.max()
        lo = -np.inf if slope < -1e-12 else ys.min()
        bes = []
        for a, b, ya, yb in zip(xs[:-1], xs[1:], ys[:-1], ys[1:]):
            if ya == 0:
                bes.append(a)
            elif ya * yb < 0:
                bes.append(a - ya * (b - a) / (yb - ya))
        if ys[-1] == 0:
            bes.append(xs[-1])
        elif slope != 0 and ys[-1] * slope < 0:
            bes.append(xs[-1] - ys[-1] / slope)
        return hi, lo, sorted(set(np.round(bes, 6)))

    return expiry_profile, legs_for, value


@app.cell
def _(
    CONTRACT,
    days0,
    days_left,
    expiry_profile,
    f0,
    iv0,
    k1,
    k2,
    legs_for,
    np,
    price,
    side,
    structure,
    value,
):
    ka, kb = sorted([k1.value, k2.value])
    if ka == kb:
        kb = round(ka + 0.01, 6)
    sign = 1 if side.value == "long" else -1
    legs = legs_for(structure.value, ka, kb, sign)
    tau0 = days0.value / 365.25
    tau_now = min(days_left.value, days0.value) / 365.25
    sig0 = iv0.value / 100
    premium = float(value(legs, f0.value, tau0, sig0))  # net paid (+) or received (-)
    max_profit, max_loss, breakevens = expiry_profile(legs, premium)

    # how the breakevens would move with 1 vol point more at entry
    prem_up = float(value(legs, f0.value, tau0, sig0 + 0.01))
    _, _, be_up = expiry_profile(legs, prem_up)

    leg_rows = [{"leg": f"{'+' if q > 0 else ''}{q} {'call' if cp == 1 else 'put'} K={k:.4f}",
                 "price at entry (USD/EUR)": round(float(price(f0.value, k, tau0, sig0, cp)), 5),
                 "USD per contract": round(float(price(f0.value, k, tau0, sig0, cp)) * q
                                           * CONTRACT, 0)}
                for cp, k, q in legs]
    grid = np.linspace(0.98, 1.18, 801)
    return (
        be_up,
        breakevens,
        grid,
        ka,
        kb,
        leg_rows,
        legs,
        max_loss,
        max_profit,
        prem_up,
        premium,
        sig0,
        tau_now,
    )


@app.cell
def _(
    CONTRACT,
    breakevens,
    f_now,
    grid,
    iv_now,
    legs,
    np,
    plt,
    premium,
    side,
    structure,
    tau_now,
    value,
):
    pnl_exp = (value(legs, grid, 0, 0) - premium) * CONTRACT
    pnl_mtm = (value(legs, grid, tau_now, iv_now.value / 100) - premium) * CONTRACT
    pnl_here = float((value(legs, f_now.value, tau_now, iv_now.value / 100) - premium)
                     * CONTRACT)

    fig, ax = plt.subplots(figsize=(9, 4.6))
    ax.axhline(0, color="#555", lw=0.8)
    ax.fill_between(grid, pnl_exp, 0, where=pnl_exp > 0, color="#2a9d8f", alpha=0.15,
                    label="profit at expiry")
    ax.fill_between(grid, pnl_exp, 0, where=pnl_exp < 0, color="#e76f51", alpha=0.15,
                    label="loss at expiry")
    ax.plot(grid, pnl_exp, color="#1d3557", lw=2.2, label="P&L at expiry")
    ax.plot(grid, pnl_mtm, color="#e63946", lw=1.8, ls="--",
            label=f"mark-to-market, {tau_now * 365.25:.0f} days left, IV {iv_now.value:.1f}%")
    for _cp, _k, _q in legs:
        ax.axvline(_k, color="#999", lw=0.7, ls=":")
    for _b in breakevens:
        if grid[0] <= _b <= grid[-1]:
            ax.plot(_b, 0, "o", color="black", ms=6)
            ax.annotate(f"BE {_b:.4f}", (_b, 0), textcoords="offset points",
                        xytext=(-28, 10), fontsize=9,
                        bbox=dict(fc="white", ec="none", alpha=0.8, pad=1))
    ax.plot(f_now.value, pnl_here, "D", color="#e63946", ms=8, zorder=5)
    ax.annotate(f"now: F={f_now.value:.3f}\nP&L {'-' if pnl_here < 0 else ''}${abs(pnl_here):,.0f}", (f_now.value, pnl_here),
                textcoords="offset points", xytext=(8, -26), fontsize=9, color="#e63946")
    ax.set_xlabel("Futures price at the horizon (USD per EUR)")
    ax.set_ylabel("P&L (USD per contract)")
    ax.set_title(f"{side.value.capitalize()} {structure.value}: net premium "
                 f"{premium:+.5f} USD/EUR = ${abs(premium) * CONTRACT:,.0f} per contract "
                 f"{'paid' if premium > 0 else 'received'} "
                 "(HYPOTHETICAL)", fontsize=10)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    _lim = np.nanmax(np.abs(np.r_[pnl_exp, pnl_mtm]))
    ax.set_ylim(-1.1 * min(_lim, 12000), 1.1 * min(_lim, 12000))
    ax.legend(fontsize=8, loc="upper center", ncol=2, frameon=False)
    ax.grid(alpha=0.25)
    fig.tight_layout()
    payoff_fig = fig
    payoff_fig
    return (pnl_here,)


@app.cell
def _(
    CONTRACT,
    be_up,
    breakevens,
    leg_rows,
    max_loss,
    max_profit,
    mo,
    np,
    pnl_here,
    prem_up,
    premium,
):
    def usd(v):
        if np.isinf(v):
            return "unlimited"
        v = v * CONTRACT
        return f"{'-' if v < 0 else ''}${abs(v):,.0f}"

    be_txt = ", ".join(f"{b:.4f}" for b in breakevens) or "none"
    be_up_txt = ", ".join(f"{b:.4f}" for b in be_up) or "none"
    mo.vstack([
        mo.ui.table(leg_rows, selection=None, label="Legs at entry"),
        mo.md(f"""
    | Quantity at expiry | Value |
    |---|---|
    | Net premium | {premium:+.5f} USD/EUR = {usd(abs(premium))} per contract {'paid' if premium > 0 else 'received'} |
    | Max profit | {usd(max_profit)} |
    | Max loss | {usd(max_loss)} |
    | Breakevens (USD/EUR) | {be_txt} |
    | Mark-to-market P&L now | {usd(pnl_here / CONTRACT)} |

    **Why the breakevens sit where they do.** At expiry the P&L is the payoff minus the net
    premium, so a breakeven is the futures price where the payoff equals the premium. On a
    segment where the payoff has slope +1 or -1, raising the premium by x moves the
    breakeven by x away from the strike. With 1 vol point more IV at entry the net premium
    would be {prem_up:+.5f} instead of {premium:+.5f} (a change of
    {prem_up - premium:+.5f} USD/EUR) and the breakevens would move to {be_up_txt}.
    Strikes move breakevens one for one; time and vol move them only through the premium.
    """),
    ])
    return


@app.cell(hide_code=True)
def _(CONTRACT, mo, np, price):
    # The ATM straddle rule of thumb, computed rather than asserted.
    _F, _s, _T = 1.08, 0.07, 30 / 365.25
    _straddle = float(price(_F, _F, _T, _s, 1) + price(_F, _F, _T, _s, -1))
    _approx = np.sqrt(2 / np.pi) * _F * _s * np.sqrt(_T)
    assert abs(_straddle / _approx - 1) < 0.01
    mo.md(f"""
    ## Worked example: the 30-day ATM straddle

    A 30-day ATM straddle on F = 1.0800 with IV 7% costs {_straddle:.5f} USD/EUR
    (${_straddle * CONTRACT:,.0f} per contract). For an ATM straddle
    $C + P \\approx \\sqrt{{2/\\pi}}\\,F\\sigma\\sqrt{{T}} = 0.798 \\times 1.08 \\times 0.07
    \\times \\sqrt{{30/365.25}} = {_approx:.5f}$, so the breakevens are about
    1.0800 ± {_straddle:.4f}, a move of {100 * _straddle / _F:.2f}% in 30 days. The
    expected absolute move under a normal approximation is also $\\sqrt{{2/\\pi}}F\\sigma\\sqrt{{T}}$:
    the buyer breaks even on average only if realised volatility equals implied volatility.
    That is the link to the volatility risk premium in notebook 3.
    """)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## The eight questions

    **1. Mechanism.** An option buys convexity. Its price is the expected payoff under a
    lognormal futures distribution with volatility σ. Structures combine strikes to trade
    direction (spreads, risk reversal), size of move (straddle, strangle) or a range
    (butterfly).

    **2. Prior belief.** Before looking: longer expiry and higher IV make options dearer, so
    long-premium breakevens widen; spreads cap both profit and loss; short straddles have
    capped profit and open-ended loss.

    **3. Change the assumptions.** Raise IV at entry: the straddle premium rises about in
    proportion and its breakevens move outward. Shorten days remaining toward 0: the dashed
    curve collapses onto the expiry kink. Move IV now away from IV at entry with F unchanged:
    the P&L moves by roughly vega times the change.

    **4. Why it changes.** Premium is close to linear in σ√T near the money
    (ATM call ≈ 0.4 F σ √T). Breakevens are strikes ± net premium on slope-1 segments. Before
    expiry the value is a smooth function of F; its curvature (gamma) is what makes the dashed
    line bend above the kinked expiry line for long-premium structures.

    **5. Historical evidence.** None in this notebook. It is a pricing tool. The repository's
    empirical panel is ATM only and settlement-based; see notebook 3.

    **6. Limitations.** Flat volatility (no smile, see notebook 2). r = 0. European exercise;
    pre-2017 CME FX options were American-style. No bid-ask, fees or margin. Expiry payoff
    assumes cash-like settlement into the futures price.

    **7. Belief update.** The breakeven of any long-premium position is set by the premium,
    which is set by IV. Whether buying or selling pays depends on realised versus implied
    volatility, not on the shape of the payoff diagram.

    **8. Next.** Price the same structures with a smile (notebook 2), then use the all-strike
    data being restored to check whether 25-delta strangles and risk reversals on 6E were
    rich or cheap historically.

    /// admonition | Interview defence
    **Q: Why Black-76 rather than Black-Scholes?** The underlying is a futures price, which
    has zero drift under the pricing measure; Black-76 is Black-Scholes with F in place of
    S·e^{(r-q)T}.

    **Q: Breakevens of a long 1.06/1.10 strangle?** 1.06 minus premium and 1.10 plus premium.
    With the defaults the premium is shown in the table above.

    **Q: Why is the short straddle's max loss unlimited but a short strangle's put side
    bounded?** The futures price cannot fall below 0, so put losses stop at K; call losses
    grow without bound.

    **Q: Why does a butterfly's mark-to-market sit far below its expiry peak?** The peak is
    only earned if F lands at the middle strike at expiry; before then the value averages the
    tent over the distribution of F.

    **Q: What does a risk reversal trade?** Direction plus skew: long the call, short the put,
    so its cost is driven by the difference between call and put implied vols.
    ///
    """)
    return


if __name__ == "__main__":
    app.run()
