#!/usr/bin/env python3
"""Step 18: all-strike smile panel from clean_v3/panel_monthly.
Per month (call/put settlements, same-day future settle F, r=0, tau=dte/365.25, as in step 7):
  1. clean: option_settle>0, future_settle>0, strike>0, dte>=5, price >= 2 ticks
     (tick proxy = smallest positive settle per root-month), dedup (date, instrument_id).
  2. Black-76 IV for every row by bisection (same pricer as step 7, imported).
  3. Put-call parity on settlements: (C-P) - (F-K), relative to F, per (date, root, expiry, strike).
     With r=0 the residual grows with |F-K|*r*tau (premium is discounted), so the near-ATM
     (|log K/F|<2%) residual is reported separately; deep ITM options below intrinsic give no IV.
  4. OTM smile per (date, root, expiry): put for K<F, call for K>=F; IV in [1%, 60%].
     ATM IV = linear interpolation of IV in log(K/F) at 0; 25/10 delta call and put IV =
     linear interpolation of IV in call-equivalent forward delta N(d1) (put 25d = call delta 0.75).
     No extrapolation: a point outside the quoted strike range is NaN.
  5. Output per (date, root, expiry): F, dte, ATM IV, 25d/10d IV, risk reversal (call-put),
     butterfly ((call+put)/2 - ATM), strike count. Optional strike-level file (--strikes).
Usage: 18_smile_panel.py MONTH [MONTH ...] [--strikes]   (parts -> smile_v3/parts)
       18_smile_panel.py --finalize                     (parts -> smile_panel_v3.parquet, checks csv)
       18_smile_panel.py --aggregate                    (panel -> results/smile/*.csv, committable)
Panel dir: $FX_VRP_WORK/clean_v3/panel_monthly (override with --panel-dir); out: $FX_VRP_WORK/clean_v3/smile_v3
"""
import argparse, importlib.util, os, glob
import numpy as np
import pandas as pd
from scipy.special import ndtr

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.environ.get("FX_VRP_WORK", os.path.abspath(os.path.join(HERE, "..")))
_spec = importlib.util.spec_from_file_location("b76", os.path.join(HERE, "07_black76_iv.py"))
_b76 = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_b76)
black76 = _b76.black76

IV_LO, IV_HI = 0.01, 0.60
DTE_MIN = 5
DELTAS = (0.25, 0.10)

def implied_vol(F, K, tau, P, cp):
    """Vectorised bisection on [1e-4, 3]; NaN where the price is outside no-arbitrage bounds."""
    lo, hi = np.full(len(F), 1e-4), np.full(len(F), 3.0)
    intrinsic = np.maximum(cp * (F - K), 0.0)
    bad = (P <= intrinsic + 1e-12) | (P >= black76(F, K, tau, hi, cp))
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        up = black76(F, K, tau, mid, cp) < P
        lo, hi = np.where(up, mid, lo), np.where(up, hi, mid)
    sig = 0.5 * (lo + hi)
    return np.where(bad, np.nan, sig)

def clean_month(path, month):
    df = pd.read_parquet(path)
    n0, drops = len(df), {}
    df = df[(df.option_settle > 0) & (df.future_settle > 0) & (df.strike_price > 0)]
    drops["nonpositive_price_or_strike"] = n0 - len(df)
    n = len(df)
    df = df.sort_values(["date", "instrument_id", "source_label"]).drop_duplicates(
        ["date", "instrument_id"], keep="last")
    drops["duplicate_date_instrument"] = n - len(df)
    exp_day = df["expiration"].dt.tz_convert("UTC").dt.normalize().dt.tz_localize(None)
    df = df.assign(expiry=exp_day, dte=(exp_day - df["date"]).dt.days)
    n = len(df); df = df[df.dte >= DTE_MIN]
    drops[f"dte_lt_{DTE_MIN}"] = n - len(df)
    tick = df.groupby("economic_root")["option_settle"].transform("min")
    n = len(df); df = df[df.option_settle >= 2 * tick]
    drops["price_below_2_ticks"] = n - len(df)
    return df.copy(), n0, drops

