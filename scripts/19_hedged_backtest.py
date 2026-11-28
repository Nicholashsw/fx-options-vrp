#!/usr/bin/env python3
"""Step 19: delta-hedged short ATM straddles from settlements, with assumed costs.

Design and assumptions: docs/hedged_backtest.md (the plan was committed before this was run).
Inputs (derived from licensed data, outside git):
  $FX_SMILE_DIR/strikes/*.parquet, $FX_SMILE_DIR/smile_panel_v3.parquet   (step 18)
  $FX_VRP_WORK/clean_v3/vrp_v3/{daily_panel_step11/daily_vrp_panel_v3, vrp_panel_v3,
                                futures_settle_daily}.parquet             (steps 09-11)
Outputs:
  $FX_VRP_WORK/clean_v3/vrp_v3/hedged_step19/{trades,daily}.parquet      (per trade/day, not in git)
  results/hedged/*.csv                                                   (summaries, committable)
"""
import glob
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from fxvrp.config import out_dir, vrp_dir  # noqa: E402
from fxvrp.hedged import CONTRACT_SIZE, hedged_path, price_grid, summarize  # noqa: E402
from fxvrp.stats import nw_t  # noqa: E402

SMILE = os.path.expanduser(os.environ.get("FX_SMILE_DIR", "~/datasets/derived/fx_options_smile"))
RES = os.path.join(HERE, "..", "results", "hedged")
DTE_LO, DTE_HI, DTE_TARGET, DTE_EXIT = 20, 45, 30, 5
NZD_START = pd.Timestamp("2014-01-01")  # repo rule: legacy 6N 2013 settlements are anomalous
VOL_HS = (0.0, 0.1, 0.25, 0.5, 1.0)     # option half-spread grid, vol points per option per side
TICK_HS = (0.0, 0.5, 1.0, 2.0)          # option half-spread grid, option ticks
PERIODS = {"2010-06..2012-12": ("2010-06-01", "2012-12-31"),
           "2013-01..2026-06": ("2013-01-01", "2026-06-30"),
           "2022": ("2022-01-01", "2022-12-31"), "all": ("2010-01-01", "2026-12-31")}
SHOCK = pd.Timestamp("2024-08-05")


def load_strikes():
    cols = ["date", "economic_root", "expiry", "option_type", "strike_price", "future_settle",
            "dte", "option_settle", "iv"]
    parts, otick = [], []
    for p in sorted(glob.glob(os.path.join(SMILE, "strikes", "*.parquet"))):
        d = pd.read_parquet(p, columns=cols + ["k"])
        for r, g in d.groupby("economic_root"):
            otick.append((p[-15:-8], r, price_grid(g.option_settle)))
        d = d[(d.dte <= DTE_HI + 1) & (d.k.abs() < 0.15)][cols]
        parts.append(d.assign(own=d.date.dt.strftime("%Y-%m") == p[-15:-8]))
    s = pd.concat(parts, ignore_index=True).rename(columns={"economic_root": "root",
                                                            "strike_price": "K"})
    # month-end dates sit in two adjacent monthly files; keep the row from the date's own month
    key = ["date", "root", "expiry", "K"]
    dup = s[s.duplicated(key, keep=False)]
    spread = dup.groupby(key).option_settle.agg(lambda x: x.max() - x.min())
    s = s.sort_values("own", ascending=False).drop_duplicates(key).drop(columns="own")
    otick = pd.DataFrame(otick, columns=["month", "root", "opt_tick"])
    return s.sort_values(key).reset_index(drop=True), otick, len(spread), int((spread > 0).sum())


def futures_ticks():
    f = pd.read_parquet(os.path.join(vrp_dir(), "futures_settle_daily.parquet"))
    f["year"] = f.date.dt.year
    return (f.groupby(["future_asset", "year"]).future_settle.apply(price_grid)
            .rename("fut_tick").reset_index().rename(columns={"future_asset": "root"}))


