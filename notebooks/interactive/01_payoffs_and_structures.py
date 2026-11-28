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
    STEP = 0.0025  # strike grid, USD per EUR
    return CONTRACT, STEP, mo, np, plt, price


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # 1. Option payoffs on a currency future

    /// attention | HYPOTHETICAL
    Illustrative 6E-like numbers (EUR/USD futures at 1.08, implied vol 7%, EUR 125,000 per
    contract), priced with the repository's Black-76 function (`fxvrp/black76.py`, r = 0).
    Not market data.
    ///

    **One question: where does this position make or lose money, and what moves those points?**
    Pick a structure, move a strike, let time pass. The sentence under the chart says what
    changed and why.
    """)
    return


@app.cell
def _(mo):
    STRUCTURES = {
        "call": "a bet on a rise, loss capped at the premium",
        "put": "a bet on a fall, loss capped at the premium",
        "straddle": "a bet on a large move either way (call + put, same strike)",
        "strangle": "a cheaper bet on a large move (put below, call above)",
        "call spread": "a capped bet on a rise (buy the lower call, sell the upper)",
        "put spread": "a capped bet on a fall (buy the upper put, sell the lower)",
        "butterfly": "a bet that F ends near the middle strike",
        "risk reversal": "direction plus skew (buy the upper call, sell the lower put)",
    }
    TWO_STRIKES = {"strangle", "call spread", "put spread", "butterfly", "risk reversal"}
    get_k, set_k = mo.state({"k": 1.08, "lo": 1.06, "hi": 1.10})
    get_prev, set_prev = mo.state(None)
    return STRUCTURES, TWO_STRIKES, get_k, get_prev, set_k, set_prev


@app.cell
def _(STRUCTURES, mo):
    structure = mo.ui.dropdown(list(STRUCTURES), value="straddle", label="Structure")
    side = mo.ui.radio(["long", "short"], value="long", label="", inline=True)
    days_left = mo.ui.slider(0, 30, value=15, label="Days left to expiry", show_value=True,
                             debounce=True)
    iv0 = mo.ui.slider(2.0, 20.0, step=0.5, value=7.0, label="Implied vol at entry (%)",
                       show_value=True, debounce=True)
    iv_shift = mo.ui.slider(-4.0, 4.0, step=0.5, value=0.0,
                            label="IV change since entry (vol pts)", show_value=True,
                            debounce=True)
    f0 = mo.ui.slider(1.04, 1.12, step=0.0025, value=1.08, label="Futures at entry F0",
                      show_value=True, debounce=True)
    return days_left, f0, iv0, iv_shift, side, structure


@app.cell
def _(STEP, TWO_STRIKES, get_k, mo, set_k, structure):
    # Strikes live in mo.state, so changing any other control (or the structure) keeps them.
    _k = get_k()
    if structure.value in TWO_STRIKES:
        k_lo = mo.ui.slider(1.00, 1.16, step=STEP, value=_k["lo"], label="Lower strike",
                            show_value=True, debounce=True,
                            on_change=lambda v: set_k(lambda s: {**s, "lo": v}))
        k_hi = mo.ui.slider(1.00, 1.16, step=STEP, value=_k["hi"], label="Upper strike",
                            show_value=True, debounce=True,
                            on_change=lambda v: set_k(lambda s: {**s, "hi": v}))
        strike_ui = mo.hstack([k_lo, k_hi], justify="start", gap=2)
    else:
        strike_ui = mo.ui.slider(1.00, 1.16, step=STEP, value=_k["k"], label="Strike",
                                 show_value=True, debounce=True,
                                 on_change=lambda v: set_k(lambda s: {**s, "k": v}))
    return (strike_ui,)


@app.cell
def _(days_left, f0, iv0, iv_shift, mo, side, strike_ui, structure):
    mo.vstack([
        mo.hstack([structure, side, strike_ui], justify="start", gap=2, align="center"),
        mo.hstack([days_left], justify="start"),
        mo.accordion({"More controls: implied vol, IV change, entry price": mo.vstack(
            [iv0, iv_shift, f0,
             mo.md("Entry is always 30 days before expiry. *IV change since entry* moves "
                   "only the dashed line (the position's value today), not the expiry line.")])}),
    ])
    return


@app.cell
def _(np, price):
    def legs_for(name, k, lo, hi, sign):
        """Legs as (cp, strike, quantity). cp = +1 call, -1 put."""
        lo, hi = min(lo, hi), max(lo, hi)
        if hi - lo < 1e-9:
            hi = lo + 0.005
        mid = round(0.5 * (lo + hi), 6)
        table = {
            "call": [(1, k, 1)],
            "put": [(-1, k, 1)],
            "straddle": [(1, k, 1), (-1, k, 1)],
            "strangle": [(-1, lo, 1), (1, hi, 1)],
            "call spread": [(1, lo, 1), (1, hi, -1)],
            "put spread": [(-1, hi, 1), (-1, lo, -1)],
            "butterfly": [(1, lo, 1), (1, mid, -2), (1, hi, 1)],
            "risk reversal": [(1, hi, 1), (-1, lo, -1)],
        }
        return [(cp, kk, sign * q) for cp, kk, q in table[name]]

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
    days_left,
    expiry_profile,
    f0,
    get_k,
    iv0,
    iv_shift,
    legs_for,
    np,
    side,
    structure,
    value,
):
    DAYS0 = 30
    _k = get_k()
    sign = 1 if side.value == "long" else -1
    legs = legs_for(structure.value, _k["k"], _k["lo"], _k["hi"], sign)
    tau0 = DAYS0 / 365.25
    tau_now = days_left.value / 365.25
    sig0 = iv0.value / 100
    sig_now = max(sig0 + iv_shift.value / 100, 0.005)
    premium = float(value(legs, f0.value, tau0, sig0))  # USD/EUR, paid (+) or received (-)
    max_profit, max_loss, breakevens = expiry_profile(legs, premium)
    mtm_f0 = float(value(legs, f0.value, tau_now, sig_now) - premium) * CONTRACT
    state_now = {
        "structure": structure.value, "side": side.value,
        "strikes": tuple(sorted({k for _, k, _ in legs})), "days_left": days_left.value,
        "iv0": iv0.value, "iv_shift": iv_shift.value, "f0": f0.value,
        "premium": premium * CONTRACT, "breakevens": breakevens,
        "max_profit": max_profit * CONTRACT, "max_loss": max_loss * CONTRACT, "mtm_f0": mtm_f0,
    }
    # x range: the strikes and about +-3 standard deviations of F over 30 days
    _sd = f0.value * sig0 * np.sqrt(tau0)
    _ks = [k for _, k, _ in legs]
    x_lo = min(min(_ks) - 0.015, f0.value - 3 * _sd)
    x_hi = max(max(_ks) + 0.015, f0.value + 3 * _sd)
    grid = np.linspace(x_lo, x_hi, 801)
    return grid, legs, premium, sig_now, state_now, tau_now


@app.cell
def _(STRUCTURES, get_prev, np, set_prev, state_now):
    def usd(v):
        if np.isinf(v):
            return "unlimited"
        return f"{'-' if v < 0 else ''}${abs(v):,.0f}"

    def chg(v):
        return f"{'+' if v >= 0 else '−'}${abs(v):,.0f}"

    def bes_txt(b):
        return " and ".join(f"{x:.4f}" for x in b) or "none"

    def explain(old, new):
        """One sentence: which input changed and what it did, with the mechanism."""
        d_prem = new["premium"] - old["premium"]
        be = (f"breakevens {bes_txt(old['breakevens'])} → {bes_txt(new['breakevens'])}"
              if old["breakevens"] != new["breakevens"] else "breakevens unchanged")
        if new["structure"] != old["structure"]:
            return (f"Switched to a {new['side']} {new['structure']}: "
                    f"{STRUCTURES[new['structure']]}. The strikes you set are kept.")
        if new["side"] != old["side"]:
            return ("Flipped long/short: every P&L number changes sign. The long side pays "
                    "the premium and owns the convexity; the short side is paid the premium "
                    "and owes it.")
        if new["strikes"] != old["strikes"]:
            return (f"Strikes {', '.join(f'{k:.4f}' for k in old['strikes'])} → "
                    f"{', '.join(f'{k:.4f}' for k in new['strikes'])}: the kinks move with "
                    f"the strikes and the premium changed by {chg(d_prem)}; {be}.")
        if new["iv0"] != old["iv0"] or new["f0"] != old["f0"]:
            what = (f"Implied vol at entry {old['iv0']:.1f}% → {new['iv0']:.1f}%"
                    if new["iv0"] != old["iv0"] else
                    f"Entry futures price {old['f0']:.4f} → {new['f0']:.4f}")
            return (f"{what}: the premium changed by {chg(d_prem)} per contract. "
                    f"On a slope-1 segment a breakeven sits at strike ± premium, so it moves "
                    f"by the premium change ({abs(d_prem) / 125_000:.4f} USD/EUR); {be}.")
        if new["days_left"] != old["days_left"]:
            d = new["mtm_f0"] - old["mtm_f0"]
            return (f"Days left {old['days_left']} → {new['days_left']}: the dashed line "
                    f"moved {'toward' if new['days_left'] < old['days_left'] else 'away from'} "
                    f"the expiry line. With F unchanged at entry the position's value "
                    f"changed by {chg(d)} (time decay, theta). Expiry numbers do not move: "
                    "they depend only on the premium paid at entry.")
        if new["iv_shift"] != old["iv_shift"]:
            d = new["mtm_f0"] - old["mtm_f0"]
            return (f"IV change since entry {old['iv_shift']:+.1f} → {new['iv_shift']:+.1f} "
                    f"vol pts: only the dashed line moves. At F = entry price the value "
                    f"changed by {chg(d)} (vega). The expiry line is fixed by the premium "
                    "already paid.")
        return None

    _prev = get_prev()
    change_txt = explain(_prev, state_now) if _prev is not None else None
    if change_txt is None:
        change_txt = (f"A {state_now['side']} {state_now['structure']} is "
                      f"{STRUCTURES[state_now['structure']]}. Move a strike or let time "
                      "pass and this sentence explains the change.")
    set_prev(state_now)
    return bes_txt, change_txt, usd


@app.cell
def _(
    CONTRACT,
    bes_txt,
    change_txt,
    f0,
    grid,
    legs,
    mo,
    np,
    plt,
    premium,
    sig_now,
    state_now,
    tau_now,
    usd,
    value,
):
    pnl_exp = (value(legs, grid, 0, 0) - premium) * CONTRACT
    pnl_mtm = (value(legs, grid, tau_now, sig_now) - premium) * CONTRACT
    _mp, _ml = state_now["max_profit"], state_now["max_loss"]

    fig, ax = plt.subplots(figsize=(9.5, 4.8))
    ax.axhline(0, color="#555", lw=0.8)
    ax.fill_between(grid, pnl_exp, 0, where=pnl_exp > 0, color="#2a9d8f", alpha=0.15)
    ax.fill_between(grid, pnl_exp, 0, where=pnl_exp < 0, color="#e76f51", alpha=0.15)
    ax.plot(grid, pnl_exp, color="#1d3557", lw=2.4, label="P&L at expiry")
    if tau_now > 0:
        ax.plot(grid, pnl_mtm, color="#e63946", lw=1.8, ls="--",
                label=f"P&L today, {state_now['days_left']} days left")
    _lab = {}
    for _cp, _k, _q in legs:
        _lab.setdefault(_k, []).append(f"{'+' if _q > 0 else '−'}{abs(_q)} {'call' if _cp == 1 else 'put'}")
    _y = np.r_[pnl_exp, pnl_mtm] if tau_now > 0 else pnl_exp
    _lo, _hi = max(_y.min(), -15000), min(_y.max(), 15000)
    _pad = 0.18 * (_hi - _lo)
    ax.set_ylim(min(_lo, 0) - _pad, max(_hi, 0) + _pad)
    ax.set_xlim(grid[0], grid[-1])
    _ylo, _yhi = ax.get_ylim()
    ax.axvline(f0.value, color="#999", lw=0.8, ls=":")
    ax.text(f0.value, _yhi, "F at entry ", fontsize=8, color="#777", va="top", ha="right")
    for _k, _ls in _lab.items():
        ax.annotate(", ".join(_ls) + f"\nK = {_k:.4f}", (_k, 0), xytext=(0, -34),
                    textcoords="offset points", ha="center", fontsize=8, color="#555",
                    arrowprops=dict(arrowstyle="-", color="#bbb"))
    _box = dict(fc="white", ec="none", alpha=0.85, pad=1.5)
    for _v, _name, _c, _va in ((_mp, "max profit", "#2a9d8f", "top"),
                               (_ml, "max loss", "#e63946", "bottom")):
        if np.isfinite(_v) and _ylo < _v < _yhi:
            ax.axhline(_v, color=_c, lw=1, ls=(0, (4, 3)))
            ax.text(grid[0], _v, f" {_name} {usd(_v)}", ha="left", va=_va, fontsize=9,
                    color=_c)
        else:
            _txt = f"{_name}: {'unlimited' if np.isinf(_v) else usd(_v) + ' (off chart)'}"
            ax.text(0.01, 0.97 if _name == "max profit" else 0.03, _txt,
                    transform=ax.transAxes, ha="left",
                    va="top" if _name == "max profit" else "bottom", fontsize=9, color=_c)
    for _b in state_now["breakevens"]:
        if grid[0] <= _b <= grid[-1]:
            ax.plot(_b, 0, "o", color="black", ms=6, zorder=5)
            ax.annotate(f"breakeven\n{_b:.4f}", (_b, 0), textcoords="offset points",
                        xytext=(0, 12), ha="center", fontsize=8.5, bbox=_box)
    ax.set_xlabel("futures price F at expiry (USD per EUR)")
    ax.set_ylabel("P&L (USD per contract)")
    _pr = state_now["premium"]
    ax.set_title(f"{state_now['side'].capitalize()} {state_now['structure']}: premium "
                 f"{usd(abs(_pr))} {'paid' if _pr > 0 else 'received'} per contract "
                 "(HYPOTHETICAL)", fontsize=10.5)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.legend(fontsize=8.5, loc="upper right", frameon=False)
    ax.grid(alpha=0.25)
    fig.tight_layout()

    _line = (f"**Premium** {usd(abs(_pr))} {'paid' if _pr > 0 else 'received'} · "
             f"**max profit** {usd(_mp)} · **max loss** {usd(_ml)} · "
             f"**breakevens** {bes_txt(state_now['breakevens'])}")
    mo.vstack([fig, mo.md(_line.replace("$", r"\$")),
               mo.callout(mo.md(f"**What changed:** {change_txt}".replace("$", r"\$")),
                          kind="info")])
    return


@app.cell(hide_code=True)
def _(CONTRACT, legs, mo, price, state_now):
    _tau0 = 30 / 365.25
    _rows = "\n".join(
        f"| {'+' if q > 0 else '−'}{abs(q)} {'call' if cp == 1 else 'put'} | {k:.4f} | "
        f"{float(price(state_now['f0'], k, _tau0, state_now['iv0'] / 100, cp)):.5f} | "
        f"{float(price(state_now['f0'], k, _tau0, state_now['iv0'] / 100, cp)) * q * CONTRACT:+,.0f} |"
        for cp, k, q in legs)
    mo.accordion({
        "Legs and their Black-76 prices at entry": mo.md(f"""
    | leg | strike | price (USD per EUR) | cash flow, USD per contract (+ paid) |
    |---|---|---|---|
    {_rows}

    The premium in the chart title is the sum of the last column.
    """),
        "The pricing formula": mo.md(r"""
    An option on a futures contract pays $\max(F_T-K,0)$ (call) or $\max(K-F_T,0)$ (put) in
    USD per EUR; times 125,000 for USD per contract. Black-76 with r = 0:

    $$C = F\,N(d_1) - K\,N(d_2),\quad P = K\,N(-d_2) - F\,N(-d_1),\quad
    d_{1,2} = \frac{\ln(F/K) \pm \tfrac12\sigma^2 T}{\sigma\sqrt{T}}.$$

    The expiry line is piecewise linear with kinks at the strikes. A breakeven is where the
    payoff equals the premium, so on a slope ±1 segment it sits at strike ± premium.
    """),
    })
    return


@app.cell(hide_code=True)
def _(CONTRACT, mo, np, price):
    # The ATM straddle rule of thumb, computed rather than asserted.
    _F, _s, _T = 1.08, 0.07, 30 / 365.25
    _straddle = float(price(_F, _F, _T, _s, 1) + price(_F, _F, _T, _s, -1))
    _approx = np.sqrt(2 / np.pi) * _F * _s * np.sqrt(_T)
    _up = float(price(_F, _F, _T, _s + 0.01, 1) + price(_F, _F, _T, _s + 0.01, -1))
    assert abs(_straddle / _approx - 1) < 0.01
    mo.md(f"""
    ## Worked example: the 30-day ATM straddle (the defaults above)

    A 30-day straddle struck at F = 1.0800 with IV 7% costs {_straddle:.5f} USD per EUR
    (${_straddle * CONTRACT:,.0f} per contract). Rule of thumb:
    $C + P \\approx \\sqrt{{2/\\pi}}\\,F\\sigma\\sqrt{{T}} = 0.798 \\times 1.08 \\times 0.07
    \\times \\sqrt{{30/365.25}} = {_approx:.5f}$. The breakevens are 1.0800 ± {_straddle:.4f}, a
    move of {100 * _straddle / _F:.2f}% in 30 days.

    **Predict, then check.** Open *More controls* and raise implied vol from 7% to 8%. The
    premium becomes {_up:.5f} (${_up * CONTRACT:,.0f}), so each breakeven moves out by
    {_up - _straddle:.4f}. The expected absolute move under the same normal approximation is
    also $\\sqrt{{2/\\pi}}F\\sigma\\sqrt{{T}}$: the straddle buyer breaks even on average only if
    realised volatility equals implied volatility. That is the link to the volatility risk
    premium in notebook 3.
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
    proportion and its breakevens move outward. Move days left toward 0: the dashed
    curve collapses onto the expiry kink. Change IV since entry: only the dashed line moves,
    by roughly vega times the change.

    **4. Why it changes.** Premium is close to linear in σ√T near the money
    (ATM call ≈ 0.4 F σ √T). Breakevens are strikes ± net premium on slope-1 segments. Before
    expiry the value is a smooth function of F; its curvature (gamma) is what makes the dashed
    line bend above the kinked expiry line for long-premium structures.

    **5. Historical evidence.** None in this notebook. It is a pricing tool. For the measured
    premium see notebook 3; for real smiles see notebook 4.

    **6. Limitations.** Flat volatility (no smile, see notebook 2). r = 0. European exercise;
    pre-2017 CME FX options were American-style. No bid-ask, fees or margin. Expiry payoff
    assumes cash-like settlement into the futures price.

    **7. Belief update.** The breakeven of any long-premium position is set by the premium,
    which is set by IV. Whether buying or selling pays depends on realised versus implied
    volatility, not on the shape of the payoff diagram.

    **8. Next.** Price the same structures with a smile (notebook 2), then use the strike-level
    smiles in notebook 4 to check whether 25-delta strangles and risk reversals were rich or
    cheap historically.

    /// admonition | Interview defence
    **Q: Why Black-76 rather than Black-Scholes?** The underlying is a futures price, which
    has zero drift under the pricing measure; Black-76 is Black-Scholes with F in place of
    $S e^{(r-q)T}$.

    **Q: Breakevens of a long 1.06/1.10 strangle?** 1.06 minus the premium and 1.10 plus the
    premium. Pick *strangle* above to read them off the chart.

    **Q: Why is a short call's loss unlimited but a short put's bounded?** The futures price
    cannot fall below 0, so put losses stop at K; call losses grow without bound.

    **Q: Why does a butterfly's value today sit far below its expiry peak?** The peak is
    only earned if F lands at the middle strike at expiry; before then the value averages the
    tent over the distribution of F.

    **Q: What does a risk reversal trade?** Direction plus skew: long the call, short the put,
    so its cost is driven by the difference between call and put implied vols.
    ///
    """)
    return


if __name__ == "__main__":
    app.run()