def parity(df):
    c = df[df.option_type == "C"].set_index(["date", "economic_root", "expiry", "strike_price"])
    p = df[df.option_type == "P"].set_index(["date", "economic_root", "expiry", "strike_price"])
    j = c[["option_settle", "future_settle", "dte"]].join(
        p[["option_settle"]], how="inner", lsuffix="_c", rsuffix="_p")
    j["resid_rel"] = ((j.option_settle_c - j.option_settle_p)
                      - (j.future_settle - j.index.get_level_values("strike_price"))) / j.future_settle
    j["abs_resid_rel"] = j.resid_rel.abs()
    j["near_atm"] = np.abs(np.log(j.index.get_level_values("strike_price") / j.future_settle)) < 0.02
    return j.reset_index()

def interp(x, y, x0):
    """linear interpolation of y(x) at x0, NaN outside the observed range"""
    if len(x) < 2 or x0 < x[0] or x0 > x[-1]:
        return np.nan
    return float(np.interp(x0, x, y))

def smile_rows(g):
    """g: OTM rows of one (date, root, expiry) with columns k, iv, cdelta sorted by k."""
    k, iv, cd = g.k.to_numpy(), g.iv.to_numpy(), g.cdelta.to_numpy()
    o = np.argsort(cd); cds, ivs = cd[o], iv[o]
    r = {"atm_iv": interp(k, iv, 0.0)}
    for d in DELTAS:
        t = int(round(d * 100))
        r[f"iv{t}c"] = interp(cds, ivs, d)
        r[f"iv{t}p"] = interp(cds, ivs, 1 - d)
        r[f"rr{t}"] = r[f"iv{t}c"] - r[f"iv{t}p"]
        r[f"bf{t}"] = 0.5 * (r[f"iv{t}c"] + r[f"iv{t}p"]) - r["atm_iv"]
    r["n_strikes"] = len(g)
    return r

def process(month, panel_dir, out, strikes):
    df, n0, drops = clean_month(os.path.join(panel_dir, f"{month}.parquet"), month)
    F, K = df.future_settle.to_numpy(float), df.strike_price.to_numpy(float)
    cp = np.where(df.option_type.to_numpy() == "C", 1.0, -1.0)
    tau = df.dte.to_numpy(float) / 365.25
    sig = implied_vol(F, K, tau, df.option_settle.to_numpy(float), cp)
    df["iv"] = sig
    df["k"] = np.log(K / F)
    st = sig * np.sqrt(tau)
    df["cdelta"] = ndtr((df.k * -1 + 0.5 * sig**2 * tau) / st)  # N(d1), call-equivalent forward delta

    par = parity(df)
    par = par.assign(month=month)
    n_iv_nan = int(np.isnan(sig).sum())
    iv_out = int(((sig < IV_LO) | (sig > IV_HI)).sum())
    ok = df[(df.iv >= IV_LO) & (df.iv <= IV_HI)]
    drops["iv_unsolvable"] = n_iv_nan
    drops["iv_outside_1_60pct"] = iv_out - 0  # NaN compares False, so disjoint from iv_unsolvable
    otm = ok[((ok.k < 0) & (ok.option_type == "P")) | ((ok.k >= 0) & (ok.option_type == "C"))]
    otm = otm.sort_values(["date", "economic_root", "expiry", "strike_price"])
    keys = ["date", "economic_root", "expiry"]
    rows = []
    for key, g in otm.groupby(keys, sort=False):
        r = smile_rows(g)
        r.update(date=key[0], root=key[1], expiry=key[2])
        rows.append(r)
    res = pd.DataFrame(rows)
    meta = df.groupby(keys).agg(F=("future_settle", "first"), dte=("dte", "first"),
                                source=("source_label", "first"),
                                oi_total=("open_interest", "sum")).reset_index().rename(
        columns={"economic_root": "root"})
    res = meta.merge(res, on=["date", "root", "expiry"], how="inner")
    res["T"] = res.dte / 365.25
    res["month"] = month
    os.makedirs(os.path.join(out, "parts"), exist_ok=True)
    res.to_parquet(os.path.join(out, "parts", f"{month}.parquet"), index=False)
    if strikes:
        os.makedirs(os.path.join(out, "strikes"), exist_ok=True)
        otm[["date", "economic_root", "expiry", "option_type", "strike_price", "future_settle", "dte",
             "option_settle", "open_interest", "k", "iv", "cdelta"]].to_parquet(
            os.path.join(out, "strikes", f"{month}.parquet"), index=False)
    chk = dict(month=month, rows_in=n0, rows_otm_smile=len(otm), smile_groups=len(res),
               parity_pairs=len(par), parity_abs_rel_median=par.abs_resid_rel.median(),
               parity_abs_rel_p95=par.abs_resid_rel.quantile(0.95),
               parity_abs_rel_p99=par.abs_resid_rel.quantile(0.99),
               parity_nearatm_abs_rel_median=par[par.near_atm].abs_resid_rel.median(),
               parity_nearatm_abs_rel_p95=par[par.near_atm].abs_resid_rel.quantile(0.95),
               atm_nan=int(res.atm_iv.isna().sum()), **{f"drop_{a}": b for a, b in drops.items()})
    cov = res.groupby("root").agg(groups=("atm_iv", "size"), days=("date", "nunique"),
                                  atm_ok=("atm_iv", "count"), rr25_ok=("rr25", "count"),
                                  rr10_ok=("rr10", "count")).reset_index().assign(month=month)
    os.makedirs(os.path.join(out, "checks"), exist_ok=True)
    pd.DataFrame([chk]).to_csv(os.path.join(out, "checks", f"{month}_summary.csv"), index=False)
    cov.to_csv(os.path.join(out, "checks", f"{month}_coverage.csv"), index=False)
    return chk

