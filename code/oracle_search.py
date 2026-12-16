"""v2 (amendment A11a, post hoc): grid widened to sigma0 0.02 to 0.30 and tau multiplier 0.5 to 3 (319 versions); v1 rows kept in oracle_search_v1.csv.
Reimplementation of the audit's sigma0 / tau search (amendment A8d). Post-hoc exploration, not a pre-registered family.
Grid: sigma0 0.06 to 0.30 in steps of 0.01, tau multiplier 1 to 3 in steps of 0.25 on the pooled (frozen) shift table; 225 versions, same 91 priced races and snapshots,
same clip (0.001). Each version is scored on untrimmed row 1, the trimmed row 3 (five largest gaps dropped, re-chosen inside each resample) and the median race gap, with the
state-cluster bootstrap of Table 1 (2,000 resamples, seed 20261215). MIN rows: the version that gives the market the smallest lead on that statistic (best in sample), with the
minimum taken inside each resample, so the interval pays for the search. Output data/derived/oracle_search.csv.   Usage: python3 oracle_search.py"""
import numpy as np, pandas as pd
from run_benchmark_family import *
def main():
    P, R0 = load_panel(); T = shift_tables()["pooled"]; mid = R0.index[(R0.p0 >= .1) & (R0.p0 <= .9)].values; ids = np.sort(mid); Pm = P[P.race_id.isin(mid)]
    st = Pm.groupby("race_id").state.first().loc[ids].values; llm = race_mean(Pm, ll(Pm.p_mkt.values, Pm.win.values), ids)
    grid = [(round(s0, 2), m) for s0 in np.arange(0.02, 0.3001, 0.01) for m in np.arange(0.5, 3.001, 0.25)]
    G = np.vstack([race_mean(Pm, ll(bench_p(Pm, s0, scaled(T, m)), Pm.win.values), ids) - llm for s0, m in grid])
    est, dr = boot_matrix(G, st, 2000, 20261215); lo, hi = pct(dr)
    rows = []
    for i, (s0, m) in enumerate(grid):
        for s, sn in enumerate(STATS):
            if sn in ("row1", "row3", "median"): rows.append(dict(kind="version", sigma0=s0, tau_mult=m, stat=sn, est=est[i, s], lo=lo[i, s], hi=hi[i, s], count_weight_at_s0557=float(count_weight(scaled(T, m), s0, 0.557))))
    for s, sn in enumerate(STATS):
        if sn not in ("row1", "row3", "median"): continue
        a = int(np.argmin(est[:, s])); l, h = pct(dr[:, :, s].min(axis=1))
        rows.append(dict(kind="MIN_best_in_sample", sigma0=grid[a][0], tau_mult=grid[a][1], stat=sn, est=est[a, s], lo=l, hi=h, pointwise_lo=lo[a, s], pointwise_hi=hi[a, s], count_weight_at_s0557=float(count_weight(scaled(T, grid[a][1]), grid[a][0], 0.557))))
    sg = sorted({g[0] for g in grid}); mg = sorted({g[1] for g in grid}); mins = []
    for s, sn in enumerate(STATS[:3]):
        a = int(np.argmin(est[:, s])); l, h = pct(dr[:, :, s].min(axis=1)); s0, m = grid[a]
        mins.append(dict(stat=sn, sigma0=s0, tau_mult=m, est=est[a, s], lo_min_inside_resample=l, hi_min_inside_resample=h, pointwise_lo=lo[a, s], pointwise_hi=hi[a, s], interior=bool(s0 not in (sg[0], sg[-1]) and m not in (mg[0], mg[-1])), on_sigma0_edge=bool(s0 in (sg[0], sg[-1])), on_mult_edge=bool(m in (mg[0], mg[-1])), row1_at_min=est[a, 0], row3_at_min=est[a, 1], median_at_min=est[a, 2]))
    pd.DataFrame(mins).to_csv(f"{D}/oracle_min_inside_resample.csv", index=False); print(pd.DataFrame(mins).round(3).to_string())
    O = pd.DataFrame(rows); O.to_csv(f"{D}/oracle_search.csv", index=False); pd.set_option("display.width", 220); print(O[O.kind != "version"].round(3).to_string())
    # also: the best-in-sample version chosen on row 1 or on the median, read on the trimmed row 3
    for s, sn in enumerate(STATS[:3]):
        a = int(np.argmin(est[:, s])); print(f"best on {sn}: sigma0 {grid[a][0]}, x{grid[a][1]}: row1 {est[a,0]:.3f} ({lo[a,0]:.3f},{hi[a,0]:.3f}) row3 {est[a,1]:.3f} ({lo[a,1]:.3f},{hi[a,1]:.3f}) median {est[a,2]:.3f} ({lo[a,2]:.3f},{hi[a,2]:.3f})")
if __name__ == "__main__": main()
