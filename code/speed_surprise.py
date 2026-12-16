"""A18: surprise regression. Does the Kalshi D-market price respond to a count batch before the earliest public clock e_k showed it?
Inputs: trade prints (data/raw/kalshi/trades), earliest_clock_snapshots.csv (events, e_k), scoring_civicapi/snapshots.csv (frozen count-only benchmark),
scoring_informed_civicapi/snapshots.csv (informed benchmark). Design fixed in docs/AMENDMENTS.md A18 before any trade was fetched.
Event-level table (contains trade-derived prices) goes to the scratch directory, never the repo. Repo outputs are aggregated coefficients only.
Usage: python3 speed_surprise.py [--boot 2000] [--perms 1000] [--scratch DIR]"""
import argparse, glob, gzip, json, os
import numpy as np, pandas as pd
from scipy.stats import norm
from common import RAW, ROOT
from kalshi_prices import race_markets
from timing import series_path, check_series
from benchmark import ShiftTable, prior_margin, prob_D
ap = argparse.ArgumentParser(); ap.add_argument("--boot", type=int, default=2000); ap.add_argument("--perms", type=int, default=1000); ap.add_argument("--scratch", default=os.path.expanduser("(local audit file, not published)")); a = ap.parse_args()
os.makedirs(a.scratch, exist_ok=True); DER = f"{ROOT}/data/derived"
SIG0 = 0.0908; MINLIQ = 50
WINS = [(-30, -10), (-10, -2), (-2, 0), (0, 2), (2, 10), (10, 30)]; GRID = list(range(-10, 11)); NAMES = ["civ", "nyt", "min"]
# ------------------------------------------------------------ events and surprises
D = pd.read_csv(f"{DER}/earliest_clock_snapshots.csv", parse_dates=["t", "prev_t", "e", "lb", "nyt_first"], date_format="ISO8601")
for c in ["t", "prev_t", "e", "nyt_first"]: D[c] = pd.to_datetime(D[c], utc=True)
P = pd.read_csv(f"{DER}/scoring_civicapi/snapshots.csv", parse_dates=["t", "prev_t"], date_format="ISO8601"); P["t"] = pd.to_datetime(P.t, utc=True)
S = check_series(pd.read_parquet(series_path("civicapi"))); S["t"] = pd.to_datetime(S.t, utc=True)
EE = pd.read_parquet(f"{DER}/nyt_eevp_2026.parquet"); EE["t"] = pd.to_datetime(EE.t, utc=True)
h = pd.read_csv(f"{ROOT}/data/inputs/shift_2020_24.csv"); h = h[h.office != "president"]; TAB = ShiftTable.fit(h.s.values, (h.final_margin - h.margin).values)
Sx = {rid: g.sort_values("t").drop_duplicates("t").set_index("t") for rid, g in S.groupby("race_id")}; Ex = {rid: g.sort_values("t") for rid, g in EE.groupby("race_id")}
def bench_at(rid, ts, p0):
    """frozen count-only benchmark at civicAPI snapshot time ts of race rid (same recipe as run_scoring.py); share counted 0 if ts is not a snapshot (poll close)."""
    mu0 = prior_margin(np.array([p0]), SIG0)
    g = Sx[rid]
    if ts not in g.index: return float(prob_D(mu0, SIG0, np.array([0.0]), np.array([0.0]), TAB)[0])
    x = g.loc[ts]; tot = x.D + x.R + x.O; m = (x.D - x.R) / tot if tot > 0 else 0.0
    e = Ex[rid]; i = e.t.searchsorted(ts, side="right") - 1; s = float(e.eevp.iloc[i]) if i >= 0 else 0.0
    return float(prob_D(mu0, SIG0, np.array([m]), np.array([s]), TAB)[0])
