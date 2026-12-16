"""A9c (option A): earliest-clock rescoring. For each civicAPI snapshot k of the 91 priced races whose statewide D+R fraction rises (running maximum),
 n_k = first NYT update whose fraction >= f_{k-1} + 0.5 (f_k - f_{k-1}); nb_k = the NYT update just before it (last one not showing the change);
 e_k = min(t_k, n_k) is the earliest clock showing the change; lb_k = max(t_{k-1}, nb_k) is the latest time a clock still did not show it.
Market scored at e_k - r - 1 minutes (earliest-clock bound, r = residual lag on the faster clock: 0, 2, 5, 10) and at lb_k - r - 1 (latest-non-showing bound).
Fractions: civicAPI D+R over its last value, NYT D+R over its value at civicAPI's last snapshot. Benchmark at snapshot time as in Table 1; variant rebuilds it on the NYT clock
(NYT D-R over NYT total votes, NYT eevp, both as of e_k) with the frozen sigma0 and pooled shift table. Rows: races priced 10 to 90 (row 1 type) and five largest gaps dropped, re-chosen in each draw (row 3 type).
Output data/derived/earliest_clock.csv; per-snapshot panel earliest_clock_snapshots.csv."""
import numpy as np, pandas as pd
from common import ROOT
from kalshi_prices import load_market, race_markets
from benchmark import ShiftTable, prior_margin, prob_D
import speed_common as sc
P = sc.panel(); S = sc.civic_state(); N = sc.nyt_votes(); rm = race_markets(); mk = {rid: load_market(rm[rid]["tD"], 0.06) for rid in P.race_id.unique()}
SIG0 = 0.0908; h = pd.read_csv(f"{ROOT}/data/inputs/shift_2020_24.csv"); h = h[h.office != "president"]; TAB = ShiftTable.fit(h.s.values, (h.final_margin - h.margin).values)
rows = []
for rid, g in P.groupby("race_id"):
    s = S[S.race_id == rid].reset_index(drop=True); cc = np.maximum.accumulate(s.DR.values.astype(float))
    if cc[-1] <= 0: continue
    s["f"] = cc / cc[-1]; s["fprev"] = s.f.shift(1).fillna(0); sm = s.set_index("t")
    n = N[(N.race_id == rid) & (N.t <= s.t.iloc[-1])].sort_values("t").reset_index(drop=True); n["DR"] = n.D + n.R
    has = len(n) > 1 and n.DR.max() > 0
    if has: cn = np.maximum.accumulate(n.DR.values.astype(float)); fn = cn / cn[-1]
    for _, x in g.iterrows():
        if x.t not in sm.index: continue
        f, fp = sm.loc[x.t, "f"], sm.loc[x.t, "fprev"]
        if not f > fp: continue
        e, lb, nt = x.t, x.prev_t, None; ydat = None
        if has:
            target = fp + 0.5 * (f - fp); j = int(np.argmax(fn >= target - 1e-12))
            nt = n.t.iloc[j]; e = min(x.t, nt); lb = max(x.prev_t, n.t.iloc[j - 1] if j > 0 else x.prev_t)
            k = n.t.searchsorted(e, side="right") - 1; nr = n.iloc[k]
            tot = nr.total if nr.total and nr.total > 0 else nr.DR
            ydat = ((nr.D - nr.R) / tot if tot else 0.0, nr.eevp if nr.eevp == nr.eevp else 0.0)
        rows.append(dict(race_id=rid, state=x.state, win=x.win, p0=x.p0, t=x.t, prev_t=x.prev_t, e=e, lb=lb, has_nyt=has, nyt_first=nt, p_bench=x.p_bench, p_mkt=x.p_mkt, p_stale=x.p_stale, p_fresh=x.p_fresh, mN=ydat[0] if ydat else np.nan, sN=ydat[1] if ydat else np.nan))
