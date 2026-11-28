# /// script
# requires-python = ">=3.10"
# dependencies = ["marimo>=0.26", "numpy", "scipy", "matplotlib", "wigglystuff==0.6.2"]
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
    from matplotlib.colors import LogNorm
    from scipy.interpolate import PchipInterpolator
    from scipy.stats import norm

    ROOT = mo.notebook_dir().parents[1]
    sys.path.insert(0, str(ROOT))
    from fxvrp.black76 import greeks, price

    CONTRACT = 125_000  # EUR per 6E contract
    return CONTRACT, LogNorm, PchipInterpolator, greeks, mo, norm, np, plt, price


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # 2. Greeks lab: delta, gamma, theta, vega on a currency future

    /// attention | HYPOTHETICAL
    Illustrative 6E-like values (F near 1.08 USD per EUR, IV near 7%, EUR 125,000 per
    contract), priced with `fxvrp/black76.py` (r = 0). Not market data.
    ///

    **One question: where is an option most sensitive, and why does gamma pay for theta?**
    Drag the white dot on the gamma map (x = futures price, y = days to expiry). The four
    panels on the right show the greeks along F at the dot's expiry (red dashed) and at 7, 30
    and 90 days. Units, per contract: delta in futures contracts; gamma in delta per 1 cent
    move in F; theta in USD per calendar day; vega in USD per vol point.
    """)
    return


@app.cell
def _(mo):
    opt = mo.ui.dropdown(["call", "put", "straddle"], value="straddle", label="Position (long)")
    strike = mo.ui.slider(1.04, 1.12, step=0.005, value=1.08, label="Strike K", show_value=True)
    vol = mo.ui.slider(2.0, 20.0, step=0.5, value=7.0, label="IV (%)", show_value=True)
    mo.hstack([opt, strike, vol], justify="start", gap=2)
    return opt, strike, vol


@app.cell
def _(greeks):
    def book_of(position):
        legs = {"call": [1], "put": [-1], "straddle": [1, -1]}[position]

        def book(F, K, tau, s):
            """Greeks of the long position, summed over legs (scalar or array)."""
            out = {k: 0.0 for k in ("delta", "gamma", "vega", "theta")}
            for cp in legs:
                g = greeks(F, K, tau, s, cp)
                out = {k: out[k] + g[k] for k in out}
            return out

        return book

    def per_contract(g, contract):
        return {"delta": g["delta"],
                "gamma": g["gamma"] * 0.01,
                "theta": g["theta"] / 365.25 * contract,
                "vega": g["vega"] / 100 * contract}

    return book_of, per_contract


@app.cell
def _(CONTRACT, LogNorm, book_of, mo, np, per_contract):
    # The gamma map is the drag pad. It is built once; the cell below updates map_params
    # and calls redraw(), so changing K, IV or the position never resets the dot.
    from wigglystuff import ChartPuck

    map_params = {"position": "straddle", "K": 1.08, "sig": 0.07}

    def draw_map(ax, w):
        Fs = np.linspace(1.02, 1.14, 121)
        dd = np.linspace(1, 120, 120)
        FF, DD = np.meshgrid(Fs, dd)
        book = book_of(map_params["position"])
        GG = per_contract(book(FF, map_params["K"], DD / 365.25, map_params["sig"]),
                          CONTRACT)["gamma"]
        ax.pcolormesh(FF, DD, GG, cmap="viridis", shading="auto",
                      norm=LogNorm(vmin=max(GG.max() * 1e-3, 1e-4), vmax=GG.max()))
        cs = ax.contour(FF, DD, GG, levels=[0.05, 0.1, 0.2, 0.4, 0.8], colors="white",
                        linewidths=0.6)
        ax.clabel(cs, fontsize=7, fmt="%.2f")
        ax.axvline(map_params["K"], color="white", lw=0.6, ls=":")
        ax.set_xlabel("futures price F (USD per EUR)")
        ax.set_ylabel("days to expiry")
        ax.set_title("Gamma map: drag the dot\n(contours: delta per 1 cent move)", fontsize=9)

    pad_widget = ChartPuck.from_callback(draw_fn=draw_map, x_bounds=(1.02, 1.14),
                                         y_bounds=(1.0, 120.0), figsize=(4.6, 4.6),
                                         x=1.08, y=30.0, puck_color="#ffffff", throttle=80)

    def _snap(change):
        x = [round(round(v / 0.0025) * 0.0025, 4) for v in pad_widget.x]
        y = [float(round(v)) for v in pad_widget.y]
        if x != list(pad_widget.x) or y != list(pad_widget.y):
            pad_widget.x, pad_widget.y = x, y

    pad_widget.observe(_snap, names=["x", "y"])
    pad = mo.ui.anywidget(pad_widget)
    return map_params, pad, pad_widget


@app.cell
def _(map_params, opt, pad_widget, strike, vol):
    map_params.update(position=opt.value, K=strike.value, sig=vol.value / 100)
    pad_widget.redraw()
    return


@app.cell
def _(CONTRACT, book_of, np, opt, pad, per_contract, strike, vol):
    book = book_of(opt.value)
    F_pt = float(pad.value["x"][0])
    days_pt = float(pad.value["y"][0])
    K = strike.value
    sig = vol.value / 100
    tau_pt = days_pt / 365.25
    g_raw = book(F_pt, K, tau_pt, sig)
    g_pt = per_contract(g_raw, CONTRACT)
    # theta-gamma identity at r = 0, per year: theta = -0.5 * gamma * F^2 * sigma^2
    theta_from_gamma = -0.5 * g_raw["gamma"] * F_pt**2 * sig**2
    assert np.isclose(g_raw["theta"], theta_from_gamma, rtol=1e-10)
    return F_pt, K, book, days_pt, g_pt, g_raw, sig, theta_from_gamma


@app.cell
def _(CONTRACT, F_pt, K, book, days_pt, mo, np, opt, pad, per_contract, plt, sig):
    Fs = np.linspace(1.02, 1.14, 241)
    fig, axs = plt.subplots(2, 2, figsize=(7.4, 5.4), sharex=True)
    panels = [("delta", "delta (futures per option)"), ("gamma", "gamma (delta per 1 cent)"),
              ("theta", "theta (USD per day)"), ("vega", "vega (USD per vol point)")]
    for (key, lab), ax in zip(panels, axs.flat):
        for d, c in ((90, "#a8dadc"), (30, "#457b9d"), (7, "#1d3557")):
            ax.plot(Fs, per_contract(book(Fs, K, d / 365.25, sig), CONTRACT)[key],
                    color=c, lw=1.4, label=f"{d} days")
        ax.plot(Fs, per_contract(book(Fs, K, days_pt / 365.25, sig), CONTRACT)[key],
                color="#e63946", lw=2, ls="--", label=f"{days_pt:.0f} days (dot)")
        _v = per_contract(book(F_pt, K, days_pt / 365.25, sig), CONTRACT)[key]
        ax.plot(F_pt, _v, "o", color="#e63946", ms=7)
        ax.annotate(f"{_v:,.2f}" if key in ("delta", "gamma") else f"{_v:,.0f}", (F_pt, _v),
                    xytext=(6, 6), textcoords="offset points", fontsize=8, color="#e63946")
        ax.axvline(K, color="#999", lw=0.7, ls=":")
        ax.set_title(lab, fontsize=9.5)
        ax.grid(alpha=0.25)
    for ax in axs[1]:
        ax.set_xlabel("F (USD per EUR)")
    axs[0, 0].legend(fontsize=7.5, frameon=False)
    fig.suptitle(f"Long {opt.value}, K = {K:.3f}, IV = {100 * sig:.1f}% (HYPOTHETICAL)",
                 fontsize=10)
    fig.tight_layout()
    mo.hstack([pad, fig], justify="start", gap=1, align="start")
    return


@app.cell(hide_code=True)
def _(CONTRACT, F_pt, K, days_pt, g_pt, g_raw, mo, np, sig, theta_from_gamma):
    _atm_vega_30 = 1.08 * np.sqrt(30 / 365.25) / np.sqrt(2 * np.pi) / 100 * CONTRACT
    _atm_vega_120 = 1.08 * np.sqrt(120 / 365.25) / np.sqrt(2 * np.pi) / 100 * CONTRACT
    _g30 = 1 / (1.08 * sig * np.sqrt(2 * np.pi * 30 / 365.25)) * 0.01
    _g1 = 1 / (1.08 * sig * np.sqrt(2 * np.pi * 1 / 365.25)) * 0.01
    mo.md(f"""
    ### At the dot: F = {F_pt:.4f}, {days_pt:.0f} days, K = {K:.3f}, IV = {100 * sig:.1f}%

    | delta | gamma (per 1 cent) | theta (USD/day) | vega (USD/vol pt) |
    |---|---|---|---|
    | {g_pt['delta']:+.3f} | {g_pt['gamma']:.3f} | {g_pt['theta']:,.1f} | {g_pt['vega']:,.1f} |

    **Gamma pays for theta.** With r = 0 Black-76 gives
    $\\Theta = -\\tfrac12\\,\\Gamma F^2 \\sigma^2$ exactly (per year). At the dot:
    -0.5 × {g_raw['gamma']:.3f} × {F_pt:.4f}² × {sig:.3f}² = {theta_from_gamma:.5f} USD/EUR per year
    = {theta_from_gamma / 365.25 * CONTRACT:,.1f} USD per day per contract, which matches the
    theta column (checked by an assert in the code). A long option holder loses theta every day
    and earns $\\tfrac12\\Gamma(\\Delta F)^2$ from moves; the two balance when the realised
    variance of F equals $\\sigma^2$. That is the whole volatility risk premium trade in one line.

    **Vega grows with √T.** $\\mathcal V = F\\,\\varphi(d_1)\\sqrt T$. At the money
    $\\varphi(d_1)\\approx 1/\\sqrt{{2\\pi}}$, so ATM call vega ≈ 0.4 F √T: ${_atm_vega_30:,.0f}
    per vol point at 30 days and ${_atm_vega_120:,.0f} at 120 days (4 times the time, 2 times the vega).

    **ATM gamma explodes near expiry.** $\\Gamma_{{ATM}}\\approx 1/(F\\sigma\\sqrt{{2\\pi T}})$.
    For a call at IV {100 * sig:.1f}%: {_g30:.2f} delta per cent at 30 days, {_g1:.2f} at 1 day
    (√30 ≈ 5.5 times larger). Away from the strike gamma goes to zero instead: the
    distribution of F_T collapses onto today's F, so the option is either surely in or surely
    out. The gamma map shows this as a bright spike at K for small days.
    """)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Smile: what a skewed or curved IV does to strangles and risk reversals

    /// attention | HYPOTHETICAL
    The smile is set by hand, not fitted to data. Real CME smiles are in notebook 4.
    ///

    FX desks quote three numbers per expiry: **ATM vol**, the 25-delta **risk reversal**
    RR = σ(25Δ call) − σ(25Δ put) and the 25-delta **butterfly**
    BF = ½[σ(25Δ call) + σ(25Δ put)] − σ(ATM). Move them and watch the left chart (IV by
    strike) and the right chart (the distribution of F at expiry that those prices imply).
    """)
    return


