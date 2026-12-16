"""Amendment A19.2. Sensitivity of the informed-benchmark rows to the North Carolina exclusion. Copy of run_scoring_informed.py (not edited) with three changes:
(1) outputs go to $NC_SENS_OUT, never to data/derived/informed or data/derived/table2_civicapi.csv; (2) the redrawn-House exclusion (A10.3) is replaced by one of two modes set in $NC_MODE:
 "B": every redrawn state except NC is excluded as before, and NC is excluded only for NC-1 and NC-3 (the 2025 plan swapped whole counties between those two districts); T2.14, T2.36 and T2.40 type rows are read from this run.
 "A": only NC-1 and NC-3 are excluded; every other redrawn state returns (an extreme lower bound on how much the whole list matters).
"full" reproduces the committed rule and must reproduce T2.14, T2.36 and T2.40 in table2_civicapi.csv. Post hoc. Usage: NC_MODE=B NC_SENS_OUT=/path python3 informed_nc_sensitivity.py
Original docstring follows.
Rebased (amendment v1.1) copy of run_scoring.py extended with the informed benchmark (county-remaining part) and Table 2 rows. run_scoring.py is untouched.
Same snapshot panel as the primary Table 1 run (sigma0 0.0908, shift table from NYT 2020 and 2024, NYT eevp as share counted, spread 0.06). Original docstring: Score Kalshi vs the count-only benchmark race by race and write Table 1 rows.
Usage: python3 run_scoring.py [--timing civicapi|ddhq] [--sigma0 0.06] [--shift loso2026|file:<csv>]
Provisional inputs (flagged in the output): sigma0, and the shift table when fit on 2026 (leave-one-state-out)."""
import argparse, json, os, sys
import numpy as np, pandas as pd
from common import RAW, ROOT
from kalshi_prices import load_market, race_markets
from timing import series_path, check_series
from benchmark import ShiftTable, prior_margin, prob_D
import informed_benchmark as IB
from scipy.stats import norm
from scipy.optimize import minimize
ap = argparse.ArgumentParser(); ap.add_argument("--timing", default="civicapi"); ap.add_argument("--sigma0", type=float, default=0.0908)
ap.add_argument("--shift", default="file:../data/inputs/shift_2020_24.csv"); ap.add_argument("--s-source", default="nyt", choices=["civic", "nyt"]); ap.add_argument("--boot", type=int, default=2000); ap.add_argument("--out", default="data/derived/scoring_informed"); ap.add_argument("--spread", type=float, default=0.06); ap.add_argument("--clip", type=float, default=0.001); ap.add_argument("--tuned2026", action="store_true"); ap.add_argument("--tag", default="")
a = ap.parse_args()
REDRAWN = {"AL", "CA", "FL", "LA", "NC", "OH", "TN", "TX", "UT"}  # amendment A10.3: states whose House district lines differ between the 2024 and 2026 elections (sources and data cross-check in docs/INFORMED.md)
OUT = os.environ["NC_SENS_OUT"]; os.makedirs(OUT, exist_ok=True)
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
    last_margin = g.m.iloc[-1]; p0, st0 = asof(mk, close)
    if np.isnan(p0) or st0 > 60: continue
    prev = close
    for _, x in g.iterrows():
        if x.t < close: prev = x.t; continue
        if x.t > mclose: break
        pm, st = asof(mk, x.t + pd.Timedelta(minutes=2)); pstale, _ = asof(mk, prev - pd.Timedelta(minutes=1)); pfresh, _ = asof(mk, x.t - pd.Timedelta(minutes=1))
        rows.append(dict(race_id=rid, state=r["key"][1], office=r["key"][0], win=win, t=x.t, prev_t=prev, s=x.s, m=x.m, last_margin=last_margin, p0=p0, p_mkt=pm, p_stale=pstale, p_fresh=pfresh))
        prev = x.t
P = pd.DataFrame(rows).dropna(subset=["p_mkt", "p_stale", "p_fresh"])
if a.tuned2026:  # robustness row 4: sigma0 and tau tuned on 2026 outcomes (leave-one-state-out tau, MLE sigma0)
    from scipy.stats import norm as _n
    from scipy.optimize import minimize_scalar as _m
    r0 = P.groupby("race_id").agg(p0=("p0", "first"), M=("last_margin", "first")); r0 = r0[(r0.p0 > .02) & (r0.p0 < .98)]
    zz = _n.ppf(r0.p0.values); a.sigma0 = float(_m(lambda sg: -(_n.logpdf(r0.M.values, sg * zz, sg)).sum(), bounds=(0.01, 0.5), method="bounded").x); a.shift = "loso2026"
# ---- shift table
def table_for(excl_state):
    d = P[(P.s > 0) & (P.state != excl_state)]
    return ShiftTable.fit(d.s.values, (d.last_margin - d.m).values)
if a.shift == "loso2026": tabs = {st: table_for(st) for st in P.state.unique()}
else:
    h = pd.read_csv(a.shift.split(":", 1)[1]); h = h[h.office != "president"]; fcol = "final_margin"; T = ShiftTable.fit(h.s.values, (h[fcol] - h.margin).values); tabs = {st: T for st in P.state.unique()}
P["p_bench"] = np.nan
for st, g in P.groupby("state"):
    mu0 = prior_margin(g.p0.values, a.sigma0); P.loc[g.index, "p_bench"] = prob_D(mu0, a.sigma0, g.m.values, g.s.values, tabs[st])
