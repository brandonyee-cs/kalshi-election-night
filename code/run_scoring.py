"""Score Kalshi vs the count-only benchmark race by race and write Table 1 rows.
Usage: python3 run_scoring.py [--timing civicapi|ddhq] [--sigma0 0.0908] [--shift file:<csv>|loso2026] [--s-source nyt|civic]
Defaults are the frozen specification (prereg-v1, amendment A8e): sigma0 0.0908, shift table file:../data/inputs/shift_2020_24.csv, NYT eevp as the share counted.
Tuned runs need explicit flags: --shift loso2026 (shift table fit on 2026 outcomes, leave-one-state-out), --tuned2026, --s-source civic."""
import argparse, json, os, sys
import numpy as np, pandas as pd
from common import RAW, ROOT
from kalshi_prices import load_market, race_markets
from timing import series_path, check_series
from benchmark import ShiftTable, prior_margin, prob_D
ap = argparse.ArgumentParser(); ap.add_argument("--timing", default="civicapi"); ap.add_argument("--sigma0", type=float, default=0.0908)
ap.add_argument("--shift", default="file:../data/inputs/shift_2020_24.csv"); ap.add_argument("--s-source", default="nyt", choices=["civic", "nyt"]); ap.add_argument("--boot", type=int, default=2000); ap.add_argument("--out", default="data/derived/scoring"); ap.add_argument("--spread", type=float, default=0.06); ap.add_argument("--clip", type=float, default=0.001); ap.add_argument("--tuned2026", action="store_true"); ap.add_argument("--tag", default="")
a = ap.parse_args()
OUT = f"{ROOT}/{a.out}_{a.timing}{a.tag}"; os.makedirs(OUT, exist_ok=True)
S = check_series(pd.read_parquet(series_path(a.timing)))
rm = race_markets()
if a.s_source == "nyt": EE = pd.read_parquet(f"{ROOT}/data/derived/nyt_eevp_2026.parquet")  # eevp as the share counted, same definition as the shift table
meta = {int(f.split("/")[-1][:-5]): json.load(open(f)) for f in [f"{RAW}/civicapi/race/{x}" for x in os.listdir(f"{RAW}/civicapi/race")]}
def asof(df, t):
    i = df["t"].searchsorted(t, side="right") - 1
    return (df["p"].iloc[i], (t - df["t"].iloc[i]).total_seconds() / 60) if i >= 0 else (np.nan, np.nan)
# ---- panel of snapshots per race
rows = []
for rid, g in S.groupby("race_id"):
    if rid not in rm: continue
    r = rm[rid]; mk = load_market(r["tD"], a.spread)
    if mk is None: continue
    win = "D" if r["resD"] == "yes" else "R" if r["resR"] == "yes" else None
    if win is None: continue
    close = pd.Timestamp(meta[rid]["polls_close"]); mclose = pd.Timestamp(r["close"])
    g = g.sort_values("t").drop_duplicates("t").reset_index(drop=True)
    tot = (g.D + g.R + g.O).replace(0, np.nan); g["m"] = ((g.D - g.R) / tot).fillna(0); g["s"] = g.pct_reporting / 100
    if a.s_source == "nyt":
        e = EE[EE.race_id == rid]
        if e.empty: continue
        g["s"] = pd.merge_asof(g[["t"]], e[["t", "eevp"]], on="t", direction="backward")["eevp"].fillna(0).values
    final_m = g.m.iloc[-1]; p0, st0 = asof(mk, close)
    if np.isnan(p0) or st0 > 60: continue
    prev = close
    for _, x in g.iterrows():
        if x.t < close: prev = x.t; continue
        if x.t > mclose: break
        pm, st = asof(mk, x.t + pd.Timedelta(minutes=2)); pstale, _ = asof(mk, prev - pd.Timedelta(minutes=1)); pfresh, _ = asof(mk, x.t - pd.Timedelta(minutes=1))
        rows.append(dict(race_id=rid, state=r["key"][1], office=r["key"][0], win=win, t=x.t, prev_t=prev, s=x.s, m=x.m, final_m=final_m, p0=p0, p_mkt=pm, p_stale=pstale, p_fresh=pfresh))
        prev = x.t