bb = []
for r in D.itertuples(): bb.append(bench_at(r.race_id, r.prev_t, r.p0))
D["b_before"] = bb; D["b_after_re"] = [bench_at(r.race_id, r.t, r.p0) for r in D.itertuples()]
chk = np.abs(D.b_after_re - D.p_bench); print("benchmark recompute vs panel p_bench: max abs diff", float(chk.max()), "events", len(D), flush=True)
assert chk.max() < 1e-9, "benchmark recomputation does not match the panel"
D["s_cnt"] = D.p_bench - D.b_before
I = pd.read_csv(f"{DER}/scoring_informed_civicapi/snapshots.csv", usecols=["race_id", "t", "p_inf", "inf_row", "inf_ok_race"]); I["t"] = pd.to_datetime(I.t, utc=True)
Ik = I.set_index(["race_id", "t"])
pi_after = Ik.reindex(pd.MultiIndex.from_arrays([D.race_id, D.t])); pi_before = Ik.reindex(pd.MultiIndex.from_arrays([D.race_id, D.prev_t]))
ok = (pi_after.inf_row.values == True) & (pi_after.inf_ok_race.values == True) & (pi_before.inf_row.values == True)
D["s_inf"] = np.where(ok, pi_after.p_inf.values - pi_before.p_inf.values, np.nan)
D = D.sort_values(["race_id", "t"]).reset_index(drop=True)
D["s_next_cnt"] = D.groupby("race_id").s_cnt.shift(-1); D["s_next_inf"] = D.groupby("race_id").s_inf.shift(-1)
# other count-change times per race (any civicAPI or NYT rise in D+R)
chg = {}
for rid, g in S.groupby("race_id"):
    g = g.sort_values("t"); c = np.maximum.accumulate((g.D + g.R).values.astype(float)); up = np.r_[False, np.diff(c) > 0]; chg[rid] = list(g.t.values[up])
N = pd.read_parquet(f"{DER}/nyt_eevp_2026.parquet") if False else None
import speed_common as sc
NV = sc.nyt_votes()
for rid, g in NV.groupby("race_id"):
    g = g.sort_values("t"); c = np.maximum.accumulate((g.D + g.R).values.astype(float)); up = np.r_[False, np.diff(c) > 0]; chg.setdefault(rid, []); chg[rid] += list(g.t.values[up])
chg = {k: np.sort(np.array(v, dtype="datetime64[ns]")) for k, v in chg.items()}
# ------------------------------------------------------------ trades
rm = race_markets(); meta = {rid: json.load(open(f"{RAW}/civicapi/race/{rid}.json")) for rid in D.race_id.unique()}
TR = {}; cov_rows = []
for rid in D.race_id.unique():
    if rid not in rm: continue
    f = f"{RAW}/kalshi/trades/{rm[rid]['tD']}.json.gz"
    if not os.path.exists(f): continue
    d = json.load(gzip.open(f)); rows = {}
    for pg in d["pages"]:
        for t in json.loads(pg)["trades"]: rows[t["trade_id"]] = (t["created_time"], float(t["yes_price_dollars"]), float(t["count_fp"]))
    if not rows: TR[rid] = None; continue
    df = pd.DataFrame(rows.values(), columns=["t", "p", "c"]); df["ts"] = pd.to_datetime(df.t, utc=True, format="ISO8601").astype("datetime64[us, UTC]").astype("int64") / 1e6
    df = df.sort_values("ts").reset_index(drop=True); df["pc"] = (df.p * df.c).cumsum(); df["cc"] = df.c.cumsum(); df["n"] = np.arange(1, len(df) + 1)
    TR[rid] = dict(ts=df.ts.values, pc=np.r_[0, df.pc.values], cc=np.r_[0, df.cc.values], p=df.p.values, c=df.c.values, pcl=pd.Timestamp(meta[rid]["polls_close"]).timestamp())
liquid = {}
for rid, T in TR.items():
    liquid[rid] = bool(T is not None and (T["ts"] >= T["pcl"]).sum() >= MINLIQ)
D["has_trades"] = D.race_id.map(lambda r: TR.get(r) is not None); D["liquid"] = D.race_id.map(lambda r: liquid.get(r, False))
def vw(T, lo, hi):
    """volume-weighted price and trade count of prints with lo <= created < hi"""
    i, j = np.searchsorted(T["ts"], [lo, hi], side="left")
    if j <= i: return np.nan, 0
    return (T["pc"][j] - T["pc"][i]) / (T["cc"][j] - T["cc"][i]), j - i
def asof(T, t):
    i = np.searchsorted(T["ts"], t, side="right") - 1
    if i < 0: return np.nan, np.nan
    sec = np.floor(T["ts"][i]); j0 = np.searchsorted(T["ts"], sec, side="left"); return (T["pc"][i + 1] - T["pc"][j0]) / (T["cc"][i + 1] - T["cc"][j0]), T["ts"][i]