@app.cell
def _(mo):
    from wigglystuff import CurveEditor

    use_drawn = mo.ui.checkbox(False, label="use the drawn smile instead of the quotes")
    atm = mo.ui.slider(3.0, 15.0, step=0.25, value=7.0, label="ATM vol (%)", show_value=True)
    rr = mo.ui.slider(-3.0, 3.0, step=0.1, value=-0.6, label="25d risk reversal (vol pts)",
                      show_value=True)
    bf = mo.ui.slider(0.0, 2.0, step=0.05, value=0.25, label="25d butterfly (vol pts)",
                      show_value=True)
    sdays = mo.ui.slider(7, 180, value=30, label="Days to expiry", show_value=True)
    curve = mo.ui.anywidget(CurveEditor(
        points=[{"x": -3.0, "y": 9.4}, {"x": -1.5, "y": 7.9}, {"x": 0.0, "y": 7.0},
                {"x": 1.5, "y": 7.3}, {"x": 3.0, "y": 8.2}],
        curve="monotone_x", x_bounds=(-3.0, 3.0), y_bounds=(3.0, 15.0),
        width=420, height=240, show_axes=True))
    mo.vstack([
        mo.hstack([atm, rr, bf], justify="start", gap=2),
        mo.accordion({"Advanced: expiry, or draw your own smile": mo.vstack([
            sdays, use_drawn,
            mo.md("Drag the knots. x = standardised moneyness ln(K/F)/(σ√T), −3 to 3; "
                  "y = IV in %. ATM vol is read off the curve at x = 0. A steep wing is the "
                  "quickest way to make the implied density negative (an arbitrage)."),
            curve])}),
    ])
    return atm, bf, curve, rr, sdays, use_drawn