P = pd.DataFrame(rows).dropna(subset=["p_mkt", "p_stale", "p_fresh"])
if a.tuned2026:  # robustness row 4: sigma0 and tau tuned on 2026 outcomes (leave-one-state-out tau, MLE sigma0)
    from scipy.stats import norm as _n
    from scipy.optimize import minimize_scalar as _m
    r0 = P.groupby("race_id").agg(p0=("p0", "first"), M=("final_m", "first")); r0 = r0[(r0.p0 > .02) & (r0.p0 < .98)]
    zz = _n.ppf(r0.p0.values); a.sigma0 = float(_m(lambda sg: -(_n.logpdf(r0.M.values, sg * zz, sg)).sum(), bounds=(0.01, 0.5), method="bounded").x); a.shift = "loso2026"
# ---- shift table
def table_for(excl_state):
    d = P[(P.s > 0) & (P.state != excl_state)]
    return ShiftTable.fit(d.s.values, (d.final_m - d.m).values)
if a.shift == "loso2026": tabs = {st: table_for(st) for st in P.state.unique()}
else:
    _p = a.shift.split(":", 1)[1]; _p = _p if os.path.exists(_p) else os.path.normpath(os.path.join(ROOT, "code", _p)); h = pd.read_csv(_p); h = h[h.office != "president"]; fcol = "final_margin"; T = ShiftTable.fit(h.s.values, (h[fcol] - h.margin).values); tabs = {st: T for st in P.state.unique()}
P["p_bench"] = np.nan
for st, g in P.groupby("state"):
    mu0 = prior_margin(g.p0.values, a.sigma0); P.loc[g.index, "p_bench"] = prob_D(mu0, a.sigma0, g.m.values, g.s.values, tabs[st])
def ll(p, win): q = np.where(win == "D", p, 1 - p); return -np.log(np.clip(q, a.clip, 1 - a.clip)), (1 - np.clip(q, 0, 1)) ** 2
for c in ["bench", "mkt", "stale", "fresh"]:
    P[f"ll_{c}"], P[f"br_{c}"] = ll(P[f"p_{c}" if c != "bench" else "p_bench"].values, P.win.values)
P.to_csv(f"{OUT}/snapshots.csv", index=False)
# ---- race level
def race_tab(P):
    g = P.groupby("race_id"); R = g.agg(state=("state", "first"), n=("t", "size"), p0=("p0", "first"), win=("win", "first"))
    for c in ["ll", "br"]:
        for k in ["bench", "mkt", "stale", "fresh"]: R[f"{c}_{k}"] = g[f"{c}_{k}"].mean()
    R["gap_ll"] = R.ll_bench - R.ll_mkt; R["gap_br"] = R.br_bench - R.br_mkt
    R["gap_ll_stale"] = R.ll_bench - R.ll_stale; R["gap_br_stale"] = R.br_bench - R.br_stale
    R["gap_ll_fresh"] = R.ll_bench - R.ll_fresh; R["gap_br_fresh"] = R.br_bench - R.br_fresh
    return R
R = race_tab(P); R.to_csv(f"{OUT}/races.csv")
rng = np.random.default_rng(20261215)
def boot(R, col, w=None):
    st = R.state.values; us = np.unique(st); idx = {u: np.where(st == u)[0] for u in us}; v = R[col].values; est = v.mean(); bs = []
    for _ in range(a.boot):
        pick = rng.choice(us, len(us)); ii = np.concatenate([idx[u] for u in pick]); bs.append(v[ii].mean())
    return est, np.percentile(bs, 2.5), np.percentile(bs, 97.5)
