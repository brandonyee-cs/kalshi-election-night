"""A9d (option B): quiet-window lower bound on the information part of the lead. A count event is a civicAPI snapshot or NYT update that raises the statewide D+R count of any race
in the state (running maximum). A panel snapshot is quiet(prev, X) if no event in the state falls in (t - X, t], quiet(next, X) if none falls in [t, t + X] (X = 30, 60 minutes).
Lead = benchmark log loss minus market log loss (market at t + 2 min, as in row 1), race mean over the race's quiet snapshots, mean over the 91 priced races with at least one.
Also reported on the same races: lead over all snapshots, lead over the non-quiet snapshots, and cap on speed = all-snapshot lead minus quiet lead (valid only if the information lead per snapshot is the
same inside and outside quiet windows). State bootstrap (2,000 draws); the trimmed rows drop the five races with the largest gap, re-chosen in each draw, under two named keys (trim_key all: all-snapshot gap; quiet: quiet-snapshot gap). Output data/derived/quiet_window.csv."""
import numpy as np, pandas as pd
from common import ROOT
import speed_common as sc
P = sc.panel(); S = sc.civic_state(); N = sc.nyt_votes(); st_of = sc.state_of(S.race_id.unique())
ev = {}
for rid, s in S.groupby("race_id"):
    c = np.maximum.accumulate(s.DR.values.astype(float)); up = np.r_[c[0] > 0, np.diff(c) > 0]; ev.setdefault(st_of[rid], []).append(s.t.values[up])
for rid, n in N.groupby("race_id"):
    if rid not in st_of: continue
    c = np.maximum.accumulate((n.D + n.R).values.astype(float)); up = np.r_[False, np.diff(c) > 0]; ev.setdefault(st_of[rid], []).append(n.t.values[up])
ev = {k: np.sort(np.concatenate([x.astype("datetime64[ns]") for x in v])) for k, v in ev.items()}
mid = P[(P.p0 >= .1) & (P.p0 <= .9)].copy(); mid["gap"] = mid.ll_bench - mid.ll_mkt; tn = mid.t.values.astype("datetime64[ns]")
def n_in(st, lo, hi):  # events in the half-open window [lo, hi]
    e = ev[st]; return np.searchsorted(e, hi, side="right") - np.searchsorted(e, lo, side="left")
for X in (30, 60):
    d = np.timedelta64(X, "m"); eps = np.timedelta64(1, "ns")
    mid[f"quiet_prev{X}"] = [n_in(s, t - d + eps, t) == 0 for s, t in zip(mid.state, tn)]
    mid[f"quiet_next{X}"] = [n_in(s, t, t + d + np.timedelta64(2, "m")) == 0 for s, t in zip(mid.state, tn)]
mid.to_csv(f"{ROOT}/data/derived/quiet_window_snapshots.csv", index=False)
rng = np.random.default_rng(20261218); out = []
def stats(df, flag, trim):
    a = df.groupby("race_id").gap.mean().rename("all"); qq = df[df[flag]].groupby("race_id").gap.mean().rename("quiet"); nq = df[~df[flag]].groupby("race_id").gap.mean().rename("nonquiet")
    R = pd.concat([a, qq, nq, df.groupby("race_id").state.first(), df[df[flag]].groupby("race_id").size().rename("nq")], axis=1).dropna(subset=["quiet"]); return R
for flag in [f"quiet_{w}{X}" for w in ("prev", "next") for X in (30, 60)]:
    R = stats(mid, flag, 0)
    for trim, key in [(0, "none"), (5, "all"), (5, "quiet")]:  # trim key (A15.2): drop the 5 races with the largest all-snapshot gap ("all") or the largest quiet-snapshot gap ("quiet")
        st = R.state.values; us = np.unique(st); ix = {u: np.where(st == u)[0] for u in us}; kc = {"all": "all", "quiet": "quiet", "none": "all"}[key]
        def f(ii, ret_nq=False):
            r = R.iloc[ii]; keep = np.argsort(r[kc].values)[:-trim] if trim else np.arange(len(r)); r = r.iloc[keep]
            if ret_nq: return int(r.nq.sum()), len(r)
            return np.array([r.quiet.mean(), r["all"].mean(), r["all"].mean() - r.quiet.mean(), r.nonquiet.mean()])
        est = f(np.arange(len(R))); nq, nr = f(np.arange(len(R)), True); bs = np.array([f(np.concatenate([ix[u] for u in rng.choice(us, len(us))])) for _ in range(2000)])
        lo, hi = np.nanpercentile(bs, 2.5, axis=0), np.nanpercentile(bs, 97.5, axis=0)
        for k, nm in enumerate(["lead on quiet snapshots", "lead on all snapshots of the same races", "all minus quiet (not a 95 percent upper bound on the speed share: its interval is wider than the total)", "lead on non-quiet snapshots (races with both)"]):
            out.append(dict(role=("bounds lag and absorption, not speed" if "prev" in flag else "information lower bound"), window=flag, trim=trim, trim_key=key, measure=nm, races=nr, quiet_snapshots=nq, value=est[k], lo=lo[k], hi=hi[k]))
O = pd.DataFrame(out); O.to_csv(f"{ROOT}/data/derived/quiet_window.csv", index=False); pd.set_option("display.width", 250)
print(O.round(3).to_string(index=False)); print({c: int(mid[c].sum()) for c in mid.columns if c.startswith("quiet")}, len(mid))