def build_trades(panel, strikes):
    """One entry per root and month: first trading date, expiry dte nearest 30 in [20, 45],
    strike nearest F. Exit: last trading date with dte >= 5."""
    trades = []
    for root, pr in panel.groupby("root"):
        cal = np.sort(pr.date.unique())
        first = pr.groupby(pr.date.dt.to_period("M")).date.min()
        for month, d0 in first.items():
            if root == "6N" and d0 < NZD_START:
                continue
            day = pr[(pr.date == d0) & pr.dte.between(DTE_LO, DTE_HI)]
            if day.empty:
                trades.append({"root": root, "month": str(month), "entry": d0, "skip": "no expiry"})
                continue
            row = day.loc[(day.dte - DTE_TARGET).abs().idxmin()]
            ks = strikes[(strikes.date == d0) & (strikes.root == root)
                         & (strikes.expiry == row.expiry)]
            if ks.empty:
                trades.append({"root": root, "month": str(month), "entry": d0, "skip": "no strikes"})
                continue
            K = ks.K.iloc[(ks.K - row.F).abs().argmin()]
            last = cal[(pd.Timestamp(row.expiry) - pd.DatetimeIndex(cal)).days >= DTE_EXIT].max()
            trades.append({"root": root, "month": str(month), "entry": d0, "exit": last,
                           "expiry": row.expiry, "K": K, "F0": row.F, "dte0": row.dte,
                           "atm_iv_panel": row.atm_iv, "skip": ""})
    return pd.DataFrame(trades)


def run_trades(tr, panel, strikes):
    pf = panel.set_index(["root", "expiry", "date"])[["F", "dte", "atm_iv"]].sort_index()
    sk = strikes.set_index(["root", "expiry", "K", "date"]).sort_index()
    days_out, rows = [], []
    for _, t in tr[tr.skip == ""].iterrows():
        i = t.trade_id
        path = pf.loc[(t.root, t.expiry)]
        n_cal = path.index.size
        path = path[(path.index >= t.entry) & (path.index <= t.exit)].copy()
        leg = sk.loc[(t.root, t.expiry, t.K)] if (t.root, t.expiry, t.K) in sk.index else None
        path = path.join(leg[["option_settle", "iv"]], how="left") if leg is not None else \
            path.assign(option_settle=np.nan, iv=np.nan)
        days = np.append(np.diff(path.index).astype("timedelta64[D]").astype(int), 0)
        h = hedged_path(path.F.values, t.K, path.dte.values / 365.25, path.iv.values,
                        path.option_settle.values, days)
        h.insert(0, "date", path.index)
        # split the vega P&L: ATM level of this expiry vs the strike's move along the smile
        atm = path.atm_iv.ffill().values
        h["vega_atm"] = np.append(-h.vega.values[:-1] * np.diff(atm), 0.0)
        h["vega_smile"] = h.vega_pnl - h.vega_atm
        h.insert(0, "trade_id", i)
        days_out.append(h)
        rows.append({"trade_id": i, "n_days": len(h), "n_carried": int(h.carried.sum()),
                     "exit_carried": bool(h.carried.iloc[-1]), "n_expiry_days": n_cal})
    daily = pd.concat(days_out, ignore_index=True)
    return tr.merge(pd.DataFrame(rows), on="trade_id", how="left"), daily