mid = R[(R.p0 >= .1) & (R.p0 <= .9)]
rows_t = []
def boot_trim(R, trimcol, valcol, k=5):
    """Point estimate: mean of valcol after dropping the k races with the largest trimcol. Interval: the same trimming is redone inside every state resample (amendment v1.1)."""
    st = R.state.values; us = np.unique(st); idx = {u: np.where(st == u)[0] for u in us}; t = R[trimcol].values; v = R[valcol].values
    def f(ii): keep = np.argsort(t[ii])[:-k]; return v[ii][keep].mean()
    est = f(np.arange(len(R))); bs = [f(np.concatenate([idx[u] for u in rng.choice(us, len(us))])) for _ in range(a.boot)]
    return est, np.percentile(bs, 2.5), np.percentile(bs, 97.5)
def add_trim(name, d, vl, vb, k=5):
    l = boot_trim(d, "gap_ll", vl, k); b = boot_trim(d, "gap_ll", vb, k); rows_t.append(dict(sample=name, races=len(d) - k, ll_gap=l[0], ll_lo=l[1], ll_hi=l[2], br_gap=b[0], br_lo=b[1], br_hi=b[2]))
def add(name, d, cl="gap_ll", cb="gap_br"):
    if len(d) < 5: rows_t.append(dict(sample=name, races=len(d))); return
    l = boot(d, cl); b = boot(d, cb); rows_t.append(dict(sample=name, races=len(d), ll_gap=l[0], ll_lo=l[1], ll_hi=l[2], br_gap=b[0], br_lo=b[1], br_hi=b[2]))
add("Priced 10 to 90% at poll close", mid)
# snapshots weighted equally: pooled mean of snapshot gaps, races resampled
Pm = P[P.race_id.isin(mid.index)].copy(); Pm["gap_ll"] = Pm.ll_bench - Pm.ll_mkt; Pm["gap_br"] = Pm.br_bench - Pm.br_mkt
if len(Pm):
    st = Pm.state.values; us = np.unique(st); ii = {u: np.where(st == u)[0] for u in us}
    def pooled(col): 
        bs = [Pm[col].values[np.concatenate([ii[u] for u in rng.choice(us, len(us))])].mean() for _ in range(a.boot)]
        return Pm[col].mean(), np.percentile(bs, 2.5), np.percentile(bs, 97.5)
    l, b = pooled("gap_ll"), pooled("gap_br"); rows_t.append(dict(sample="Same, snapshots weighted equally", races=len(mid), ll_gap=l[0], ll_lo=l[1], ll_hi=l[2], br_gap=b[0], br_lo=b[1], br_hi=b[2]))
if len(mid) > 5: add_trim("Same, without the five races with the largest gaps", mid, "gap_ll", "gap_br")
add("All races", R)
add("Priced 10 to 90%, market price from before each new count (stale bound)", mid, "gap_ll_stale", "gap_br_stale")
if len(mid) > 5:
    add_trim("Same, without the five largest-gap races (stale bound)", mid, "gap_ll_stale", "gap_br_stale")
    add_trim("Extra: row 1 without the single largest-gap race", mid, "gap_ll", "gap_br", k=1)
add("Priced 10 to 90%, market price from the minute before each snapshot (fresh bound)", mid, "gap_ll_fresh", "gap_br_fresh")
T1 = pd.DataFrame(rows_t); T1.to_csv(f"{OUT}/table1.csv", index=False)
json.dump(dict(timing=a.timing, sigma0=a.sigma0, shift=a.shift, provisional=["sigma0 default", "shift table fit on 2026 outcomes" if a.shift == "loso2026" else "none"], n_races=int(len(R)), n_snapshots=int(len(P))), open(f"{OUT}/run.json", "w"), indent=1)
print(json.dumps(json.load(open(f"{OUT}/run.json")))); print(T1.round(3).to_string())