def finalize(out):
    fp = sorted(glob.glob(os.path.join(out, "parts", "*.parquet")))
    df = pd.concat([pd.read_parquet(f) for f in fp], ignore_index=True)
    n = len(df)
    df = df.sort_values(["date", "root", "expiry", "month"]).drop_duplicates(
        ["date", "root", "expiry"], keep="last").reset_index(drop=True)
    df.to_parquet(os.path.join(out, "smile_panel_v3.parquet"), index=False)
    for name in ("summary", "coverage"):
        c = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(os.path.join(out, "checks", f"*_{name}.csv")))])
        c.to_csv(os.path.join(out, f"smile_checks_{name}.csv"), index=False)
    print(f"months={len(fp)} rows={len(df):,} (dedup removed {n-len(df)}) "
          f"{df.date.min().date()}..{df.date.max().date()}")

TENOR_BUCKETS = ((20, 45, "20-45d"), (45, 75, "45-75d"), (75, 105, "75-105d"))


def aggregate(out, dest):
    """Monthly medians per (root, tenor bucket) in vol points, plus the per-month check table.
    Aggregates only: no instrument-level price, IV or open interest leaves the working folder."""
    df = pd.read_parquet(os.path.join(out, "smile_panel_v3.parquet"))
    df["tenor_bucket"] = None
    for lo, hi, name in TENOR_BUCKETS:  # dte in [lo, hi)
        df.loc[(df.dte >= lo) & (df.dte < hi), "tenor_bucket"] = name
    df = df[df.tenor_bucket.notna()]
    cols = ["atm_iv", "rr25", "bf25", "rr10", "bf10"]
    g = df.groupby(["month", "root", "tenor_bucket"])
    agg = (g[cols].median() * 100).round(4).add_suffix("_volpts")
    agg.insert(0, "n_days", g.date.nunique())
    agg.insert(0, "n_smiles", g.size())
    os.makedirs(dest, exist_ok=True)
    agg.reset_index().to_csv(os.path.join(dest, "smile_monthly_medians.csv"), index=False)
    chk = pd.read_csv(os.path.join(out, "smile_checks_summary.csv"))
    chk.to_csv(os.path.join(dest, "smile_checks_summary.csv"), index=False)
    print(f"{len(agg):,} month-root-bucket rows, months {df.month.min()}..{df.month.max()} "
          f"({df.month.nunique()} months) -> {dest}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("months", nargs="*")
    ap.add_argument("--panel-dir", default=os.path.join(WORK, "clean_v3", "panel_monthly"))
    ap.add_argument("--out", default=os.path.join(WORK, "clean_v3", "smile_v3"))
    ap.add_argument("--strikes", action="store_true")
    ap.add_argument("--finalize", action="store_true")
    ap.add_argument("--aggregate", action="store_true")
    ap.add_argument("--dest", default=os.path.join(HERE, "..", "results", "smile"))
    a = ap.parse_args()
    if a.finalize:
        finalize(a.out); return
    if a.aggregate:
        aggregate(a.out, a.dest); return
    for m in a.months:
        c = process(m, a.panel_dir, a.out, a.strikes)
        print(m, f"groups={c['smile_groups']} parity_med={c['parity_abs_rel_median']:.2e} atm_nan={c['atm_nan']}", flush=True)

if __name__ == "__main__":
    main()