D = pd.DataFrame(rows)
def asof(df, ts):
    i = df["t"].searchsorted(ts, side="right") - 1
    return np.where(i >= 0, df["p"].values[np.clip(i, 0, None)], np.nan)
for kind in ["e", "lb"]:
    for r in (0, 2, 5, 10):
        D[f"p_{kind}{r}"] = np.nan
        for rid, g in D.groupby("race_id"):
            D.loc[g.index, f"p_{kind}{r}"] = asof(mk[rid], (pd.DatetimeIndex(g[kind] - pd.Timedelta(minutes=r + 1))).floor("us"))
# NYT-clock benchmark (frozen sigma0 and shift table)
D["p_benchN"] = np.where(D.has_nyt, prob_D(prior_margin(D.p0.values, SIG0), SIG0, D.mN.values, D.sN.values, TAB), np.nan)
q = lambda p, w: np.where(w == "D", p, 1 - p); ll = lambda p, w: -np.log(np.clip(q(p, w), 1e-3, 1 - 1e-3))
D["ll_bench"] = ll(D.p_bench.values, D.win.values); D["ll_benchN"] = ll(D.p_benchN.values, D.win.values)
D.to_csv(f"{ROOT}/data/derived/earliest_clock_snapshots.csv", index=False)
specs = [("market at snapshot + 2 min (row 1 type, count-rise snapshots only)", "p_mkt", "ll_bench"), ("Table 1 fresh bound (t_k - 1)", "p_fresh", "ll_bench"), ("Table 1 stale bound (t_{k-1} - 1)", "p_stale", "ll_bench")]
for r in (0, 2, 5, 10): specs.append((f"earliest clock e_k, residual lag {r} min", f"p_e{r}", "ll_bench"))
for r in (0, 2, 5, 10): specs.append((f"latest non-showing time lb_k, residual lag {r} min", f"p_lb{r}", "ll_bench"))
for r in (0, 2, 5, 10): specs.append((f"NYT-clock benchmark, earliest clock e_k, residual lag {r} min", f"p_e{r}", "ll_benchN"))
rng = np.random.default_rng(20261217); out = []
def races_of(col, bcol):
    d = D.dropna(subset=[col, bcol.replace("ll_", "p_")]) if True else D
    d = d.assign(gap=d[bcol] - ll(d[col].values, d.win.values)); R = d.groupby("race_id").agg(state=("state", "first"), p0=("p0", "first"), gap=("gap", "mean"), n=("gap", "size")).reset_index()
    return R[(R.p0 >= .1) & (R.p0 <= .9)]
def boot(R, trim, B=1000):
    st = R.state.values; us = np.unique(st); ix = {u: np.where(st == u)[0] for u in us}; v = R.gap.values
    f = (lambda ii: v[ii].mean()) if not trim else (lambda ii: v[ii][np.argsort(v[ii])[:-trim]].mean())
    bs = [f(np.concatenate([ix[u] for u in rng.choice(us, len(us))])) for _ in range(B)]; return f(np.arange(len(v))), np.percentile(bs, 2.5), np.percentile(bs, 97.5)
for name, col, bcol in specs:
    R = races_of(col, bcol)
    for rn, tr in [("row 1 type", 0), ("row 3 type", 5)]:
        e, lo, hi = boot(R, tr); out.append(dict(spec=name, row=rn, races=len(R) - tr, snapshots=int(R.n.sum()), gap=e, lo=lo, hi=hi))
O = pd.DataFrame(out); O.to_csv(f"{ROOT}/data/derived/earliest_clock.csv", index=False); pd.set_option("display.width", 250, "display.max_colwidth", 80)
print(O.round(3).to_string(index=False)); print("snapshots with count rise", len(D), "with NYT", int(D.has_nyt.sum()), "e<t share", float((D.e < D.t).mean()), "median t-e min", float(((D.t - D.e).dt.total_seconds() / 60).median()))