@app.cell
def _(PchipInterpolator, atm, bf, curve, norm, np, price, rr, sdays, use_drawn):
    F_s = 1.08
    tau_s = sdays.value / 365.25
    X25 = norm.ppf(0.75)  # 0.674, standardised moneyness of the 25-delta strikes
    if not use_drawn.value:
        s_atm = atm.value / 100

        def smile(x):
            u = norm.cdf(x) - 0.5
            return np.maximum(s_atm + 2 * rr.value / 100 * u + 16 * bf.value / 100 * u**2,
                              0.01)
    else:
        _pts = sorted(curve.value["points"], key=lambda p: p["x"])
        _f = PchipInterpolator([p["x"] for p in _pts], [p["y"] / 100 for p in _pts],
                               extrapolate=True)
        s_atm = float(_f(0.0))

        def smile(x):
            return np.maximum(_f(np.clip(x, -3.0, 3.0)), 0.01)

    def x_of(K):
        return np.log(K / F_s) / (s_atm * np.sqrt(tau_s))

    def iv_of(K):
        return smile(x_of(K))

    # 25-delta strikes placed with ATM vol (Black-76 call delta N(d1) = 0.25)
    _w = s_atm * np.sqrt(tau_s)
    k_c = F_s * np.exp(X25 * _w + 0.5 * _w**2)
    k_p = F_s * np.exp(-X25 * _w + 0.5 * _w**2)

    def struct(kind, vol_fn):
        c = price(F_s, k_c, tau_s, vol_fn(k_c), 1)
        p = price(F_s, k_p, tau_s, vol_fn(k_p), -1)
        return float(c + p) if kind == "strangle" else float(c - p)

    flat = lambda K: s_atm
    prices_s = {k: (struct(k, flat), struct(k, iv_of)) for k in ("strangle", "risk reversal")}

    # implied distribution from call prices: P(F_T < K) = 1 + dC/dK, density = its slope
    def cdf(K, vol_fn, h=1e-6):
        up, dn = K + h, K - h
        return 1 + (price(F_s, up, tau_s, vol_fn(up), 1)
                    - price(F_s, dn, tau_s, vol_fn(dn), 1)) / (2 * h)

    Kg = np.linspace(F_s * np.exp(-3 * _w), F_s * np.exp(3 * _w), 601)
    cdf_smile, cdf_flat = cdf(Kg, iv_of), cdf(Kg, flat)
    q_smile = np.gradient(cdf_smile, Kg)
    q_flat = np.gradient(cdf_flat, Kg)
    k_dn2, k_up2 = F_s * np.exp(-2 * _w), F_s * np.exp(2 * _w)
    tails = {"smile": (float(cdf(k_dn2, iv_of)), 1 - float(cdf(k_up2, iv_of))),
             "flat": (float(cdf(k_dn2, flat)), 1 - float(cdf(k_up2, flat)))}
    arbitrage = bool(q_smile.min() < 0 or cdf_smile.min() < 0 or cdf_smile.max() > 1)
    return (
        F_s,
        Kg,
        iv_of,
        k_c,
        k_p,
        arbitrage,
        k_dn2,
        k_up2,
        prices_s,
        q_flat,
        q_smile,
        s_atm,
        tails,
        tau_s,
    )