# ---- informed benchmark: county-remaining part (ballot-type order is not modelled, see docs/INFORMED.md)
CS = pd.read_parquet(f"{ROOT}/data/derived/county_series.parquet"); PR = pd.read_parquet(f"{ROOT}/data/derived/informed/nyt24_county.parquet")
def race_ctx(rid, key):
    off, post, dist = key
    d = PR[(PR.office == off) & (PR.postal == post)]
    if off == "H": d = d[d.district == (str(int(dist)) if dist and str(dist).isdigit() else "1")]
    c = CS[CS.race_id == rid]
    if d.empty or c.empty: return dict(ok=False, why="no 2024 file for this race")
    town = c.groupby("county").fips.apply(lambda x: x.isna().all()).mean() >= 0.5
    if town: d = d[d.level == "township"]; c = c[c.fips.isna()]; c = c.assign(key=c.county.map(IB.norm_name))
    else:
        lk = IB.county_name_lookup(d)  # amendment A6: civicAPI leaves fips empty on election night for Virginia independent cities and a few Minnesota counties; join those rows by normalized name
        c = c.assign(key=c.fips.where(c.fips.notna(), c.county.map(lk)))
    if d.empty: return dict(ok=False, why="no 2024 units")
    pri = IB.Prior(d, "town" if town else "county")
    c = c.assign(ix=c.key.map(pri.ix)); ts = np.sort(c.t.unique()); tsn = pd.DatetimeIndex(ts).as_unit("ns").asi8; ti = {pd.Timestamp(t): i for i, t in enumerate(ts)}; row_t = c.t.map(lambda t: ti[pd.Timestamp(t)]).values
    n = len(pri.keys); V = np.zeros((len(ts), n)); DR = np.zeros((len(ts), n)); PC = np.zeros((len(ts), n)); Ev = np.zeros(len(ts)); Ed = np.zeros(len(ts))
    m = c.ix.notna().values; ixm = c.ix.fillna(0).astype(int).values; vv = (c.D + c.R + c.O).values.astype(float); dd = (c.D - c.R).values.astype(float); pp = c.pct_reporting.fillna(0).values.astype(float)
    np.add.at(V, (row_t[m], ixm[m]), vv[m]); np.add.at(DR, (row_t[m], ixm[m]), dd[m])
    for i, j, p in zip(row_t[m], ixm[m], pp[m]): PC[i, j] = max(PC[i, j], p)
    np.add.at(Ev, row_t[~m], vv[~m]); np.add.at(Ed, row_t[~m], dd[~m])
    nreg = c.county.nunique(); matched = c[m].county.nunique(); mr = matched / max(nreg, 1); vc = pri.V0[np.unique(ixm[m])].sum() / pri.total if m.any() else 0.0
    split = False
    if off == "H" and m.any():  # turnout-ratio consistency of completed counties at the last snapshot (turnout only, no margins)
        i = len(ts) - 1; done = (PC[i] >= 99) & (V[i] > 0)
        if done.sum() >= 2:
            rr = V[i][done] / pri.V0[done]; med = IB.weighted_median(rr, pri.V0[done]); bad = (rr < .5 * med) | (rr > 2 * med); split = bool(pri.V0[done][bad].sum() / pri.V0[done].sum() >= .15)
    vcnt = V.sum(1) + Ev; unm = np.divide(Ev, vcnt, out=np.zeros_like(Ev), where=vcnt > 0); max_unm = float(unm.max()) if len(unm) else 0.0  # per-snapshot share of counted votes with no prior unit (diagnostic only, not in `ok`)
    ok = mr >= .95 and vc >= .95 and not split
    return dict(ok=ok, why="" if ok else f"match {mr:.2f} votecov {vc:.2f} split {split}", pri=pri, ti=ti, tsn=tsn, V=V, DR=DR, PC=PC, Ev=Ev, Ed=Ed, mr=mr, vc=vc, split=split, mode=pri.mode, max_unm=max_unm)
ctx = {}
for rid, g in P.groupby("race_id"):
    k = rm[rid]["key"]; ctx[rid] = race_ctx(rid, k)
# amendment A10.4: join snapshot times to county-series times as of (latest county-series time at or before the snapshot, tolerance 60 s); every exact-equality miss is logged
JI = np.full(len(P), -1); JLAG = np.full(len(P), np.nan); jm = []
for j, (idx, x) in enumerate(P.iterrows()):
    cx = ctx[x.race_id]
    if not cx["ok"]: continue
    tv = pd.Timestamp(x.t).value; k = int(np.searchsorted(cx["tsn"], tv, side="right")) - 1; lag = (tv - cx["tsn"][k]) / 1e9 if k >= 0 else np.nan
    JLAG[j] = lag
    if k >= 0 and lag <= 60: JI[j] = k
    if not (k >= 0 and lag == 0): jm.append(dict(race_id=x.race_id, state=x.state, t=x.t, nearest_earlier_county_time_lag_seconds=lag, resolved_by_asof_60s=bool(k >= 0 and lag <= 60)))
jm = pd.DataFrame(jm, columns=["race_id", "state", "t", "nearest_earlier_county_time_lag_seconds", "resolved_by_asof_60s"]); jm.to_csv(f"{OUT}/join_misses.csv", index=False)
JOIN = dict(rows_in_ok_races=int(sum(ctx[r]["ok"] for r in P.race_id)), exact_misses=int(len(jm)), asof60_misses=int((JI[[bool(ctx[r]["ok"]) for r in P.race_id]] < 0).sum()), max_lag_seconds=float(np.nanmax(JLAG)) if np.isfinite(JLAG).any() else None)
print("join", JOIN)
def inf_probs(A, B):
    out = np.full(len(P), np.nan); Mh = np.full(len(P), np.nan); sd = np.full(len(P), np.nan); R2 = np.full(len(P), np.nan); R1 = np.full(len(P), np.nan)
    for j, (idx, x) in enumerate(P.iterrows()):
        cx = ctx[x.race_id]
        if not cx["ok"]: continue
        i = JI[j]
        if i < 0: continue
        v = cx["V"][i]; mrg = np.divide(cx["DR"][i], v, out=np.zeros_like(v), where=v > 0); pri = cx["pri"]
        f = IB.forecast(v, mrg, cx["PC"][i], pri.V0, pri.m0, A, B, s_eevp=x.s, v_extra=cx["Ev"][i], d_extra=cx["Ed"][i])
        if f is None: continue
        Mh[j], sd[j] = f[0], f[1]; R2[j], R1[j] = f[2]["r2"], f[2]["r1"]
        mu0 = prior_margin(x.p0, a.sigma0); prec = 1 / a.sigma0 ** 2 + 1 / f[1] ** 2; mu = (mu0 / a.sigma0 ** 2 + f[0] / f[1] ** 2) / prec; out[j] = norm.cdf(mu * np.sqrt(prec))
    inf_probs.R2, inf_probs.R1 = R2, R1
    return out, Mh, sd
