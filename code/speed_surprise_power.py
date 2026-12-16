"""A20.1 / A20.2: power of the A18 surprise regression, by injecting a known pre-clock response into the trade prints.
Reads the event table written by speed_surprise.py (scratch dir, events_base.pkl) and the raw trade files. For every liquid race and every event k it adds
theta x B0 x s_k to each print in [e_k - L min, e_k + 120 s) (B0 = 0.175, the +30 minute as-of coefficient; clipped to [0.001, 0.999]), recomputes the as-of
prices at e_k - 1 s and e_k - 30 min, reruns the race-fixed-effects regression of (as-of e_k-1s minus base) on the count-only surprise and records detection
by bootstrap-t over 4,000 state resamples (two-sided 5 percent; naive z recorded). Also: effective sample size, concentration of identifying variance, the ceiling of the
share-of-lead rescoring (A18.9) at several beta_pre. Output data/derived/surprise_power.csv. Usage: python3 speed_surprise_power.py [--scratch DIR] [--draws 4000]"""
import argparse, gzip, json, os
import numpy as np, pandas as pd
from common import RAW, ROOT
from kalshi_prices import race_markets
ap = argparse.ArgumentParser(); ap.add_argument("--scratch", default=os.path.expanduser("~/surprise_scratch")); ap.add_argument("--draws", type=int, default=4000); a = ap.parse_args()
DER = f"{ROOT}/data/derived"; B0 = 0.175; MINLIQ = 50
D = pd.read_pickle(f"{a.scratch}/events_base.pkl"); rm = race_markets()
def tsec(x): return (x.astype("datetime64[us, UTC]").astype("int64") / 1e6)
Es = tsec(D.e).values; S = D.s_cnt.values; race = D.race_id.values
TR = {}
for rid in D.race_id.unique():
    f = f"{RAW}/kalshi/trades/{rm[rid]['tD']}.json.gz" if rid in rm else None
    if not f or not os.path.exists(f): continue
    d = json.load(gzip.open(f)); rows = {}
    for pg in d["pages"]:
        for t in json.loads(pg)["trades"]: rows[t["trade_id"]] = (t["created_time"], float(t["yes_price_dollars"]), float(t["count_fp"]))
    if not rows: continue
    df = pd.DataFrame(rows.values(), columns=["t", "p", "c"]); df["ts"] = tsec(pd.to_datetime(df.t, utc=True, format="ISO8601")); df = df.sort_values("ts").reset_index(drop=True)
    pcl = pd.Timestamp(json.load(open(f"{RAW}/civicapi/race/{rid}.json"))["polls_close"]).timestamp()
    TR[rid] = (df.ts.values, df.p.values, df.c.values, pcl)
LQ = {rid: bool((t[0] >= t[3]).sum() >= MINLIQ) for rid, t in TR.items()}
def prep(ts, p, c): return ts, np.r_[0, np.cumsum(p * c)], np.r_[0, np.cumsum(c)]
def asof(T, t):
    ts, pc, cc = T; i = np.searchsorted(ts, t, side="right") - 1
    if i < 0: return np.nan, np.nan
    j0 = np.searchsorted(ts, np.floor(ts[i]), side="left"); return (pc[i + 1] - pc[j0]) / (cc[i + 1] - cc[j0]), ts[i]
states = sorted(D.state.unique()); GI = {s: i for i, s in enumerate(states)}; G = len(states)
W = np.random.default_rng(20261220).multinomial(G, np.ones(G) / G, size=a.draws).astype(float)
def fe(rc, st, x, y):
    m = np.isfinite(x) & np.isfinite(y); rc, st, x, y = rc[m], st[m], x[m], y[m]
    u, inv = np.unique(rc, return_inverse=True); n = np.bincount(inv); k = n[inv] >= 2; rc, st, x, y = rc[k], st[k], x[k], y[k]
    u, inv = np.unique(rc, return_inverse=True); n = np.bincount(inv); xd = x - (np.bincount(inv, x) / n)[inv]; yd = y - (np.bincount(inv, y) / n)[inv]
    b = (xd * yd).sum() / (xd * xd).sum(); e = yd - b * xd; si = np.array([GI[v] for v in st])
    Sxy = np.bincount(si, xd * yd, G); Sxx = np.bincount(si, xd * xd, G); sc = np.bincount(si, xd * e, G); g = int((np.bincount(si, minlength=G) > 0).sum())
    return dict(beta=b, se=np.sqrt((sc ** 2).sum() * g / (g - 1)) / (xd * xd).sum(), Sxy=Sxy, Sxx=Sxx, n=len(x))
def features(TRo):
    base = np.full(len(D), np.nan); apre = base.copy(); a30 = base.copy()
    for rid, T in TRo.items():
        if not LQ.get(rid): continue
        for k in np.where(race == rid)[0]:
            if not np.isfinite(Es[k]): continue
            b, tb = asof(T, Es[k] - 1800); base[k] = b if (b == b and tb >= Es[k] - 1800 - 7200) else np.nan; apre[k] = asof(T, Es[k] - 1)[0]; a30[k] = asof(T, Es[k] + 1800)[0]
    return base, apre, a30