@app.cell
def _(F_s, Kg, iv_of, k_c, k_dn2, k_p, k_up2, plt, q_flat, q_smile, s_atm, tau_s):
    fig2, (a1, a2) = plt.subplots(1, 2, figsize=(12, 4.2))
    a1.plot(Kg, 100 * iv_of(Kg), color="#e63946", lw=2, label="smile")
    a1.axhline(100 * s_atm, color="#457b9d", ls="--", lw=1.4, label="flat ATM vol")
    for _k, _n in ((k_p, "25d put"), (F_s, "ATM"), (k_c, "25d call")):
        a1.axvline(_k, color="#999", lw=0.7, ls=":")
        a1.text(_k, 0.98, f"{_n} {_k:.4f} ", fontsize=8, rotation=90, ha="right",
                va="top", color="#555", transform=a1.get_xaxis_transform())
    a1.set_xlabel("strike K (USD per EUR)")
    a1.set_ylabel("implied vol (%)")
    a1.set_title("Implied volatility by strike", fontsize=10)
    a1.legend(fontsize=8, frameon=False, loc="upper right")
    a1.grid(alpha=0.25)
    a2.plot(Kg, q_flat, color="#457b9d", ls="--", lw=1.4, label="flat vol (lognormal)")
    a2.plot(Kg, q_smile, color="#e63946", lw=2, label="smile-implied")
    a2.fill_between(Kg, q_smile, 0, where=q_smile < 0, color="black", alpha=0.4,
                    label="negative density = arbitrage")
    for _k, _n in ((k_dn2, "-2 sd"), (k_up2, "+2 sd")):
        a2.axvline(_k, color="#999", lw=0.7, ls=":")
        a2.text(_k, 0, f" {_n}", fontsize=8, rotation=90, va="bottom", color="#555")
    a2.set_xlabel("futures price at expiry F_T (USD per EUR)")
    a2.set_ylabel("density")
    a2.set_title(f"Implied distribution of F_T, {tau_s * 365.25:.0f} days", fontsize=10)
    a2.legend(fontsize=8, frameon=False)
    a2.grid(alpha=0.25)
    fig2.suptitle("HYPOTHETICAL smile", fontsize=11)
    fig2.tight_layout()
    fig2
    return