feat = {}
for name in NAMES:
    E = {"civ": D.t, "nyt": D.nyt_first, "min": D.e}[name]; Es = (E.astype("datetime64[us, UTC]").astype("int64") / 1e6).where(E.notna()).values
    cols = {}
    for k in range(len(D)):
        rid = D.race_id.iat[k]; T = TR.get(rid); Ek = Es[k]
        r = {}
        if T is not None and Ek == Ek and liquid[rid]:
            b, tb = asof(T, Ek - 1800); r["base"] = b if (b == b and tb >= Ek - 1800 - 7200) else np.nan
            for lo, hi in WINS: r[f"w{lo}_{hi}"], r[f"n{lo}_{hi}"] = vw(T, Ek + 60 * lo, Ek + 60 * hi)
            for tau in GRID: r[f"a{tau}"] = asof(T, Ek + 60 * tau)[0]
            r["apre"] = asof(T, Ek - 1)[0]; r["a30"] = asof(T, Ek + 1800)[0]
        for kk, v in r.items(): cols.setdefault(kk, np.full(len(D), np.nan))[k] = v
    F = pd.DataFrame(cols); F.insert(0, "E", E.values); feat[name] = F
    # isolated: no other count change within 10 min either side of E, excluding the event's own t_k and n_k
    iso = np.zeros(len(D), bool)
    for k in range(len(D)):
        if E.isna().iat[k]: continue
        ch = chg.get(D.race_id.iat[k], np.array([], "datetime64[ns]")); e0 = np.datetime64(E.iat[k].tz_convert("UTC").tz_localize(None), "ns"); lo, hi = e0 - np.timedelta64(10, "m"), e0 + np.timedelta64(10, "m")
        w = ch[(ch >= lo) & (ch <= hi)]; own = [np.datetime64(D.t.iat[k].tz_convert("UTC").tz_localize(None), "ns")]
        if D.nyt_first.notna().iat[k]: own.append(np.datetime64(D.nyt_first.iat[k].tz_convert("UTC").tz_localize(None), "ns"))
        iso[k] = not any(x not in own for x in w)
    F["isolated"] = iso
D.to_pickle(f"{a.scratch}/events_base.pkl"); pd.to_pickle(feat, f"{a.scratch}/events_feat.pkl")
print("events", len(D), "races with trades", int(D.drop_duplicates("race_id").has_trades.sum()), "liquid races", int(D.drop_duplicates("race_id").liquid.sum()), "liquid events", int(D.liquid.sum()), flush=True)
# ------------------------------------------------------------ estimation
states = sorted(D.state.unique()); sidx = {s: i for i, s in enumerate(states)}; G = len(states)
rng = np.random.default_rng(20261218)
def fe(race, st, x, y):
    """race fixed effects slope, per-state sufficient stats; returns beta, se (state-clustered, CR1), n, races, states, Sxy(G), Sxx(G)"""
    race = np.asarray(race); st = np.asarray(st); x = np.asarray(x, float); y = np.asarray(y, float)
    m = np.isfinite(x) & np.isfinite(y); race, st, x, y = race[m], st[m], x[m], y[m]
    if len(x) == 0: return None
    u, inv = np.unique(race, return_inverse=True); n = np.bincount(inv); keep = n[inv] >= 2
    if keep.sum() < 3: return None
    race, st, x, y, inv = race[keep], st[keep], x[keep], y[keep], inv[keep]; u, inv = np.unique(race, return_inverse=True); n = np.bincount(inv)
    xd = x - (np.bincount(inv, x) / n)[inv]; yd = y - (np.bincount(inv, y) / n)[inv]
    sxx = (xd * xd).sum()
    if sxx <= 0: return None
    b = (xd * yd).sum() / sxx; e = yd - b * xd; s_i = np.array([sidx[v] for v in st])
    Sxy = np.bincount(s_i, xd * yd, G); Sxx = np.bincount(s_i, xd * xd, G); sc_ = np.bincount(s_i, xd * e, G); g = int((np.bincount(s_i, minlength=G) > 0).sum())
    se = np.sqrt((sc_ ** 2).sum() * g / max(g - 1, 1)) / sxx
    return dict(beta=b, se=se, n=int(len(x)), races=int(len(u)), states=g, Sxy=Sxy, Sxx=Sxx)
