"""Power with the realized sample. Reads data/derived/scoring_civicapi/races.csv (primary run), keeps races priced 10 to 90% at poll close
and computes, for the total lead (gap_ll), the lead net of speed under the stale bound (gap_ll_stale) and the speed effect (gap_ll - gap_ll_stale):
state-clustered standard errors, minimum detectable effect at 80% power (two-sided 5%), power at the proposal's effect sizes, and a
cluster-bootstrap power simulation that keeps the realized skew and heavy tail. Usage: python3 power.py"""
import json, os
import numpy as np, pandas as pd
from scipy.stats import norm, t as tdist, nct
from common import ROOT
OUT = f"{ROOT}/data/derived/power"; os.makedirs(OUT, exist_ok=True)
R = pd.read_csv(f"{ROOT}/data/derived/scoring_civicapi/races.csv")
M = R[(R.p0 >= .1) & (R.p0 <= .9)].copy(); M["speed"] = M.gap_ll - M.gap_ll_stale
z = norm.ppf(.975) + norm.ppf(.8)  # 2.80
def cluster_se(y, g):
    """CR1 cluster-robust SE of the mean: sqrt(G/(G-1) * sum_g (sum_i e_i)^2) / n, e = y - mean."""
    e = y - y.mean(); sg = pd.Series(e).groupby(np.asarray(g)).sum(); G = len(sg); n = len(y)
    return np.sqrt(G / (G - 1) * (sg ** 2).sum()) / n, G
def summarize(y, g, name):
    se, G = cluster_se(y.values, g.values); n = len(y); sd = y.std(ddof=1); se_iid = sd / np.sqrt(n)
    crit = tdist.ppf(.975, G - 1)
    return dict(measure=name, n_races=n, states=G, mean=y.mean(), sd_race=sd, se_iid=se_iid, se_state_cluster=se, design_effect=(se / se_iid) ** 2,
                mde80=(crit + tdist.ppf(.8, G - 1)) * se, mde80_normal=z * se, ci_halfwidth=crit * se)
def sim_power(y, g, effect, B=4000, seed=1):
    """Resample states with replacement from realized centered residuals shifted to the target mean; reject when the cluster-robust t exceeds t(G-1)."""
    rng = np.random.default_rng(seed); yc = y.values - y.values.mean(); gs = g.values; us = np.unique(gs); idx = {u: np.where(gs == u)[0] for u in us}; rej = 0
    for _ in range(B):
        pick = rng.choice(us, len(us)); ii = np.concatenate([idx[u] for u in pick]); gid = np.concatenate([[k] * len(idx[u]) for k, u in enumerate(pick)])
        yy = yc[ii] + effect; se, G = cluster_se(yy, gid)
        rej += abs(yy.mean() / se) > tdist.ppf(.975, len(us) - 1)
    return rej / B
if __name__ == "__main__":
    print("races", len(R), "priced 10 to 90:", len(M), "states", M.state.nunique())
    rows = [summarize(M.gap_ll, M.state, "total lead (market vs benchmark)"), summarize(M.gap_ll_stale, M.state, "lead net of speed, stale bound"),
            summarize(M.speed, M.state, "speed effect (total minus stale)")]
    d5 = M.drop(M.gap_ll.nlargest(5).index); rows.append(summarize(d5.gap_ll, d5.state, "total lead, five largest-gap races dropped"))
    rows.append(summarize(d5.gap_ll_stale, d5.state, "stale-bound lead, five largest-gap races dropped"))
    D = pd.DataFrame(rows); D.to_csv(f"{OUT}/mde.csv", index=False); print(D.round(4).to_string())
    # what the proposal implicitly assumed: 88 races, 34 states, 80% power at 0.08 (two-sided 5%) => implied SE and per-race sd if races were independent
    se_prop = 0.08 / z; print("proposal implied SE of the mean", round(se_prop, 4), " implied per-race sd if independent", round(se_prop * np.sqrt(88), 3), " if cluster means of 34 states", round(se_prop * np.sqrt(34), 3))
    # power at the proposal's effect sizes with the realized SE
    pw = []
    for name, col, eff in [("total lead 0.08", "gap_ll", .08), ("net of speed 0.07", "gap_ll_stale", .07), ("speed effect 0.02", "speed", .02)]:
        se, G = cluster_se(M[col].values, M.state.values)
        c = tdist.ppf(.975, G - 1); analytic = nct.sf(c, G - 1, eff / se) + nct.cdf(-c, G - 1, eff / se)
        pw.append(dict(effect=name, se=se, power_analytic=analytic, power_bootstrap_sim=sim_power(M[col], M.state, eff)))
    PW = pd.DataFrame(pw); PW.to_csv(f"{OUT}/power_at_proposal_effects.csv", index=False); print(PW.round(3).to_string())
    # distribution facts that drive the width
    print("gap_ll quantiles", M.gap_ll.quantile([0, .05, .25, .5, .75, .95, 1]).round(3).to_dict())
    print("share of squared deviation from the five largest gaps", round(((M.gap_ll - M.gap_ll.mean()) ** 2).nlargest(5).sum() / ((M.gap_ll - M.gap_ll.mean()) ** 2).sum(), 3))
    print("largest five", M.loc[M.gap_ll.nlargest(5).index, ["race_id", "state", "p0", "gap_ll"]].round(3).to_dict("records"))
    # realized bootstrap intervals from Table 1 for comparison
    T1 = pd.read_csv(f"{ROOT}/data/derived/table1_civicapi.csv"); print(T1.head(8).round(3).to_string()) if len(T1) else None