def main():
    panel = pd.read_parquet(os.path.join(SMILE, "smile_panel_v3.parquet"),
                            columns=["date", "root", "expiry", "F", "dte", "atm_iv"])
    strikes, otick, n_dup, n_dup_diff = load_strikes()
    print(f"strike rows {len(strikes):,}; month-end duplicate keys {n_dup:,}, "
          f"of which with different settlements {n_dup_diff:,}")
    tr = build_trades(panel, strikes)
    tr["trade_id"] = np.arange(len(tr))
    tr, daily = run_trades(tr, panel, strikes)
    ok = tr.skip == ""

    # per-trade aggregation (USD per straddle)
    g = daily.groupby("trade_id")
    first, last = g.first(), g.last()
    tr = tr.join(pd.DataFrame({
        "iv0": first.iv, "V0": first.V, "V_exit": last.V, "vega0": first.vega,
        "vega_exit": last.vega, "delta0": first.delta,
        "pnl": g.pnl.sum(), "carry": g.carry.sum(), "vega_pnl": g.vega_pnl.sum(),
        "resid": g.resid.sum(), "fut_traded": g.fut_traded.sum(),
        "vega_atm": g.vega_atm.sum(), "vega_smile": g.vega_smile.sum(),
        "rv_hold": g.apply(lambda d: np.sqrt(252 * np.mean(np.diff(np.log(d.F)) ** 2)),
                           include_groups=False),
        "iv_change_vp": 100 * (last.iv - first.iv),
    }), on="trade_id")
    size = tr.root.map(CONTRACT_SIZE)
    for c in ["pnl", "carry", "vega_pnl", "vega_atm", "vega_smile", "resid", "V0", "V_exit"]:
        tr[c + "_usd"] = tr[c] * size
    tr["unhedged_usd"] = (tr.V0 - tr.V_exit) * size
    tr["vega0_usd"] = tr.vega0 / 100 * size              # USD per vol point at entry
    tr["vega_sum_usd"] = (tr.vega0 + tr.vega_exit) / 100 * size
    tr["year"] = pd.to_datetime(tr.entry).dt.year
    tr = tr.merge(futures_ticks(), on=["root", "year"], how="left")
    tr = tr.merge(otick, on=["month", "root"], how="left")
    tr["fut_cost_usd"] = tr.fut_traded * 0.5 * tr.fut_tick * size
    tr["net_usd"] = tr.pnl_usd - tr.fut_cost_usd
    for c in ["pnl", "net", "unhedged"]:
        tr[c + "_vp"] = tr[c + "_usd"] / tr.vega0_usd
    tr["iv_minus_rvhold_vp"] = 100 * (tr.iv0 - tr.rv_hold)
    # variance version of the same spread, (IV^2 - RV^2) / (2 IV): what a constant-dollar-gamma
    # hedged option earns, expressed in vol points of vega
    tr["var_spread_hold_vp"] = 100 * (tr.iv0 ** 2 - tr.rv_hold ** 2) / (2 * tr.iv0)

    # the repo's payoff proxy for the same root and entry date (30-day cell, vol points)
    dp = pd.read_parquet(os.path.join(vrp_dir(), "daily_panel_step11", "daily_vrp_panel_v3.parquet"))
    dp = dp[dp.target_tenor == 30][["date", "economic_root", "vrp_vol_spread", "black76_iv"]]
    dp = dp.rename(columns={"economic_root": "root", "date": "entry"})
    tr = tr.merge(dp, on=["root", "entry"], how="left")
    tr["proxy_vp"] = 100 * tr.vrp_vol_spread

    out = out_dir("hedged_step19")
    tr.to_parquet(os.path.join(out, "trades.parquet"), index=False)
    daily.to_parquet(os.path.join(out, "daily.parquet"), index=False)
    os.makedirs(RES, exist_ok=True)
    T = tr[tr.skip == ""].sort_values("entry").copy()
    T["entry"] = pd.to_datetime(T.entry)
    T["exit"] = pd.to_datetime(T.exit)

    # summaries: per root x period, plus pooled (per trade) and pooled monthly portfolio
    snb = (T.root == "6S") & (T.month == "2015-01")  # SNB removes the EUR/CHF floor, 2015-01-15

    def in_period(d, p):
        if p == "all_ex_6S_2015-01":
            return ~snb.reindex(d.index, fill_value=False)
        a, b = PERIODS[p]
        return d.entry.between(a, b)
    rows = []
    for p in list(PERIODS) + ["all_ex_6S_2015-01"]:
        for root, d in list(T[in_period(T, p)].groupby("root")) + [("pooled", T[in_period(T, p)])]:
            lag = 1 if root != "pooled" else 3
            for m in ["pnl_usd", "net_usd", "unhedged_usd", "pnl_vp", "net_vp", "unhedged_vp",
                      "proxy_vp", "iv_minus_rvhold_vp", "var_spread_hold_vp"]:
                rows.append({"period": p, "root": root, "measure": m,
                             **summarize(d[m].values, lag)})
        m_pool = T[in_period(T, p)].groupby("month")[["pnl_vp", "net_vp", "proxy_vp"]].mean()
        for m in m_pool:
            rows.append({"period": p, "root": "pooled_monthly_ew", "measure": m,
                         **summarize(m_pool[m].values, 3)})
    summ = pd.DataFrame(rows)
    summ.round(4).to_csv(os.path.join(RES, "summary_by_root_period.csv"), index=False)

    # trades open on 5 Aug 2024
    aug = T[(T.entry <= SHOCK) & (T.exit >= SHOCK)]
    aug_rows = aug[["root", "month", "pnl_usd", "net_usd", "unhedged_usd", "pnl_vp", "carry_usd",
                    "vega_pnl_usd", "vega_atm_usd", "vega_smile_usd", "resid_usd", "proxy_vp"]].round(1)
    aug_rows.to_csv(os.path.join(RES, "aug2024_trades.csv"), index=False)

    # cost sensitivity and break-even (all trades and by period)
    crow = []
    for p in ["all", "2010-06..2012-12", "2013-01..2026-06", "all_ex_6S_2015-01"]:
        for root, d in list(T[in_period(T, p)].groupby("root")) + [("pooled", T[in_period(T, p)])]:
            base = d.pnl_usd.mean()
            for fut_ticks in (0.5, 1.0):
                fut = (d.fut_traded * fut_ticks * d.fut_tick * d.root.map(CONTRACT_SIZE)).mean()
                r = {"period": p, "root": root, "n": len(d), "fut_cost_ticks": fut_ticks,
                     "gross_mean_usd": base, "fut_cost_mean_usd": fut,
                     "fut_contracts_traded_mean": d.fut_traded.mean()}
                for h in VOL_HS:
                    r[f"net_usd_hs_{h}vp"] = base - fut - h * d.vega_sum_usd.mean()
                tick_usd = (d.opt_tick * d.root.map(CONTRACT_SIZE)).mean()
                for h in TICK_HS:
                    r[f"net_usd_hs_{h}tick"] = base - fut - 4 * h * tick_usd
                r["breakeven_hs_vp"] = (base - fut) / d.vega_sum_usd.mean()
                r["breakeven_hs_ticks"] = (base - fut) / (4 * tick_usd)
                r["vega_sum_mean_usd"] = d.vega_sum_usd.mean()
                r["opt_tick_usd_mean"] = tick_usd
                crow.append(r)
    pd.DataFrame(crow).round(4).to_csv(os.path.join(RES, "cost_sensitivity.csv"), index=False)

    # decomposition (USD per straddle, means; shares of the gross mean)
    drow = []
    for p in ["all", "2010-06..2012-12", "2013-01..2026-06", "2022", "all_ex_6S_2015-01"]:
        for root, d in list(T[in_period(T, p)].groupby("root")) + [("pooled", T[in_period(T, p)])]:
            r = {"period": p, "root": root, "n": len(d)}
            for c in ["pnl_usd", "carry_usd", "vega_pnl_usd", "vega_atm_usd", "vega_smile_usd",
                      "resid_usd"]:
                r[c + "_mean"] = d[c].mean()
                r[c + "_sd"] = d[c].std()
            for c in ["pnl", "carry", "vega_atm", "vega_smile", "resid"]:  # vol points of entry vega
                r[c + "_vp_mean"] = (d[c + "_usd"] / d.vega0_usd).mean()
                r[c + "_vp_median"] = (d[c + "_usd"] / d.vega0_usd).median()
            r["proxy_vp_mean"] = d.proxy_vp.mean()
            r["iv_minus_rv_holding_vp_mean"] = d.iv_minus_rvhold_vp.mean()
            r["var_spread_holding_vp_mean"] = d.var_spread_hold_vp.mean()
            r["carry_t"] = summarize(d.carry_usd.values)["t"] if len(d) > 2 else np.nan
            r["vega_pnl_t"] = summarize(d.vega_pnl_usd.values)["t"] if len(d) > 2 else np.nan
            r["iv_change_mean_vp"] = d.iv_change_vp.mean()
            drow.append(r)
    dec = pd.DataFrame(drow)
    dec.round(2).to_csv(os.path.join(RES, "decomposition.csv"), index=False)

    # monthly pooled series by year (aggregate, for the notebook without licensed data)
    yr = T.groupby(["year", "root"]).agg(n=("pnl_usd", "size"), pnl_usd=("pnl_usd", "sum"),
                                         net_usd=("net_usd", "sum"), pnl_vp_mean=("pnl_vp", "mean"),
                                         proxy_vp_mean=("proxy_vp", "mean"),
                                         carry_usd=("carry_usd", "sum"),
                                         vega_pnl_usd=("vega_pnl_usd", "sum"), vega_atm_usd=("vega_atm_usd", "sum"),
                                         resid_usd=("resid_usd", "sum")).reset_index()
    yr.round(2).to_csv(os.path.join(RES, "yearly_by_root.csv"), index=False)

    # checks
    chk = {}
    chk["strike_month_end_duplicate_keys"] = n_dup
    chk["strike_month_end_duplicates_with_different_settle"] = n_dup_diff
    chk["trades_attempted"] = len(tr)
    chk["trades_run"] = int(ok.sum())
    for k, v in tr[~ok].skip.value_counts().items():
        chk[f"trades_skipped_{k.replace(' ', '_')}"] = int(v)
    chk["trade_days"] = len(daily)
    chk["carried_mark_days"] = int(daily.carried.sum())
    chk["trades_with_carried_mark"] = int((T.n_carried > 0).sum())
    chk["exit_carried_trades"] = int(T.exit_carried.sum())
    # size of the carried marks: the model value of the missing OTM leg, in option ticks
    cd = daily[daily.carried].merge(T[["trade_id", "K", "opt_tick"]], on="trade_id")
    leg_ticks = (cd.V - np.abs(cd.F - cd.K)) / 2 / cd.opt_tick
    chk["carried_leg_model_value_ticks_median"] = float(leg_ticks.median())
    chk["carried_leg_model_value_ticks_p90"] = float(leg_ticks.quantile(.9))
    chk["entry_dte_min"], chk["entry_dte_max"] = int(T.dte0.min()), int(T.dte0.max())
    chk["entry_abs_k_median_pct"] = 100 * np.abs(np.log(T.K / T.F0)).median()
    chk["entry_abs_k_max_pct"] = 100 * np.abs(np.log(T.K / T.F0)).max()
    ov = T.sort_values("entry").groupby("root").apply(
        lambda d: ((d.exit.values[:-1] - d.entry.values[1:]).astype("timedelta64[D]").astype(int)),
        include_groups=False)
    ovd = np.concatenate(ov.values)
    chk["overlap_calendar_days_median"] = float(np.median(ovd))
    chk["overlap_calendar_days_max"] = float(ovd.max())
    chk["overlap_share_pct"] = 100 * float((ovd > 0).mean())
    # model vs observed straddle on observed days (IV solved by bisection in step 18)
    obs = daily[~daily.carried]
    chk["mark_model_vs_obs_max_rel"] = float((np.abs(obs.model_V - obs.V) / obs.V).max())
    # entry IV vs smile panel ATM IV (interpolated at k = 0) and vs the step-07 option-level IV
    chk["entry_iv_minus_panel_atm_median_vp"] = float(100 * (T.iv0 - T.atm_iv_panel).median())
    chk["entry_iv_minus_panel_atm_abs_p95_vp"] = float(100 * (T.iv0 - T.atm_iv_panel).abs().quantile(.95))
    vp = pd.read_parquet(os.path.join(vrp_dir(), "vrp_panel_v3.parquet"),
                         columns=["date", "economic_root", "option_type", "strike_price",
                                  "expiration", "option_settle", "future_settle", "black76_iv"])
    vp["expiry"] = vp.expiration.dt.tz_convert("UTC").dt.normalize().dt.tz_localize(None)
    vp = vp.drop_duplicates(["date", "economic_root", "expiry", "strike_price", "option_type"])
    m = T[["entry", "root", "expiry", "K", "iv0", "F0"]].merge(
        vp.rename(columns={"date": "entry", "economic_root": "root", "strike_price": "K"}),
        on=["entry", "root", "expiry", "K"])
    chk["vrp_panel_matched_legs"] = len(m)
    chk["entry_iv_minus_step07_iv_abs_max_vp"] = float(100 * (m.iv0 - m.black76_iv).abs().max())
    cp = m.pivot_table(index=["entry", "root"], columns="option_type",
                       values="option_settle").dropna()
    cpf = m.groupby(["entry", "root"])[["K", "F0"]].first().loc[cp.index]
    res = ((cp.C - cp.P) - (cpf.F0 - cpf.K)) / cpf.F0
    chk["parity_pairs_at_trade_strikes"] = len(res)
    chk["parity_abs_resid_rel_median"] = float(res.abs().median())
    chk["parity_abs_resid_rel_p95"] = float(res.abs().quantile(.95))
    chk["parity_abs_resid_rel_max"] = float(res.abs().max())
    chk["parity_abs_resid_median_in_opt_ticks"] = float(
        (res.abs() * cpf.F0 / T.set_index(["entry", "root"]).opt_tick.reindex(cp.index)).median())
    sc = pd.read_csv(os.path.join(SMILE, "smile_checks_summary.csv"))
    chk["step18_parity_nearatm_abs_rel_median_of_months"] = float(sc.parity_nearatm_abs_rel_median.median())
    chk["step18_parity_nearatm_abs_rel_p95_median_of_months"] = float(sc.parity_nearatm_abs_rel_p95.median())
    # quiet-IV days: hedged daily P&L vs the carry term
    dd = daily.copy()
    dd["div"] = dd.groupby("trade_id").iv.diff().shift(-1)
    q = dd[(dd["div"].abs() < 0.0005) & (dd.pnl != 0) & ~dd.carried]
    chk["quiet_days"] = len(q)
    chk["quiet_days_corr_pnl_carry"] = float(np.corrcoef(q.pnl, q.carry)[0, 1])
    chk["quiet_days_slope_pnl_on_carry"] = float(np.polyfit(q.carry, q.pnl, 1)[0])
    chk["all_days_corr_pnl_carry_plus_vega"] = float(np.corrcoef(dd.pnl, dd.carry + dd.vega_pnl)[0, 1])
    # correlation with the proxy
    c = T[["pnl_vp", "proxy_vp", "iv_minus_rvhold_vp", "unhedged_vp"]].dropna()
    chk["proxy_matched_trades"] = len(c)
    chk["corr_hedged_vp_proxy_vp"] = float(c.pnl_vp.corr(c.proxy_vp))
    chk["spearman_hedged_vp_proxy_vp"] = float(c.pnl_vp.corr(c.proxy_vp, method="spearman"))
    chk["corr_hedged_vp_iv_minus_rv_holding"] = float(c.pnl_vp.corr(c.iv_minus_rvhold_vp))
    chk["corr_unhedged_vp_proxy_vp"] = float(c.unhedged_vp.corr(c.proxy_vp))
    chk["corr_carry_vp_var_spread_hold_vp"] = float(
        (T.carry_usd / T.vega0_usd).corr(T.var_spread_hold_vp))
    chk["entry_iv_minus_proxy_iv_median_vp"] = float(100 * (T.iv0 - T.black76_iv).median())
    ft = T.groupby(["root"]).fut_tick.agg(["min", "max"])
    for r_, v in ft.iterrows():
        chk[f"fut_tick_{r_}_min"], chk[f"fut_tick_{r_}_max"] = v["min"], v["max"]
    ot = T.groupby("root").opt_tick.median()
    for r_, v in ot.items():
        chk[f"opt_tick_{r_}_median"] = v
    chk = pd.Series(chk, name="value")
    chk.to_csv(os.path.join(RES, "checks.csv"), header=True, index_label="check")
    print(chk.to_string())
    s = summ[(summ.measure.isin(["pnl_usd", "net_usd", "pnl_vp", "proxy_vp"]))
             & summ.root.isin(["pooled", "pooled_monthly_ew"])]
    print(s.round(3).to_string())


if __name__ == "__main__":
    main()