def run(theta, L, persist=False):
    TRo = {}
    for rid, (ts, p, c, pcl) in TR.items():
        p2 = p.copy()
        if LQ[rid] and theta:
            for k in np.where((race == rid) & np.isfinite(S) & np.isfinite(Es))[0]:
                i, j = np.searchsorted(ts, [Es[k] - 60 * L, Es[k] + 120], side="left")
                if persist: j = len(ts)
                p2[i:j] += theta * B0 * S[k]
        TRo[rid] = prep(ts, np.clip(p2, 0.001, 0.999), c)
    base, apre, a30 = features(TRo); m = D.liquid.values & np.isfinite(S) & np.isfinite(base)
    r = fe(race[m], D.state.values[m], S[m], (apre - base)[m]); r30 = fe(race[m], D.state.values[m], S[m], (a30 - base)[m])
    b = (W @ r["Sxy"]) / (W @ r["Sxx"]); num = (W * (r["Sxy"][None, :] - b[:, None] * r["Sxx"][None, :]) ** 2).sum(1); se = np.sqrt(num * G / (G - 1)) / (W @ r["Sxx"])
    c = np.quantile((b - r["beta"]) / se, 0.975); zt = b / se
    return dict(kind="power", theta=theta, lead_min=L, persistent=persist, beta_apre=r["beta"], se_apre=r["se"], power_bootstrap_t=float((zt > c).mean()), power_naive_z196=float((zt > 1.96).mean()), beta_a30=r30["beta"], share_asof=r["beta"] / r30["beta"], n_events=r["n"])
rows = [run(0, 3)]
for L in (1, 3, 10):
    for th in (0.1, 0.25, 0.5, 0.75, 1.0): rows.append(run(th, L)); print(rows[-1], flush=True)
for th in (0.25, 0.5, 1.0): rows.append(run(th, 3, True))
P = pd.DataFrame(rows)
# minimum detectable share at 80 percent power (interpolated on theta, and in realised coefficient and share of the +30 response)
for L in (1, 3, 10):
    q = P[(P.lead_min == L) & (~P.persistent) & (P.theta > 0)].sort_values("theta")
    if q.power_bootstrap_t.max() >= 0.8:
        th = float(np.interp(0.8, q.power_bootstrap_t, q.theta)); co = float(np.interp(0.8, q.power_bootstrap_t, q.beta_apre))
        rows.append(dict(kind="mde_80pct", lead_min=L, theta=th, beta_apre=co, share_asof=co / B0))
    else: rows.append(dict(kind="mde_80pct", lead_min=L, theta=np.nan, note="power below 0.8 at theta = 1"))
# concentration of identifying variance
m = D.liquid.values & np.isfinite(S); base0, apre0, a300 = features({r: prep(*t[:3]) for r, t in TR.items()}); m &= np.isfinite(base0)
d = D[m].reset_index(drop=True); xd = d.s_cnt - d.groupby("race_id").s_cnt.transform("mean"); w = xd ** 2; w = w[d.groupby("race_id").race_id.transform("size") >= 2]; dd = d.loc[w.index]
rows.append(dict(kind="concentration", n_events=len(w), n_eff=float(w.sum() ** 2 / (w ** 2).sum()), top1pct_share=float(w.sort_values(ascending=False).iloc[:int(len(w) * .01)].sum() / w.sum()), top5pct_share=float(w.sort_values(ascending=False).iloc[:int(len(w) * .05)].sum() / w.sum()), top10pct_share=float(w.sort_values(ascending=False).iloc[:int(len(w) * .1)].sum() / w.sum()),
    races_half=int((w.groupby(dd.race_id).sum().sort_values(ascending=False).cumsum() / w.sum() < .5).sum() + 1), races=int(dd.race_id.nunique()), states_half=int((w.groupby(dd.state).sum().sort_values(ascending=False).cumsum() / w.sum() < .5).sum() + 1), states=int(dd.state.nunique()),
    **{f"state_share_{s}": float(w[dd.state == s].sum() / w.sum()) for s in ["TX", "NC", "FL"]}, median_abs_s=float(d.s_cnt.abs().median()), p90_abs_s=float(d.s_cnt.abs().quantile(.9))))
# ceiling of the share-of-lead rescoring (A18.9): row 1 and row 3 type lead rescored with beta_pre x s removed, all of the pre-clock response at beta
clip = 0.001; ll = lambda p, w: -np.log(np.clip(np.where(w == "D", p, 1 - p), clip, 1 - clip))
Lr = D[(D.p0 >= .1) & (D.p0 <= .9) & D.s_cnt.notna()].reset_index(drop=True); rid_u, rinv = np.unique(Lr.race_id.values, return_inverse=True)
def lead(beta, trim):
    pcf = np.clip(Lr.p_mkt.values - beta * Lr.s_cnt.values, .001, .999); ga = ll(Lr.p_bench.values, Lr.win.values) - ll(Lr.p_mkt.values, Lr.win.values); gc = ll(Lr.p_bench.values, Lr.win.values) - ll(pcf, Lr.win.values)
    ra = np.bincount(rinv, ga) / np.bincount(rinv); rc = np.bincount(rinv, gc) / np.bincount(rinv); o = np.argsort(ra); keep = o[:-trim] if trim else o
    return (ra[keep].mean() - rc[keep].mean()) / ra[keep].mean()
for bt in (0.0072, 0.055, 0.175, 1.0): rows.append(dict(kind="lead_ceiling", beta_apre=bt, share_row1=lead(bt, 0), share_row3=lead(bt, 5), n_events=len(Lr), races=len(rid_u)))
pd.DataFrame(rows).to_csv(f"{DER}/surprise_power.csv", index=False); pd.set_option("display.width", 250, "display.max_columns", 30); print(pd.DataFrame(rows).round(3).to_string())