def draws(B): return rng.multinomial(G, np.ones(G) / G, size=B).astype(float)
CNT = draws(a.boot)
def bci(r):
    bs = CNT @ r["Sxy"] / (CNT @ r["Sxx"]); return np.percentile(bs, [2.5, 97.5])
def samples(Dm, F, stype):
    """boolean masks: all, large (top tercile |s| over liquid events of this surprise type), isolated, p10_90"""
    s = Dm["s_" + stype]; lq = Dm.liquid & s.notna(); thr = np.nanpercentile(np.abs(s[lq]), 200 / 3) if lq.sum() else np.inf
    base = lq & F["E"].notna()
    dt = (Dm.t - Dm.nyt_first).dt.total_seconds()  # A20.3: civicAPI save time minus NYT time, seconds
    return {"all": base, "large": base & (np.abs(s) >= thr), "isolated": base & F["isolated"], "p10_90": base & (Dm.p0 >= .1) & (Dm.p0 <= .9),
            "clocks_coincide": base & (dt.abs() < 60), "civ_trails_nyt_5min": base & (dt >= 300)}
reg = []; prof = []; share = []; cache = {}
for stype in ["cnt", "inf"]:
    for name in NAMES:
        F = feat[name]; msk = samples(D, F, stype)
        for sname, m in msk.items():
            if sname == "p10_90" and name != "min": continue
            d = D[m]; Fm = F[m]; res = {}
            outs = {f"w{lo}_{hi}": (f"vwap [{lo},{hi}) min", lo, hi, "window") for lo, hi in WINS}; outs.update({f"a{t}": (f"as-of at {t:+d} min", t, t, "asof") for t in GRID}); outs["apre"] = ("as-of at e_k minus 1 s", -0.0167, -0.0167, "asof"); outs["a30"] = ("as-of at +30 min", 30, 30, "asof")
            for col, (lab, lo, hi, kind) in outs.items():
                y = Fm[col] - Fm["base"]; r = fe(d.race_id, d.state, d["s_" + stype], y)
                if r is None: continue
                res[col] = r; lo_, hi_ = bci(r)
                reg.append(dict(kind="main", surprise=stype, clock=name, sample=sname, outcome=col, label=lab, tau_lo=lo, tau_hi=hi, beta=r["beta"], se_cluster=r["se"], boot_lo=lo_, boot_hi=hi_, n_events=r["n"], n_races=r["races"], n_states=r["states"]))
                prof.append(dict(surprise=stype, clock=name, sample=sname, kind=kind, tau_lo=lo, tau_hi=hi, beta=r["beta"], boot_lo=lo_, boot_hi=hi_, n_events=r["n"], n_races=r["races"]))
            cache[(stype, name, sname)] = (d, Fm)
            # share before e_k, VWAP and as-of versions (common sample inside the pair)
            for lab, c1, c2 in [("vwap [-2,0) over [+10,+30)", "w-2_0", "w10_30"), ("as-of e_k-1s over as-of +30", "apre", "a30")]:
                if c1 not in res and c2 not in res: continue
                if c1.startswith("w"): both = Fm[c1].notna() & Fm[c2].notna() & Fm["base"].notna()
                else: both = Fm[c1].notna() & Fm[c2].notna() & Fm["base"].notna()
                dd, FF = d[both], Fm[both]; r1 = fe(dd.race_id, dd.state, dd["s_" + stype], FF[c1] - FF["base"]); r2 = fe(dd.race_id, dd.state, dd["s_" + stype], FF[c2] - FF["base"])
                if r1 is None or r2 is None: continue
                b1 = CNT @ r1["Sxy"] / (CNT @ r1["Sxx"]); b2 = CNT @ r2["Sxy"] / (CNT @ r2["Sxx"]); den_bad = float((b2 <= 0).mean()); ok_ = b2 > 0
                ratio = b1[ok_] / b2[ok_]; lo_, hi_ = np.percentile(ratio, [2.5, 97.5]) if ok_.sum() > 100 else (np.nan, np.nan)
                share.append(dict(kind="share_pre", surprise=stype, clock=name, sample=sname, ratio=lab, share=r1["beta"] / r2["beta"], boot_lo=lo_, boot_hi=hi_, beta_num=r1["beta"], beta_den=r2["beta"], share_draws_nonpos_den=den_bad, identified=bool(den_bad <= .05 and r2["beta"] > 0), n_events=r1["n"], n_races=r1["races"]))