@app.cell(hide_code=True)
def _(
    CONTRACT,
    arbitrage,
    k_c,
    k_p,
    mo,
    prices_s,
    tails,
):
    _st, _rr = prices_s["strangle"], prices_s["risk reversal"]
    mo.md(f"""
    | 25-delta structure (strikes {k_p:.4f} put / {k_c:.4f} call) | flat ATM vol | with smile | difference |
    |---|---|---|---|
    | long strangle (call + put), USD per contract | {_st[0] * CONTRACT:,.0f} | {_st[1] * CONTRACT:,.0f} | {(_st[1] - _st[0]) * CONTRACT:+,.0f} |
    | long risk reversal (call − put), USD per contract | {_rr[0] * CONTRACT:,.0f} | {_rr[1] * CONTRACT:,.0f} | {(_rr[1] - _rr[0]) * CONTRACT:+,.0f} |
    | probability of a fall beyond 2 sd (F_T below the -2 sd line) | {100 * tails['flat'][0]:.2f}% | {100 * tails['smile'][0]:.2f}% | {100 * (tails['smile'][0] - tails['flat'][0]):+.2f} pts |
    | probability of a rise beyond 2 sd | {100 * tails['flat'][1]:.2f}% | {100 * tails['smile'][1]:.2f}% | {100 * (tails['smile'][1] - tails['flat'][1]):+.2f} pts |

    Static arbitrage in the drawn smile: **{'YES: negative density or probability outside [0, 1]' if arbitrage else 'none detected'}**.

    **Reading it.** The butterfly lifts both wings, so the strangle costs more than under flat
    vol and the implied distribution puts more mass in both far tails (and more near the
    centre, less in between). The risk reversal tilts the smile: with RR < 0 the put wing is
    dearer than the call wing, the risk reversal costs less or becomes a credit, and the far
    left tail gets heavier than the far right. A seller of 25-delta strangles is paid the BF
    on top of ATM vol, which is compensation for the tails the density plot shows. Push RR
    and BF to extremes (for example RR = +3, BF = 2) and the density turns negative: not
    every smile you can draw is a valid price system.
    """)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.accordion({"How the smile is built from ATM, RR and BF": mo.md(r"""
    The smile is a quadratic in a delta-like coordinate $u=N(x)$, with standardised moneyness
    $x=\ln(K/F)/(\sigma_{ATM}\sqrt T)$, so the 25-delta strikes sit at $u=0.25$ and $0.75$
    (ignoring the small delta-to-strike convexity term) and the wings flatten out instead of
    growing without bound:

    $$\sigma(u)=\sigma_{ATM}+2\,RR\,(u-\tfrac12)+16\,BF\,(u-\tfrac12)^2 .$$

    At $u=0.75$ this gives $\sigma_{ATM}+RR/2+BF$, at $u=0.25$ it gives $\sigma_{ATM}-RR/2+BF$,
    as the quote definitions require. The implied distribution of F_T follows from call prices
    (Breeden-Litzenberger, r = 0): $P(F_T<K)=1+\partial C/\partial K$ and
    $q(K)=\partial^2C/\partial K^2$. A negative q, or a probability outside [0, 1], means the
    smile admits static arbitrage.
    """)})
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## The eight questions

    **1. Mechanism.** Greeks are the local sensitivities of the option value. For a hedged
    option the P&L over a short step is $\tfrac12\Gamma(\Delta F)^2+\Theta\,\Delta t+\mathcal V\,\Delta\sigma$:
    gamma earns from realised moves, theta pays for them, vega marks IV changes.

    **2. Prior belief.** Gamma and theta have opposite signs and peak at the money; vega peaks
    at the money and rises with expiry; short-dated ATM options are the most gamma-heavy.

    **3. Change the assumptions.** Drag the dot toward few days at the strike: gamma and theta
    blow up while vega shrinks. Raise IV: gamma falls (the distribution is wider) but theta
    rises, because theta scales with $\Gamma\sigma^2$ and $\Gamma\propto1/\sigma$, so theta $\propto\sigma$ at the money.
    Make RR negative: the risk reversal becomes cheap and the left tail fattens.

    **4. Why.** $\Gamma=\varphi(d_1)/(F\sigma\sqrt T)$, $\mathcal V=F\varphi(d_1)\sqrt T$ and
    $\Theta=-\tfrac12\Gamma F^2\sigma^2$ (r = 0). As $T\to0$ the density of F_T collapses to a spike, so
    curvature concentrates at K. The smile changes prices through the strike-specific σ and the
    implied density through $\partial^2C/\partial K^2$.

    **5. Historical evidence.** None in this notebook. Notebook 4 measures RR and BF from CME
    settlement smiles, 2010 to 2026.

    **6. Limitations.** Black-76 with r = 0; sticky-strike smile (the smile does not move when F
    moves); quadratic smile with approximate 25-delta strikes; no American exercise.
    Greeks in a smile world differ (smile-adjusted delta), which this lab ignores.

    **7. Belief update.** Short gamma is short realised variance; the sign of the hedged P&L
    is set by realised versus implied variance, weighted by gamma, which is largest near the
    strike and near expiry. A strangle seller is also short the wings that BF prices.

    **8. Next.** With the all-strike data, back out real 25-delta RR and BF per root and test
    whether BF (wing premium) is earned on top of the ATM premium in notebook 3.

    /// admonition | Interview defence
    **Q: Why does theta equal −½ΓF²σ²?** Under Black-76 with r = 0 the value solves
    $\partial_tV+\tfrac12\sigma^2F^2\partial_{FF}V=0$; there is no drift or carry term.

    **Q: Why is ATM gamma largest near expiry?** $\Gamma_{ATM}\approx1/(F\sigma\sqrt{2\pi T})$ grows as
    $1/\sqrt T$. Delta jumps from 0 to 1 over a shrinking range of F.

    **Q: Does higher IV raise or lower ATM gamma?** Lower. $\Gamma\propto1/\sigma$. Theta still rises.

    **Q: What does a negative 25-delta risk reversal mean for EUR/USD?** EUR puts trade at
    higher vol than EUR calls: the market pays more to protect against a fall in EUR.

    **Q: How would you detect an arbitrageable smile?** Negative $\partial^2C/\partial K^2$
    (butterfly arbitrage) or total variance falling with expiry (calendar arbitrage).
    ///
    """)
    return


if __name__ == "__main__":
    app.run()
