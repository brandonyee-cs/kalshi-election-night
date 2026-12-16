"""Amendment A19.1. Score the races the primary rule drops under a relaxed price rule and add the ones priced 10 to 90 to Table 1 row 1.
Relaxed rule: any spread (every yes midpoint kept) and the last quote carried to every read time (poll close, t-1 min, t+2 min) with no staleness cap, until market close.
Races without eevp use the civicAPI percent reporting as the share counted (flagged, as in selection.py's sensitivity grid).
Imports selection.py and kalshi_prices.py; edits neither run_scoring.py nor kalshi_prices.py.  Post hoc.  Usage: python3 selection_relaxed.py"""
import numpy as np, pandas as pd
from common import ROOT
import selection as sel
OUT = f"{ROOT}/data/derived/selection"
rng = np.random.default_rng(20261215)
def boot(v, st, B=2000, trim=0):
    us = np.unique(st); idx = {u: np.where(st == u)[0] for u in us}
    def f(ii): x = v[ii]; return np.sort(x)[:-trim].mean() if trim else x.mean()  # drop the `trim` largest gaps, re-chosen in every resample
    est = f(np.arange(len(v))); bs = [f(np.concatenate([idx[u] for u in rng.choice(us, len(us))])) for _ in range(B)]
    return est, np.percentile(bs, 2.5), np.percentile(bs, 97.5)
R0, st0 = sel.score(); chk = pd.read_csv(f"{ROOT}/data/derived/scoring_civicapi/races.csv").set_index("race_id")
assert len(R0) == len(chk) and np.allclose(R0.gap_ll.sort_index(), chk.gap_ll.sort_index()), "primary does not reproduce run_scoring.py"
mid0 = R0[(R0.p0 >= .1) & (R0.p0 <= .9)]
Rr, str_ = sel.score(spread=9, stale=1e9, s_fallback=True)
dropped = st0[st0.status != "scored"]; have = [i for i in dropped.index if sel.load_market(sel.rm[i]["tD"], 9) is not None]
new = Rr.index.intersection(have).difference(R0.index)
print("dropped by primary:", len(dropped), "with any candle:", len(have), "scored under relaxed rule:", len(new))
print("still unscored with a candle, by reason:", str_.loc[[i for i in have if i not in Rr.index]].status.value_counts().to_dict() if len([i for i in have if i not in Rr.index]) else {})
N = Rr.loc[new].copy(); N["primary_reason"] = dropped.loc[new].status; N["in_band_relaxed"] = (N.p0 >= .1) & (N.p0 <= .9)
N["age_p0_min"] = N.st0
band = N[N.in_band_relaxed]
print("in band by relaxed poll-close price:", len(band)); print(band[["state", "office", "p0", "age_p0_min", "primary_reason", "n", "gap_ll", "gap_ll_stale", "fb"]].round(3).to_string())
print("all newly scored: mean gap", round(N.gap_ll.mean(), 3), " out-of-band count", int((~N.in_band_relaxed).sum()))
# rows
A = pd.concat([mid0.assign(src="primary"), band.assign(src="relaxed_added")])
rows = []
def add(name, d, trim=0):
    for col, lab in [("gap_ll", "total"), ("gap_ll_stale", "stale bound")]:
        e, lo, hi = boot(d[col].values, d.state.values, trim=trim)
        rows.append(dict(sample=name, bound=lab, races=len(d) - trim, states=d.state.nunique(), gap=e, lo=lo, hi=hi))
add("Row 1, primary (91 races)", mid0); add("Row 1 plus relaxed-rule in-band races", A)
# trimmed rows: trim key is the total gap of the row's own column
def add_trim(name, d, col, lab, k=5):
    e, lo, hi = boot(d[col].values, d.state.values, trim=k)
    rows.append(dict(sample=name, bound=lab, races=len(d) - k, states=d.state.nunique(), gap=e, lo=lo, hi=hi))
add_trim("Row 1 trimmed (five largest gaps), primary", mid0, "gap_ll", "total"); add_trim("Row 1 plus relaxed-rule in-band races, trimmed", A, "gap_ll", "total")
add_trim("Row 1 trimmed, primary", mid0, "gap_ll_stale", "stale bound"); add_trim("Row 1 plus relaxed-rule in-band races, trimmed", A, "gap_ll_stale", "stale bound")
# worst case: every added in-band race takes the lowest gap among the 91 (and, separately, the lowest gap of the added ones is replaced by -0.37-scale)
lowest = mid0.gap_ll.min(); W = pd.concat([mid0, band.assign(gap_ll=lowest)])
e, lo, hi = boot(W.gap_ll.values, W.state.values); rows.append(dict(sample=f"Worst case: added races each at the lowest gap among the 91 ({lowest:.3f})", bound="total", races=len(W), states=W.state.nunique(), gap=e, lo=lo, hi=hi))
Wt = W.copy(); e, lo, hi = boot(Wt.gap_ll.values, Wt.state.values, trim=5); rows.append(dict(sample="Worst case, trimmed", bound="total", races=len(W) - 5, states=W.state.nunique(), gap=e, lo=lo, hi=hi))
G = pd.DataFrame(rows); G.to_csv(f"{OUT}/relaxed_rows.csv", index=False); print(G.round(3).to_string())
N.assign(added_to_row1=N.in_band_relaxed).to_csv(f"{OUT}/relaxed_races.csv")