# ------------------------------------------------------------ placebos
def perm_stats(Dm, Fm, stype, nperm):
    """placebo 1: surprises permuted across the events of the same race (all liquid events), full outcome set recomputed"""
    out = {}; race = Dm.race_id.values; ok = np.isfinite(Dm["s_" + stype].values); groups = [np.where((race == r) & ok)[0] for r in np.unique(race[ok])]
    cols = [c for c in ["w-30_-10", "w-10_-2", "w-2_0", "w0_2", "w2_10", "w10_30", "apre", "a30"]]; Y = {c: (Fm[c] - Fm["base"]).values for c in cols}; sv = Dm["s_" + stype].values
    obs = {}
    for it in range(nperm + 1):
        x = sv.copy()
        if it > 0:
            for g in groups: x[g] = x[rng.permutation(g)]
        for c in cols:
            r = fe(Dm.race_id.values, Dm.state.values, x, Y[c])
            if r is not None: out.setdefault(c, []).append(r["beta"])
    return {c: np.array(v) for c, v in out.items()}
for stype in ["cnt", "inf"]:
    d, Fm = cache[(stype, "min", "all")]; ps = perm_stats(d.reset_index(drop=True), Fm.reset_index(drop=True), stype, a.perms)
    for c, v in ps.items():
        obs = v[0]; pl = v[1:]; reg.append(dict(kind="placebo_shuffle", surprise=stype, clock="min", sample="all", outcome=c, beta=obs, boot_lo=np.percentile(pl, 2.5), boot_hi=np.percentile(pl, 97.5), se_cluster=pl.std(), perm_mean=pl.mean(), perm_p_ge=float((np.abs(pl) >= abs(obs)).mean()), n_events=len(d)))
# placebo 2: leads from the next batch
for stype in ["cnt", "inf"]:
    for name in NAMES:
        for sname in ["all", "isolated"]:
            d, Fm = cache[(stype, name, sname)]; xnext = d["s_next_" + stype]
            for col in ["w-30_-10", "w-10_-2", "w-2_0", "w0_2", "w2_10", "w10_30", "apre", "a30"]:
                r = fe(d.race_id, d.state, xnext, Fm[col] - Fm["base"])
                if r is None: continue
                lo_, hi_ = bci(r); reg.append(dict(kind="placebo_lead", surprise=stype, clock=name, sample=sname, outcome=col, beta=r["beta"], se_cluster=r["se"], boot_lo=lo_, boot_hi=hi_, n_events=r["n"], n_races=r["races"], n_states=r["states"]))
# ------------------------------------------------------------ coverage
cv = []
for stype in ["cnt", "inf"]:
    for name in NAMES:
        F = feat[name]; msk = samples(D, F, stype)["all"]; d = D[msk]; Fm = F[msk]
        row = dict(surprise=stype, clock=name, events_total=int(D["s_" + stype].notna().sum()), liquid_events=int((D.liquid & D["s_" + stype].notna()).sum()), liquid_races=int(D[D.liquid & D["s_" + stype].notna()].race_id.nunique()), events_with_clock_and_base=int(Fm.base.notna().sum()), regression_events=int(d[Fm.base.notna()].groupby("race_id").race_id.transform("size").ge(2).sum()), regression_races=int((d[Fm.base.notna()].groupby("race_id").size() >= 2).sum()))
        for lo, hi in WINS:
            n = Fm[f"n{lo}_{hi}"]; row[f"ev_ge1_[{lo},{hi})"] = int(((n >= 1) & Fm.base.notna()).sum()); row[f"ev_ge3_[{lo},{hi})"] = int(((n >= 3) & Fm.base.notna()).sum())
        cv.append(row)