A0, B0 = IB.load_params()
pinf, Mh, sdh = inf_probs(A0, B0); R2a, R1a = inf_probs.R2.copy(), inf_probs.R1.copy()
P["inf_row"] = ~np.isnan(pinf); P["p_inf"] = np.where(P.inf_row, pinf, P.p_bench); P["M_hat"] = Mh; P["sd_hat"] = sdh
# variant tuned on 2026 outcomes: A, B refit by Gaussian MLE on the final 2026 margin (labelled; not the primary)
def nll2026(par):
    A, B = np.exp(par); _, M, S_ = inf_probs(A, B); k = ~np.isnan(M); z = (P.last_margin.values[k] - M[k]) / S_[k]; return float((0.5 * z ** 2 + np.log(S_[k])).mean())
r_ = minimize(nll2026, np.log([A0, B0]), method="Nelder-Mead", options=dict(xatol=2e-2, fatol=1e-5, maxiter=40)); At, Bt = np.exp(r_.x)
pt, _, _ = inf_probs(At, Bt); P["p_inf_t26"] = np.where(~np.isnan(pt), pt, P.p_bench)
P["inf_ok_race"] = P.race_id.map(lambda r: ctx[r]["ok"])

# ---- LOSO variant: for each state, refit (A, B) by Gaussian MLE on every other state's 2026 last downloaded margin (rows with an informed forecast), score that state.
# M_hat is held at the 2024-fitted A (lambda), only the two variance parameters are refit, so the refit is vectorised. Labelled tuned-on-other-states-2026.
P["R2"], P["R1"] = R2a, R1a
Fm = P.last_margin.values; Mhv = P.M_hat.values; okr = P.inf_row.values; stv = P.state.values
def sd_of(A, B, i): return np.sqrt(np.maximum(A * P.R2.values[i] + B * P.R1.values[i], IB.SD_FLOOR ** 2))
def nll_ab(par, i):
    A, B = np.exp(np.clip(par, -40, 5)); s_ = sd_of(A, B, i); z = (Fm[i] - Mhv[i]) / s_; return float((0.5 * z ** 2 + np.log(s_)).mean())
p_loso = np.full(len(P), np.nan); sd_loso = np.full(len(P), np.nan); AB = {}
for st in np.unique(stv):
    tr = np.where(okr & (stv != st))[0]; te = np.where(okr & (stv == st))[0]
    r_ = minimize(nll_ab, np.log([A0, B0]), args=(tr,), method="Nelder-Mead", options=dict(xatol=1e-2, fatol=1e-7, maxiter=200)); A_, B_ = np.exp(np.clip(r_.x, -40, 5)); AB[st] = (float(A_), float(B_))
    if len(te):
        s_ = sd_of(A_, B_, te); mu0 = prior_margin(P.p0.values[te], a.sigma0); prec = 1 / a.sigma0 ** 2 + 1 / s_ ** 2; mu = (mu0 / a.sigma0 ** 2 + Mhv[te] / s_ ** 2) / prec
        p_loso[te] = norm.cdf(mu * np.sqrt(prec)); sd_loso[te] = s_
P["p_inf_loso"] = np.where(okr, p_loso, P.p_bench); P["sd_loso"] = sd_loso
json.dump({k: dict(A=v[0], B=v[1]) for k, v in AB.items()}, open(f"{OUT}/loso_params.json", "w"), indent=1)
# ---- LOSO variant with a restricted calibration target (amendment A6): the calibration target 'last downloaded margin' is a final margin only if the count was nearly complete.
# Same procedure, but the rows used to fit (A, B) come only from races whose last NYT eevp is at least 0.95 and exclude California; every held-out state is still scored on all of its informed rows.
EEmax = EE.sort_values("t").groupby("race_id").eevp.last(); P["last_eevp"] = P.race_id.map(EEmax)
cal_ok = (P.last_eevp.values >= 0.95) & (P.state.values != "CA"); P["cal_target_ok"] = cal_ok
p_lc = np.full(len(P), np.nan); sd_lc = np.full(len(P), np.nan); AB_c = {}
for st in np.unique(stv):
    tr = np.where(okr & cal_ok & (stv != st))[0]; te = np.where(okr & (stv == st))[0]
    r_ = minimize(nll_ab, np.log([A0, B0]), args=(tr,), method="Nelder-Mead", options=dict(xatol=1e-2, fatol=1e-7, maxiter=200)); A_, B_ = np.exp(np.clip(r_.x, -40, 5)); AB_c[st] = (float(A_), float(B_))
    if len(te):
        s_ = sd_of(A_, B_, te); mu0 = prior_margin(P.p0.values[te], a.sigma0); prec = 1 / a.sigma0 ** 2 + 1 / s_ ** 2; mu = (mu0 / a.sigma0 ** 2 + Mhv[te] / s_ ** 2) / prec
        p_lc[te] = norm.cdf(mu * np.sqrt(prec)); sd_lc[te] = s_
