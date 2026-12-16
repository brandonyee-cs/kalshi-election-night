"""A9b: stale-bound rescoring (row 6 and row 7 types) with each snapshot's lag L drawn from the empirical delay distribution (lag_distribution.csv, primary events, floored at 0),
instead of one uniform L. Price taken at previous snapshot time minus (L + 1) minutes. 20 seeds; variants: lags x1, x2; pool = all primary events, or election-night events (exploratory).
State bootstrap (1,000 draws); row 7 type drops the five largest gaps, re-chosen inside every draw (as in A2). Output data/derived/lag_random.csv.
Check: lag fixed at 0 reproduces the stale bound of Table 1 rows 6 and 7 types (up to bootstrap noise)."""
import numpy as np, pandas as pd
from common import ROOT
from kalshi_prices import load_market, race_markets
import speed_common as sc
P = sc.panel(); rm = race_markets(); mk = {rid: load_market(rm[rid]["tD"], 0.06) for rid in P.race_id.unique()}
E = pd.read_csv(f"{ROOT}/data/derived/lag_distribution.csv", parse_dates=["nyt_time"], date_format="ISO8601"); E = E[E.step_pp >= 1]
pools = {"all primary events": E.delay_min.clip(lower=0).values, "election-night events (exploratory)": E[E.nyt_time < pd.Timestamp("2026-11-04 12:00", tz="UTC")].delay_min.clip(lower=0).values}
def asof(df, ts):
    i = df["t"].searchsorted(ts, side="right") - 1
    return np.where(i >= 0, df["p"].values[np.clip(i, 0, None)], np.nan)
q = lambda p, w: np.where(w == "D", p, 1 - p)
ll = lambda p, w: -np.log(np.clip(q(p, w), 1e-3, 1 - 1e-3))
P = P.sort_values(["race_id", "t"]).reset_index(drop=True); grp = {rid: g.index.values for rid, g in P.groupby("race_id")}
def race_gaps(Lvec):
    parts = []
    for rid, ix in grp.items():
        g = P.loc[ix]; p = asof(mk[rid], (pd.DatetimeIndex(g.prev_t - pd.to_timedelta(Lvec[ix] + 1, unit="m"))).floor("us"))
        ok = ~np.isnan(p)
        gap = (ll(g.p_bench.values, g.win.values) - ll(p, g.win.values))[ok]
        parts.append(dict(race_id=rid, state=g.state.iloc[0], p0=g.p0.iloc[0], gap=gap.mean() if ok.any() else np.nan))
    R = pd.DataFrame(parts).dropna(); return R[(R.p0 >= .1) & (R.p0 <= .9)]
rng = np.random.default_rng(20261216)
def boot(R, trim, B=1000):
    st = R.state.values; us = np.unique(st); ix = {u: np.where(st == u)[0] for u in us}; v = R.gap.values
    def f(ii): return v[ii].mean() if not trim else v[ii][np.argsort(v[ii])[:-trim]].mean()
    est = f(np.arange(len(v))); bs = [f(np.concatenate([ix[u] for u in rng.choice(us, len(us))])) for _ in range(B)]
    return est, np.percentile(bs, 2.5), np.percentile(bs, 97.5)
out = []
def run(label, Lvec, seed):
    R = race_gaps(Lvec)
    for name, tr in [("row 6 type (10-90%)", 0), ("row 7 type (drop 5 largest)", 5)]:
        e, lo, hi = boot(R, tr); out.append(dict(pool=label[0], scale=label[1], seed=seed, sample=name, races=len(R) - tr, gap=e, lo=lo, hi=hi))
run(("fixed L=0 (check)", 1), np.zeros(len(P)), -1)
for pn, pool in pools.items():
    for scale in (1, 2):
        for seed in range(20):
            r = np.random.default_rng(1000 + seed); run((pn, scale), scale * r.choice(pool, len(P)), seed)
O = pd.DataFrame(out); O.to_csv(f"{ROOT}/data/derived/lag_random.csv", index=False)
S = O[O.seed >= 0].groupby(["pool", "scale", "sample"]).agg(seeds=("seed", "size"), gap_mean=("gap", "mean"), gap_min=("gap", "min"), gap_max=("gap", "max"), lo_mean=("lo", "mean"), lo_max=("lo", "max"), hi_mean=("hi", "mean")).reset_index()
S.to_csv(f"{ROOT}/data/derived/lag_random_summary.csv", index=False); pd.set_option("display.width", 250)
print(O[O.seed < 0].round(3).to_string(index=False)); print(S.round(3).to_string(index=False))