cvd = pd.DataFrame(cv); race_n = D.drop_duplicates("race_id"); cvd["markets_fetched"] = len(TR); cvd["markets_with_any_trade"] = int(race_n.has_trades.sum()); cvd["markets_liquid_ge50"] = int(race_n.liquid.sum()); cvd["panel_races"] = len(race_n)
cvd.to_csv(f"{DER}/surprise_coverage.csv", index=False)
# ------------------------------------------------------------ speed share of the lead (A18.9)
clip = 0.001; q = lambda p, w: np.where(w == "D", p, 1 - p); ll = lambda p, w: -np.log(np.clip(q(p, w), clip, 1 - clip))
sp = []
Lr = D[(D.p0 >= .1) & (D.p0 <= .9)].copy(); Lr["ll_b"] = ll(Lr.p_bench.values, Lr.win.values); Lr["ll_m"] = ll(Lr.p_mkt.values, Lr.win.values)
for stype in ["cnt", "inf"]:
    Ls = Lr[Lr["s_" + stype].notna()].reset_index(drop=True); rid_u, rinv = np.unique(Ls.race_id.values, return_inverse=True); st_of = np.array([sidx[s] for s in Ls.groupby("race_id").state.first().reindex(rid_u).values])
    for name in NAMES:
        d, Fm = cache[(stype, name, "all")]; ok = Fm["apre"].notna() & Fm["base"].notna() & Fm["a30"].notna(); r = fe(d.race_id[ok], d.state[ok], d["s_" + stype][ok], (Fm["apre"] - Fm["base"])[ok])
        if r is None: continue
        sv = Ls["s_" + stype].values
        def lead(beta, idx_races, trim):
            pcf = np.clip(Ls.p_mkt.values - beta * sv, 0.001, 0.999); lm = ll(pcf, Ls.win.values); gap_a = (Ls.ll_b - Ls.ll_m).values; gap_c = Ls.ll_b.values - lm
            ra = np.bincount(rinv, gap_a) / np.bincount(rinv); rc = np.bincount(rinv, gap_c) / np.bincount(rinv)
            ia = np.asarray(idx_races)
            if trim: o = np.argsort(ra[ia]); ia = ia[o[:-trim]]
            return ra[ia].mean(), rc[ia].mean()
        for tlab, trim in [("row 1 type", 0), ("row 3 type (five largest-gap races dropped, re-chosen in each draw)", 5)]:
            all_r = np.arange(len(rid_u)); la, lc = lead(r["beta"], all_r, trim); by_state = {g: np.where(st_of == g)[0] for g in range(G)}; bsh = []; bla = []; blc = []
            for b in range(a.boot):
                pick = rng.integers(0, G, G); idx = np.concatenate([by_state[g] for g in pick if len(by_state[g])]);
                cnts = np.bincount(pick, minlength=G).astype(float); bsr = (cnts @ r["Sxy"]) / (cnts @ r["Sxx"]); x, y = lead(bsr, idx, trim); bla.append(x); blc.append(y); bsh.append((x - y) / x if x > 0 else np.nan)
            bsh = np.array(bsh); sp.append(dict(surprise=stype, clock=name, sample=tlab, beta_pre=r["beta"], beta_pre_lo=float(np.percentile((lambda c: (c @ r["Sxy"]) / (c @ r["Sxx"]))(CNT), 2.5)), beta_pre_hi=float(np.percentile((lambda c: (c @ r["Sxy"]) / (c @ r["Sxx"]))(CNT), 97.5)),
                lead=la, lead_lo=np.nanpercentile(bla, 2.5), lead_hi=np.nanpercentile(bla, 97.5), lead_no_pre_response=lc, lead_cf_lo=np.nanpercentile(blc, 2.5), lead_cf_hi=np.nanpercentile(blc, 97.5),
                speed_share=(la - lc) / la, share_lo=np.nanpercentile(bsh, 2.5), share_hi=np.nanpercentile(bsh, 97.5), share_draws_nan=float(np.isnan(bsh).mean()), races=int(len(rid_u) - trim), snapshots=int(len(Ls)), states_in_races=int(len(set(st_of)))))
# ------------------------------------------------------------ write
R = pd.DataFrame(reg + share); R.to_csv(f"{DER}/surprise_regression.csv", index=False)
PF = pd.DataFrame(prof); PF.to_csv(f"{DER}/surprise_profile.csv", index=False); SPD = pd.DataFrame(sp); SPD["status"] = "ceiling artifact, do not quote"; SPD.to_csv(f"{DER}/surprise_speed_share.csv", index=False)  # A20.2
pd.set_option("display.width", 250, "display.max_columns", 40)
print(cvd.T.to_string()); print(pd.DataFrame(share).round(3).to_string()); print(pd.DataFrame(sp).round(3).to_string())