P["p_inf_loso_cal"] = np.where(okr, p_lc, P.p_bench); P["sd_loso_cal"] = sd_lc
json.dump({k: dict(A=v[0], B=v[1]) for k, v in AB_c.items()}, open(f"{OUT}/loso_params_cal.json", "w"), indent=1)
def ll(p, win): q = np.where(win == "D", p, 1 - p); return -np.log(np.clip(q, a.clip, 1 - a.clip)), (1 - np.clip(q, 0, 1)) ** 2
# ---- amendment A10.1: count-only benchmark tuned leave-one-state-out on 2026 (sigma0 and a multiplier k on the frozen 2020/24 tau table), minimising mean race-level log loss over the other states' priced 10 to 90% races
h_ = pd.read_csv(a.shift.split(":", 1)[1]); h_ = h_[h_.office != "president"]; Tb = ShiftTable.fit(h_.s.values, (h_["final_margin"] - h_.margin).values)
SG = np.unique(np.round(np.r_[np.arange(.02, .1401, .005), 0.0908], 4)); KG = np.round(np.arange(.5, 3.001, .1), 2)
rids_ = P.race_id.values; ur_ = np.unique(rids_); ri_ = np.searchsorted(ur_, rids_); cnt_ = np.bincount(ri_); rst_ = P.groupby("race_id").state.first().reindex(ur_).values
def cl_prob(sg, k, rows=slice(None)): return prob_D(prior_margin(P.p0.values[rows], sg), sg, P.m.values[rows], P.s.values[rows], ShiftTable(Tb.s, Tb.tau * k))
prc_ = pd.Series(P.groupby("race_id").p0.first()).reindex(ur_).between(.1, .9).values  # tuning population = the scored population (poll-close price 10 to 90%), other states only
Lg = np.zeros((len(KG) * len(SG), len(ur_)))
for kk, k in enumerate(KG):
    for ss, sg in enumerate(SG): Lg[kk * len(SG) + ss] = np.bincount(ri_, weights=ll(cl_prob(sg, k), P.win.values)[0], minlength=len(ur_)) / cnt_
