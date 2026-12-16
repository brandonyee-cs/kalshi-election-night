"""Amendment A14: ridge check and the (c, sigma0) post-hoc search.
Forecast in benchmark.prob_D with tau_e = k tau(s), w = sigma0^2/(sigma0^2 + tau_e^2): probit = sqrt(1-w) z0 + sqrt(w) m / tau_e.
Early in the count (tau_e >> sigma0) this is z0 + (sigma0/k^2) m / tau(s)^2, so (sigma0, k) matter through c = sigma0/k^2 only; late in the count sigma0 still matters.
Search: c on a log grid 0.01..0.2 (41 points), sigma0 in {0, .005, .01, .015, .02, .03, ..., .30}, k = sqrt(sigma0/c); sigma0 = 0 uses the limit probit z0 + c m/tau(s)^2.
Row 1, row 3, median race gap; minimum over versions inside each of 2,000 state resamples (seed 20261215). Post hoc.  Usage: python3 oracle_search_c.py"""
import numpy as np, pandas as pd
from scipy.stats import norm
from run_benchmark_family import *
def p_c(P, c, s0, T):
    """Benchmark probability of a Democratic win at (c, sigma0); sigma0 = 0 is the closed-form limit."""
    z0 = norm.ppf(np.clip(P.p0.values, 1e-4, 1 - 1e-4)); s = P.s.values; m = P.m.values
    if s0 == 0:
        tau = np.maximum(T(s), 1e-4); return np.where(s <= 0, norm.cdf(z0), norm.cdf(z0 + c * m / tau ** 2))
    return bench_p(P, s0, scaled(T, np.sqrt(s0 / c)))
def ridge_check(P, T):
    """Mean and max |change| in the forecast when sigma0 goes from 0.08 to 0.001 under three coordinates (fixed c = sigma0/k^2 = 0.036; fixed product sigma0*k = 0.05; fixed ratio sigma0/k = 0.05), by share counted s, on all priced-race snapshots with s > 0."""
    Q = P[P.s > 0]; out = []
    for name, f in [("fixed c = sigma0/k^2 = 0.036", lambda s0: np.sqrt(s0 / 0.036)), ("fixed product sigma0*k = 0.05", lambda s0: 0.05 / s0), ("fixed ratio sigma0/k = 0.05", lambda s0: s0 / 0.05)]:
        a = bench_p(Q, 0.08, scaled(T, f(0.08))); b = bench_p(Q, 0.001, scaled(T, f(0.001)))
        for lo_, hi_ in [(0, .2), (.2, .5), (.5, .8), (.8, 1.01)]:
            k = ((Q.s >= lo_) & (Q.s < hi_)).values; out.append(dict(rule=name, s_lo=lo_, s_hi=hi_, snapshots=int(k.sum()), mean_abs_change=float(np.abs(a - b)[k].mean()), max_abs_change=float(np.abs(a - b)[k].max())))
    return pd.DataFrame(out)
def main():
    P, R0 = load_panel(); T = shift_tables()["pooled"]; mid = R0.index[(R0.p0 >= .1) & (R0.p0 <= .9)].values; ids = np.sort(mid); Pm = P[P.race_id.isin(mid)]
    rc = ridge_check(Pm, T); rc.to_csv(f"{D}/summaries/ridge_check.csv", index=False); print(rc.round(4).to_string())
    st = Pm.groupby("race_id").state.first().loc[ids].values; llm = race_mean(Pm, ll(Pm.p_mkt.values, Pm.win.values), ids)
    cg = np.exp(np.linspace(np.log(0.01), np.log(0.2), 41)); sg = [0, .005, .01, .015, .02] + [round(x, 2) for x in np.arange(0.03, 0.3001, 0.01)]
    grid = [(c, s0) for c in cg for s0 in sg]
    # check: the closed form at small sigma0 agrees with the exact version
    d = np.abs(p_c(Pm, 0.036, 0, T) - p_c(Pm, 0.036, 0.0005, T)).max(); print("max |limit - exact at sigma0 0.0005| =", round(float(d), 5))
    G = np.vstack([race_mean(Pm, ll(p_c(Pm, c, s0, T), Pm.win.values), ids) - llm for c, s0 in grid])
    est, dr = boot_matrix(G, st, 2000, 20261215); lo, hi = pct(dr); rows = []
    for i, (c, s0) in enumerate(grid):
        for s, sn in enumerate(STATS[:3]): rows.append(dict(c=c, sigma0=s0, k=(np.sqrt(s0 / c) if s0 > 0 else 0.0), stat=sn, est=est[i, s], lo=lo[i, s], hi=hi[i, s]))
    pd.DataFrame(rows).to_csv(f"{D}/oracle_search_c_sigma0.csv", index=False)
    mins = []
    for s, sn in enumerate(STATS[:3]):
        a = int(np.argmin(est[:, s])); l, h = pct(dr[:, :, s].min(axis=1)); c, s0 = grid[a]
        # second-best distinct neighbours: value at the three smallest estimates, to see whether the argmin is stable
        top = np.argsort(est[:, s])[:5]
        mins.append(dict(stat=sn, c=c, sigma0=s0, k=(np.sqrt(s0 / c) if s0 > 0 else 0.0), est=est[a, s], lo_min_inside_resample=l, hi_min_inside_resample=h, pointwise_lo=lo[a, s], pointwise_hi=hi[a, s],
                         c_interior=bool(cg[0] < c < cg[-1]), at_sigma0_zero_limit=bool(s0 == 0), sigma0_at_upper_edge=bool(s0 == sg[-1]), row1_at_min=est[a, 0], row3_at_min=est[a, 1], median_at_min=est[a, 2],
                         next4_argmins=";".join(f"(c={grid[j][0]:.3f},s0={grid[j][1]},{est[j,s]:.4f})" for j in top[1:])))
    M = pd.DataFrame(mins); M.to_csv(f"{D}/oracle_min_c_sigma0.csv", index=False); pd.set_option("display.width", 250); print(M.drop(columns="next4_argmins").round(4).to_string()); print(M[["stat", "next4_argmins"]].to_string())
    for sn, s in [("row1", 0), ("row3", 1), ("median", 2)]:
        best = {s0: est[[j for j, g in enumerate(grid) if g[1] == s0], s].min() for s0 in sg}; print(sn, "min over c by sigma0:", {k: round(v, 4) for k, v in best.items() if k in (0, .005, .01, .02, .03, .05, .1)})
if __name__ == "__main__": main()
