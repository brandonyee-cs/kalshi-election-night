"""Amendment A5: three comparators on the same 91 priced races and the same snapshots as Table 1 row 1.
(a) the poll-close price held fixed all night (prior carry-forward, p0 for the Democrat at every snapshot),
(b) the frozen count-only benchmark (sigma0 0.0908, 2020 and 2024 shift table, NYT eevp), unchanged, and
(c) the market (price at snapshot plus 2 minutes; stale and fresh bounds as in Table 1).
Reads data/derived/scoring_civicapi/snapshots.csv and races.csv (primary v1.1 run; nothing is rescored or refit). Same probability clip (0.001), same
state-cluster bootstrap (2,000 resamples, seed 20261215), and for the trimmed rows the five largest-gap races of the comparison itself are dropped, re-chosen inside every resample.
Writes data/derived/table_comparators.csv (paired differences, positive = the first-named forecast scores better) and prints the benchmark's count weight by share counted.
Usage: python3 run_comparators.py"""
import json
import numpy as np, pandas as pd
from common import ROOT
from benchmark import ShiftTable
CLIP, B, SEED = 0.001, 2000, 20261215
P = pd.read_csv(f"{ROOT}/data/derived/scoring_civicapi/snapshots.csv"); R0 = pd.read_csv(f"{ROOT}/data/derived/scoring_civicapi/races.csv").set_index("race_id")
mid_ids = R0.index[(R0.p0 >= .1) & (R0.p0 <= .9)]; P = P[P.race_id.isin(mid_ids)].copy()
assert len(mid_ids) == 91
def ll(p, win): q = np.where(win == "D", p, 1 - p); return -np.log(np.clip(q, CLIP, 1 - CLIP))
def br(p, win): q = np.where(win == "D", p, 1 - p); return (1 - np.clip(q, 0, 1)) ** 2
P["p_carry"] = P.p0
for k in ["carry", "bench", "mkt", "stale", "fresh"]:
    P[f"ll_{k}"] = ll(P[f"p_{k}"].values, P.win.values); P[f"br_{k}"] = br(P[f"p_{k}"].values, P.win.values)
g = P.groupby("race_id"); R = g.agg(state=("state", "first"), n=("t", "size"), p0=("p0", "first"))
for c in ["ll", "br"]:
    for k in ["carry", "bench", "mkt", "stale", "fresh"]: R[f"{c}_{k}"] = g[f"{c}_{k}"].mean()
chk = R0.loc[R.index]; assert np.allclose(R.ll_bench, chk.ll_bench) and np.allclose(R.ll_mkt, chk.ll_mkt) and np.allclose(R.ll_stale, chk.ll_stale), "does not reproduce races.csv"
rng = np.random.default_rng(SEED); st = R.state.values; us = np.unique(st); idx = {u: np.where(st == u)[0] for u in us}
def boot(v, trim=0):
    """Mean of v (after dropping the `trim` largest values, re-chosen in each resample) with a state-cluster percentile interval."""
    def f(ii): x = v[ii]; return np.sort(x)[:-trim].mean() if trim else x.mean()
    est = f(np.arange(len(v))); bs = [f(np.concatenate([idx[u] for u in rng.choice(us, len(us))])) for _ in range(B)]
    return est, np.percentile(bs, 2.5), np.percentile(bs, 97.5)
def diff(c, a, b): return R[f"{c}_{b}"].values - R[f"{c}_{a}"].values   # loss of b minus loss of a: positive = a scores better
rows = []
def add(row, sample, comp, a, b, trim=0):
    l = boot(diff("ll", a, b), trim); r = boot(diff("br", a, b), trim)
    rows.append(dict(row=row, sample=sample, comparison=comp, races=len(R) - trim, ll_gap=l[0], ll_lo=l[1], ll_hi=l[2], br_gap=r[0], br_lo=r[1], br_hi=r[2]))
add("C1", "Market lead over the poll-close price held fixed", "market vs carry-forward", "mkt", "carry")
add("C2", "Same, without the five largest-gap races", "market vs carry-forward", "mkt", "carry", 5)
add("C3", "Market lead over the frozen count-only benchmark (= Table 1 row 1)", "market vs benchmark", "mkt", "bench")
add("C4", "Same, without the five largest-gap races (= row 3)", "market vs benchmark", "mkt", "bench", 5)
add("C5", "Benchmark lead over the poll-close price held fixed", "benchmark vs carry-forward", "bench", "carry")
add("C6", "Same, without the five largest-gap races", "benchmark vs carry-forward", "bench", "carry", 5)
add("C7", "Stale bound (market price from before each new count): lead over carry-forward", "stale market vs carry-forward", "stale", "carry")
add("C8", "Same, without the five largest-gap races", "stale market vs carry-forward", "stale", "carry", 5)
add("C9", "Stale bound: lead over the frozen benchmark (= row 6)", "stale market vs benchmark", "stale", "bench")
add("C10", "Same, without the five largest-gap races (= row 7)", "stale market vs benchmark", "stale", "bench", 5)
for k, nm in [("mkt", "market"), ("stale", "market, stale bound"), ("bench", "frozen count-only benchmark"), ("carry", "poll-close price held fixed")]:
    l = boot(R[f"ll_{k}"].values); r = boot(R[f"br_{k}"].values)
    rows.append(dict(row="L_" + k, sample=f"Mean loss level: {nm}", comparison="level", races=len(R), ll_gap=l[0], ll_lo=l[1], ll_hi=l[2], br_gap=r[0], br_lo=r[1], br_hi=r[2]))
T = pd.DataFrame(rows); T.to_csv(f"{ROOT}/data/derived/table_comparators.csv", index=False); print(T.round(3).drop(columns=["comparison"]).to_string())
# count weight of the frozen benchmark: share of the posterior precision carried by the count, 1/tau(s)^2 / (1/sigma0^2 + 1/tau(s)^2)
h = pd.read_csv(f"{ROOT}/data/inputs/shift_2020_24.csv"); h = h[h.office != "president"]; Tn = ShiftTable.fit(h.s.values, (h.final_margin - h.margin).values); S0 = 0.0908
w = lambda s: (1 / Tn(s) ** 2) / (1 / S0 ** 2 + 1 / Tn(s) ** 2)
hv = pd.read_csv(f"{ROOT}/data/derived/calls/half_vote.csv"); hs = hv.half_s.dropna()
out = dict(count_weight_at_s={f"{s:.2f}": round(float(w(s)), 3) for s in (0.1, 0.25, 0.45, 0.5, 0.557, 0.6, 0.75, 0.9)}, half_vote_read_median_s=round(float(hs.median()), 3), count_weight_at_median_half_vote_read=round(float(w(hs.median())), 3),
           count_weight_median_over_half_vote_reads=round(float(np.median(w(hs.values))), 3), tau_at_median_half_read=round(float(Tn(hs.median())), 4), sigma0=S0, snapshot_median_s=round(float(P.s.median()), 3), count_weight_median_over_scored_snapshots=round(float(np.median(w(P.s.values))), 3))
json.dump(out, open(f"{ROOT}/data/derived/comparators_count_weight.json", "w"), indent=1); print(json.dumps(out, indent=1))