assert np.allclose(cl_prob(0.0908, 1.0), P.p_bench.values), "frozen benchmark not reproduced by the grid"
p_cl = np.full(len(P), np.nan); CLP = {}
for st in np.unique(stv):
    c_ = int(np.argmin(Lg[:, (rst_ != st) & prc_].mean(1))); sg, k = SG[c_ % len(SG)], KG[c_ // len(SG)]; CLP[st] = dict(sigma0=float(sg), k=float(k)); te = np.where(stv == st)[0]; p_cl[te] = cl_prob(sg, k, te)
P["p_bench_loso"] = p_cl; json.dump(CLP, open(f"{OUT}/loso_countonly_params.json", "w"), indent=1)
# ---- amendment A10.3: informed forecasts only for non-redrawn races; the (A, B) fit also drops redrawn House races. Rows without an informed forecast fall back to the LOSO-tuned count-only forecast (A10.1)
NCM = os.environ["NC_MODE"]; _dist = P.race_id.map(lambda r: str(int(rm[r]["key"][2])) if str(rm[r]["key"][2]).isdigit() else "").values; nc13 = (P.state.values == "NC") & (P.office.values == "H") & np.isin(_dist, ["1", "3"])
_other = P.state.isin(REDRAWN - {"NC"}).values
redr = ((P.office.values == "H") & P.state.isin(REDRAWN).values) if NCM == "full" else ((P.office.values == "H") & _other) | nc13 if NCM == "B" else nc13
print("NC mode", NCM, "excluded House snapshots", int(redr.sum()), "NC-1/NC-3 snapshots", int(nc13.sum()), "NC races", sorted(set(P.race_id[nc13]))); okx = okr & ~redr; P["inf_row_x"] = okx; P["redrawn_house"] = redr
p_lx = np.full(len(P), np.nan); sd_lx = np.full(len(P), np.nan); AB_x = {}
for st in np.unique(stv):
    tr = np.where(okx & (stv != st))[0]; te = np.where(okx & (stv == st))[0]
    r_ = minimize(nll_ab, np.log([A0, B0]), args=(tr,), method="Nelder-Mead", options=dict(xatol=1e-2, fatol=1e-7, maxiter=200)); A_, B_ = np.exp(np.clip(r_.x, -40, 5)); AB_x[st] = (float(A_), float(B_))
    if len(te):
        s_ = sd_of(A_, B_, te); mu0 = prior_margin(P.p0.values[te], a.sigma0); prec = 1 / a.sigma0 ** 2 + 1 / s_ ** 2; mu = (mu0 / a.sigma0 ** 2 + Mhv[te] / s_ ** 2) / prec; p_lx[te] = norm.cdf(mu * np.sqrt(prec)); sd_lx[te] = s_
P["p_inf_loso_x"] = np.where(okx, p_lx, P.p_bench_loso); P["p_inf_loso_o"] = np.where(okr, p_loso, P.p_bench_loso)  # _x: redrawn House races excluded; _o: pre-exclusion informed rows, count-only-LOSO fallback
json.dump({k: dict(A=v[0], B=v[1]) for k, v in AB_x.items()}, open(f"{OUT}/loso_params_x.json", "w"), indent=1)
# ---- amendment A13.1: matched tuning. (A, B) tuned leave-one-state-out on race-level log loss (clip a.clip) over the priced 10 to 90% informed rows of the other states (redrawn House excluded), the objective and population used for the count-only comparator
priced_row = ((P.p0.values >= .1) & (P.p0.values <= .9)); winv = P.win.values
def nll_race(par, i):
    A, B = np.exp(np.clip(par, -40, 5)); s_ = sd_of(A, B, i); mu0 = prior_margin(P.p0.values[i], a.sigma0); prec = 1 / a.sigma0 ** 2 + 1 / s_ ** 2; mu = (mu0 / a.sigma0 ** 2 + Mhv[i] / s_ ** 2) / prec
    l = ll(norm.cdf(mu * np.sqrt(prec)), winv[i])[0]; rr = ri_[i]; u, inv = np.unique(rr, return_inverse=True); return float((np.bincount(inv, weights=l) / np.bincount(inv)).mean())
p_lm = np.full(len(P), np.nan); AB_m = {}
for st in np.unique(stv):
    tr = np.where(okx & priced_row & (stv != st))[0]; te = np.where(okx & (stv == st))[0]
    r_ = minimize(nll_race, np.log(AB_x[st]), args=(tr,), method="Nelder-Mead", options=dict(xatol=1e-2, fatol=1e-7, maxiter=200)); A_, B_ = np.exp(np.clip(r_.x, -40, 5)); AB_m[st] = (float(A_), float(B_))
    if len(te):
        s_ = sd_of(A_, B_, te); mu0 = prior_margin(P.p0.values[te], a.sigma0); prec = 1 / a.sigma0 ** 2 + 1 / s_ ** 2; mu = (mu0 / a.sigma0 ** 2 + Mhv[te] / s_ ** 2) / prec; p_lm[te] = norm.cdf(mu * np.sqrt(prec))
P["p_inf_loso_m"] = np.where(okx, p_lm, P.p_bench_loso); json.dump({k: dict(A=v[0], B=v[1]) for k, v in AB_m.items()}, open(f"{OUT}/loso_params_matched.json", "w"), indent=1)
for c in ["bench", "inf", "inf_t26", "inf_loso", "inf_loso_cal", "bench_loso", "inf_loso_x", "inf_loso_o", "inf_loso_m", "mkt", "stale", "fresh"]:
    P[f"ll_{c}"], P[f"br_{c}"] = ll(P[f"p_{c}"].values, P.win.values)
P.to_csv(f"{OUT}/snapshots.csv", index=False)
pd.DataFrame([dict(race_id=r, state=rm[r]["key"][1], office=rm[r]["key"][0], district=rm[r]["key"][2], ok=c["ok"], why=c["why"], match_rate=c.get("mr"), vote_cov=c.get("vc"), split_suspect=c.get("split"), mode=c.get("mode"), max_unmatched_vote_share_any_snapshot=c.get("max_unm")) for r, c in ctx.items()]).to_csv(f"{OUT}/race_match.csv", index=False)
# calibration of the three informed variants on the informed rows
cal = []
for nm, sdv in [("primary_2024_fit", P.sd_hat.values), ("in_sample_2026", None), ("loso_2026", P.sd_loso.values), ("loso_2026_restricted_target", P.sd_loso_cal.values)]:
    if sdv is None: continue
    z = (Fm[okr] - Mhv[okr]) / sdv[okr]; cal.append(dict(variant=nm, rows=int(okr.sum()), races=int(P[okr].race_id.nunique()), z_sd=float(z.std()), z_mean=float(z.mean()), cover90=float((np.abs(z) < 1.645).mean()), cover50=float((np.abs(z) < 0.6745).mean())))
    kk = okr & cal_ok; z = (Fm[kk] - Mhv[kk]) / sdv[kk]; cal.append(dict(variant=nm + "_on_complete_noCA_rows", rows=int(kk.sum()), races=int(P[kk].race_id.nunique()), z_sd=float(z.std()), z_mean=float(z.mean()), cover90=float((np.abs(z) < 1.645).mean()), cover50=float((np.abs(z) < 0.6745).mean())))
for nm_, sdv_, msk_ in [("loso_2026_redrawn_excluded", sd_lx, okx)]:
    z = (Fm[msk_] - Mhv[msk_]) / sdv_[msk_]; cal.append(dict(variant=nm_, rows=int(msk_.sum()), races=int(P[msk_].race_id.nunique()), z_sd=float(z.std()), z_mean=float(z.mean()), cover90=float((np.abs(z) < 1.645).mean()), cover50=float((np.abs(z) < 0.6745).mean())))
    kk = msk_ & cal_ok; z = (Fm[kk] - Mhv[kk]) / sdv_[kk]; cal.append(dict(variant=nm_ + "_on_complete_noCA_rows", rows=int(kk.sum()), races=int(P[kk].race_id.nunique()), z_sd=float(z.std()), z_mean=float(z.mean()), cover90=float((np.abs(z) < 1.645).mean()), cover50=float((np.abs(z) < 0.6745).mean())))
for nm, c in [("informed_loso_redrawn_excluded_on_its_rows", "inf_loso_x")]:
    cal.append(dict(variant="logloss_on_informed_rows_x_" + nm, rows=int(okx.sum()), ll=float(P[f"ll_{c}"][okx].mean()), br=float(P[f"br_{c}"][okx].mean())))
for nm, c in [("count_only_frozen_on_x_rows", "bench"), ("count_only_loso_on_x_rows", "bench_loso"), ("market_on_x_rows", "mkt")]:
    cal.append(dict(variant="logloss_on_informed_rows_x_" + nm, rows=int(okx.sum()), ll=float(P[f"ll_{c}"][okx].mean()), br=float(P[f"br_{c}"][okx].mean())))
for nm, c in [("count_only", "bench"), ("informed_primary", "inf"), ("informed_in_sample_2026", "inf_t26"), ("informed_loso", "inf_loso"), ("informed_loso_restricted_target", "inf_loso_cal"), ("market", "mkt")]:
    cal.append(dict(variant="logloss_on_informed_rows_" + nm, rows=int(okr.sum()), ll=float(P[f"ll_{c}"][okr].mean()), br=float(P[f"br_{c}"][okr].mean())))
pd.DataFrame(cal).to_csv(f"{OUT}/calibration_informed_rows.csv", index=False); print(pd.DataFrame(cal).round(4).to_string())
pd.concat([pd.cut(pd.Series(P[f"p_{k}"][okr].values), [0, .05, .2, .4, .6, .8, .95, 1.0], include_lowest=True).pipe(lambda b: pd.DataFrame(dict(b=b, p=P[f"p_{k}"][okr].values, w=(P.win[okr] == "D").values)).groupby("b", observed=True).agg(n=("p", "size"), mean_p=("p", "mean"), freq_D=("w", "mean")).reset_index().assign(model=k)) for k in ["bench", "inf", "inf_loso"]]).to_csv(f"{OUT}/reliability_2026_informed_rows.csv", index=False)
# ---- race level
def race_tab(P):
    g = P.groupby("race_id"); R = g.agg(state=("state", "first"), office=("office", "first"), n=("t", "size"), p0=("p0", "first"), win=("win", "first"), inf_ok=("inf_ok_race", "first"), inf_rows=("inf_row", "mean"))
    for c in ["ll", "br"]:
        for k in ["bench", "inf", "inf_t26", "inf_loso", "inf_loso_cal", "bench_loso", "inf_loso_x", "inf_loso_o", "inf_loso_m", "mkt", "stale", "fresh"]: R[f"{c}_{k}"] = g[f"{c}_{k}"].mean()
    for tag, base in [("", "inf"), ("_t26", "inf_t26"), ("_loso", "inf_loso"), ("_losocal", "inf_loso_cal"), ("_vs_count", "bench")]:
        R[f"gap_ll{tag}"] = R[f"ll_{base}"] - R.ll_mkt; R[f"gap_br{tag}"] = R[f"br_{base}"] - R.br_mkt
        R[f"gap_ll_stale{tag}"] = R[f"ll_{base}"] - R.ll_stale; R[f"gap_br_stale{tag}"] = R[f"br_{base}"] - R.br_stale
        R[f"gap_ll_fresh{tag}"] = R[f"ll_{base}"] - R.ll_fresh; R[f"gap_br_fresh{tag}"] = R[f"br_{base}"] - R.br_fresh
    P_ = P; R["inf_ok_x"] = g.apply(lambda d: bool(d.inf_ok_race.iloc[0]) and not d.redrawn_house.iloc[0]); R["any_inf_snap"] = g.inf_row.max(); R["redrawn_house"] = g.redrawn_house.first()
    for tag, base in [("_cl", "bench_loso"), ("_lx", "inf_loso_x"), ("_lo", "inf_loso_o"), ("_lm", "inf_loso_m")]:
        for sfx, ref in [("", "mkt"), ("_stale", "stale")]: R[f"gap_ll{sfx}{tag}"] = R[f"ll_{base}"] - R[f"ll_{ref}"]; R[f"gap_br{sfx}{tag}"] = R[f"br_{base}"] - R[f"br_{ref}"]
    R["gain_ll_lx_vs_cl"] = R.ll_bench_loso - R.ll_inf_loso_x; R["gain_br_lx_vs_cl"] = R.br_bench_loso - R.br_inf_loso_x; R["gain_ll_lx_vs_frozen"] = R.ll_bench - R.ll_inf_loso_x; R["gain_br_lx_vs_frozen"] = R.br_bench - R.br_inf_loso_x; R["gain_ll_lm_vs_cl"] = R.ll_bench_loso - R.ll_inf_loso_m; R["gain_br_lm_vs_cl"] = R.br_bench_loso - R.br_inf_loso_m; R["gain_ll_lo_vs_cl"] = R.ll_bench_loso - R.ll_inf_loso_o; R["gain_br_lo_vs_cl"] = R.br_bench_loso - R.br_inf_loso_o
    for k in ["inf", "inf_loso", "inf_loso_cal", "inf_t26"]: R[f"gain_ll_{k}"] = R.ll_bench - R[f"ll_{k}"]; R[f"gain_br_{k}"] = R.br_bench - R[f"br_{k}"]  # positive: informed scores better than count-only
    return R
R = race_tab(P); R.to_csv(f"{OUT}/races.csv")
rng = np.random.default_rng(20261215)
def boot(R, col):
    st = R.state.values; us = np.unique(st); idx = {u: np.where(st == u)[0] for u in us}; v = R[col].values; est = v.mean(); bs = []
    for _ in range(a.boot):
        pick = rng.choice(us, len(us)); ii = np.concatenate([idx[u] for u in pick]); bs.append(v[ii].mean())
    return est, np.percentile(bs, 2.5), np.percentile(bs, 97.5)
def boot_trim(R, trimcol, valcol, k=5):
    """Mean of valcol after dropping the k races with the largest trimcol; the trim is redone inside every state resample (as in v1.1 run_scoring.py)."""
    st = R.state.values; us = np.unique(st); idx = {u: np.where(st == u)[0] for u in us}; t = R[trimcol].values; v = R[valcol].values
    def f(ii): keep = np.argsort(t[ii])[:-k]; return v[ii][keep].mean()
    est = f(np.arange(len(R))); bs = [f(np.concatenate([idx[u] for u in rng.choice(us, len(us))])) for _ in range(a.boot)]
    return est, np.percentile(bs, 2.5), np.percentile(bs, 97.5)
mid = R[(R.p0 >= .1) & (R.p0 <= .9)]; mo = mid[mid.inf_ok]
rows_t = []; REC = []
def rec(row, d, vl, vb, trimcol=None, k=5):
    t = d[trimcol].values if trimcol else np.full(len(d), np.nan); dropped = np.zeros(len(d), bool)
    if trimcol: dropped[np.argsort(t)[-k:]] = True
    REC.append(pd.DataFrame(dict(row=row, race_id=d.index.values, state=d.state.values, ll_value=d[vl].values, br_value=d[vb].values, trim_key=t, dropped_in_point_estimate=dropped)))
def add(row, name, d, cl="gap_ll", cb="gap_br", note=""):
    if len(d) < 5: rows_t.append(dict(row=row, sample=name, races=len(d), note=note)); return
    rec(row, d, cl, cb); l = boot(d, cl); b = boot(d, cb); rows_t.append(dict(row=row, sample=name, races=len(d), ll_gap=l[0], ll_lo=l[1], ll_hi=l[2], br_gap=b[0], br_lo=b[1], br_hi=b[2], note=note))
def add_trim(row, name, d, trimcol, vl, vb, note="", k=5):
    rec(row, d, vl, vb, trimcol, k); l = boot_trim(d, trimcol, vl, k); b = boot_trim(d, trimcol, vb, k); rows_t.append(dict(row=row, sample=name, races=len(d) - k, ll_gap=l[0], ll_lo=l[1], ll_hi=l[2], br_gap=b[0], br_lo=b[1], br_hi=b[2], note=note))
FAIL = "2024-fitted informed benchmark FAILS 2026 calibration: not a finding"
add("T2.1", "Priced 10 to 90%: market lead over 2024-fitted informed benchmark (total)", mid, note=FAIL)
add("T2.2", "Same, stale bound (net of speed)", mid, "gap_ll_stale", "gap_br_stale", note=FAIL)
add_trim("T2.3", "Same as T2.1 without the five largest-gap races (trim redone in each resample)", mid, "gap_ll", "gap_ll", "gap_br", note=FAIL)
add_trim("T2.4", "Same as T2.2 without the five largest-gap races (stale bound; trim on the total gap)", mid, "gap_ll", "gap_ll_stale", "gap_br_stale", note=FAIL)
add("T2.fresh", "Same, fresh bound", mid, "gap_ll_fresh", "gap_br_fresh", note=FAIL)
add("T2.5", "All races, total", R, note=FAIL)
add("T2.6", "informed_ok races only (priced 10 to 90%): lead over 2024-fitted informed, total", mo, note=FAIL)
add("T2.7", "Same, stale bound", mo, "gap_ll_stale", "gap_br_stale", note=FAIL)
add("T2.8", "Same races, lead over count-only, total", mo, "gap_ll_vs_count", "gap_br_vs_count", note="informed_ok races")
add("T2.9", "Same races, lead over count-only, stale bound", mo, "gap_ll_stale_vs_count", "gap_br_stale_vs_count", note="informed_ok races")
add("T2.10", "2024-fitted informed minus count-only, log loss improvement (positive = informed better), priced 10 to 90%", mid, "gain_ll_inf", "gain_br_inf", note=FAIL)
add("T2.12", "IN-SAMPLE variant (A, B refit on all 2026 last downloaded margins): total, priced 10 to 90%", mid, "gap_ll_t26", "gap_br_t26", note=f"in-sample, tuned on 2026 outcomes; A={At:.3g} B={Bt:.5f}")
add("T2.13", "IN-SAMPLE variant: stale bound", mid, "gap_ll_stale_t26", "gap_br_stale_t26", note="in-sample, tuned on 2026 outcomes")
N_ = "LOSO: (A, B) refit on other states' 2026 last downloaded margins; M_hat uses the 2024-fitted lambda"
add("T2.14", "LOSO variant: market lead over informed benchmark, total, priced 10 to 90%", mid, "gap_ll_loso", "gap_br_loso", note=N_)
add("T2.15", "LOSO variant: stale bound (net of speed)", mid, "gap_ll_stale_loso", "gap_br_stale_loso", note=N_)
add_trim("T2.16", "LOSO variant: total, without the five largest-gap races (trim redone in each resample)", mid, "gap_ll_loso", "gap_ll_loso", "gap_br_loso", note=N_)
add_trim("T2.17", "LOSO variant: stale bound, without the five largest-gap races (trim on the total LOSO gap)", mid, "gap_ll_loso", "gap_ll_stale_loso", "gap_br_stale_loso", note=N_)
add("T2.18", "LOSO variant: fresh bound", mid, "gap_ll_fresh_loso", "gap_br_fresh_loso", note=N_)
add("T2.19", "LOSO, informed_ok races only: lead over LOSO informed benchmark, total", mo, "gap_ll_loso", "gap_br_loso", note=N_)
add("T2.20", "LOSO, informed_ok races only: stale bound", mo, "gap_ll_stale_loso", "gap_br_stale_loso", note=N_)
add_trim("T2.21", "LOSO, informed_ok races only: total, without the five largest-gap races", mo, "gap_ll_loso", "gap_ll_loso", "gap_br_loso", note=N_)
add_trim("T2.22", "LOSO, informed_ok races only: stale bound, without the five largest-gap races", mo, "gap_ll_loso", "gap_ll_stale_loso", "gap_br_stale_loso", note=N_)
add_trim("T2.23", "Same informed_ok races vs COUNT-ONLY: total, without the five largest count-only gaps", mo, "gap_ll_vs_count", "gap_ll_vs_count", "gap_br_vs_count", note="count-only comparator on the same races")
add_trim("T2.24", "Same informed_ok races vs COUNT-ONLY: stale bound, without the five largest count-only gaps", mo, "gap_ll_vs_count", "gap_ll_stale_vs_count", "gap_br_stale_vs_count", note="count-only comparator on the same races")
add("T2.25", "LOSO informed minus count-only: log loss improvement (positive = informed better), priced 10 to 90%", mid, "gain_ll_inf_loso", "gain_br_inf_loso", note=N_)
add("T2.26", "LOSO informed minus count-only improvement, informed_ok races", mo, "gain_ll_inf_loso", "gain_br_inf_loso", note=N_)
add("T2.27", "LOSO informed minus count-only improvement, all informed_ok races (any price)", R[R.inf_ok], "gain_ll_inf_loso", "gain_br_inf_loso", note=N_)
N_C = "LOSO with calibration target restricted to races with last NYT eevp >= 0.95, California excluded (A6); (A, B) differ, M_hat identical"
add("T2.28", "LOSO restricted-target variant: market lead over informed benchmark, total, priced 10 to 90%", mid, "gap_ll_losocal", "gap_br_losocal", note=N_C)
add("T2.29", "LOSO restricted-target variant: stale bound (net of speed)", mid, "gap_ll_stale_losocal", "gap_br_stale_losocal", note=N_C)
add_trim("T2.30", "LOSO restricted-target variant: stale bound, without the five largest-gap races (trim on the total gap)", mid, "gap_ll_losocal", "gap_ll_stale_losocal", "gap_br_stale_losocal", note=N_C)
add("T2.31", "LOSO restricted-target informed minus count-only: log loss improvement (positive = informed better), priced 10 to 90%", mid, "gain_ll_inf_loso_cal", "gain_br_inf_loso_cal", note=N_C)
add("T2.32", "LOSO restricted-target informed minus count-only improvement, all informed_ok races (any price)", R[R.inf_ok], "gain_ll_inf_loso_cal", "gain_br_inf_loso_cal", note=N_C)
# ---- rows added by amendment A10 (ids T2.33 onward; earlier ids keep their definition and are not reused)
mx = mid[mid.inf_ok_x]; ALLX = R[R.inf_ok_x]
N1 = "A10.1: count-only tuned LOSO on 2026 (sigma0, tau multiplier); fallback rows use it too"; N3 = N_ + "; redrawn House states excluded (A10.3), (A, B) refit without them"
add("T2.33", "Priced 10 to 90%: market lead over count-only benchmark tuned leave-one-state-out, total", mid, "gap_ll_cl", "gap_br_cl", note=N1)
add("T2.34", "Same, stale bound", mid, "gap_ll_stale_cl", "gap_br_stale_cl", note=N1)
add_trim("T2.35", "Same as T2.33 without the five largest-gap races (trim redone in each resample)", mid, "gap_ll_cl", "gap_ll_cl", "gap_br_cl", note=N1)
add("T2.36", "Priced 10 to 90%: market lead over informed LOSO benchmark (redrawn House excluded, count-only LOSO fallback), total", mid, "gap_ll_lx", "gap_br_lx", note=N3)
add("T2.37", "Same, stale bound", mid, "gap_ll_stale_lx", "gap_br_stale_lx", note=N3)
add_trim("T2.38", "Same as T2.36 without the five largest-gap races (trim redone in each resample)", mid, "gap_ll_lx", "gap_ll_lx", "gap_br_lx", note=N3)
add_trim("T2.39", "Same, stale bound, without the five largest-gap races (trim on the total gap)", mid, "gap_ll_lx", "gap_ll_stale_lx", "gap_br_stale_lx", note=N3)
add("T2.40", "HEADLINE: informed LOSO minus count-only LOSO, log loss improvement (positive = informed better), priced 10 to 90%", mid, "gain_ll_lx_vs_cl", "gain_br_lx_vs_cl", note=N3 + "; count-only tuned the same way (A10.1)")
add("T2.41", "informed_ok races (redrawn House excluded), priced: market lead over frozen count-only, total", mx, "gap_ll_vs_count", "gap_br_vs_count", note="same races as T2.45; frozen count-only")
add("T2.42", "Same races, stale bound, frozen count-only", mx, "gap_ll_stale_vs_count", "gap_br_stale_vs_count", note="frozen count-only")
add("T2.43", "Same races: market lead over count-only LOSO, total", mx, "gap_ll_cl", "gap_br_cl", note=N1)
add("T2.44", "Same races: market lead over count-only LOSO, stale bound", mx, "gap_ll_stale_cl", "gap_br_stale_cl", note=N1)
add("T2.45", "Same races: market lead over informed LOSO, total", mx, "gap_ll_lx", "gap_br_lx", note=N3)
add("T2.46", "Same races: market lead over informed LOSO, stale bound", mx, "gap_ll_stale_lx", "gap_br_stale_lx", note=N3)
add_trim("T2.47", "Same races: market lead over informed LOSO, total, without the five largest-gap races", mx, "gap_ll_lx", "gap_ll_lx", "gap_br_lx", note=N3)
add_trim("T2.48", "Same races: market lead over count-only LOSO, total, trimmed on the count-only LOSO gaps", mx, "gap_ll_cl", "gap_ll_cl", "gap_br_cl", note=N1)
add("T2.49", "Same races: informed LOSO minus count-only LOSO improvement (positive = informed better)", mx, "gain_ll_lx_vs_cl", "gain_br_lx_vs_cl", note=N3 + "; count-only tuned the same way")
add("T2.50", "Same races: informed LOSO minus FROZEN count-only improvement", mx, "gain_ll_lx_vs_frozen", "gain_br_lx_vs_frozen", note=N3)
add("T2.51", "All informed_ok races (redrawn House excluded), any price: informed LOSO minus count-only LOSO improvement", ALLX, "gain_ll_lx_vs_cl", "gain_br_lx_vs_cl", note=N3)
add("T2.52", "Priced 10 to 90%, redrawn House NOT excluded: informed LOSO minus count-only LOSO improvement (pre-exclusion informed rows, same-tuned fallback)", mid, "gain_ll_lo_vs_cl", "gain_br_lo_vs_cl", note=N_ + "; A10.1 only")
add("T2.53", "Priced 10 to 90%, redrawn House NOT excluded: market lead over informed LOSO, total (same-tuned fallback)", mid, "gap_ll_lo", "gap_br_lo", note=N_ + "; A10.1 only")
N_M = "A13.1 matched tuning: informed (A, B) tuned LOSO on race-level log loss over priced informed rows of other states (redrawn House excluded); count-only tuned LOSO on the same objective"
add("T2.54", "Matched tuning, priced 10 to 90%: market lead over informed LOSO (A, B tuned on race log loss), total", mid, "gap_ll_lm", "gap_br_lm", note=N_M)
add("T2.55", "Matched tuning, priced 10 to 90%: informed minus count-only LOSO improvement (positive = informed better)", mid, "gain_ll_lm_vs_cl", "gain_br_lm_vs_cl", note=N_M)
add("T2.56", "Matched tuning, same 43 informed_ok priced races: market lead over informed LOSO, total", mx, "gap_ll_lm", "gap_br_lm", note=N_M)
add("T2.57", "Matched tuning, same 43 races: informed minus count-only LOSO improvement", mx, "gain_ll_lm_vs_cl", "gain_br_lm_vs_cl", note=N_M)
pd.concat(REC).to_csv(f"{OUT}/race_gaps_table2.csv", index=False)
T2 = pd.DataFrame(rows_t); T2.to_csv(f"{OUT}/table2_civicapi_nc.csv", index=False); T2.to_csv(f"{OUT}/table2.csv", index=False)
json.dump(dict(timing=a.timing, sigma0=a.sigma0, shift=a.shift, clip=a.clip, A=A0, B=B0, A_in_sample_2026=At, B_in_sample_2026=Bt, informed_ok_races=int(R.inf_ok.sum()), informed_ok_races_after_redistricting_exclusion=int(R.inf_ok_x.sum()), redrawn_house_races_in_panel=int(R.redrawn_house.sum()), join=JOIN, count_only_loso_params=CLP, priced91=dict(n=int(len(mid)), informed_ok=int(mid.inf_ok.sum()), any_informed_snapshot=int((mid.inf_rows > 0).sum()), informed_ok_after_exclusion=int(mid.inf_ok_x.sum()), redrawn_house=int(mid.redrawn_house.sum())), all_races=dict(informed_ok=int(R.inf_ok.sum()), any_informed_snapshot=int((R.inf_rows > 0).sum())), n_races=int(len(R)), n_snapshots=int(len(P)), inf_row_share=float(P.inf_row.mean())), open(f"{OUT}/run.json", "w"), indent=1)
print(open(f"{OUT}/run.json").read()); print(T2.drop(columns=["note"]).round(3).to_string())
