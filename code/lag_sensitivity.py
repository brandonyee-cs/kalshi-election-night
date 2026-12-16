"""Net-of-speed lead as a function of civicAPI's unknown scrape lag L.
A count first visible at snapshot k was released in (t_{k-1} - L, t_k]. The market price that cannot yet reflect it is the price one minute before the earliest
possible release, t_{k-1} - L. For L = 0 this is the stale bound of Table 1 rows 6 and 7. Larger L pushes the price back and (if speed matters) shrinks the net lead.
Uses the snapshot panel written by run_scoring.py (data/derived/scoring_civicapi/snapshots.csv); bootstrap by state as in run_scoring.py."""
import numpy as np, pandas as pd
from common import ROOT
from kalshi_prices import load_market, race_markets
P = pd.read_csv(f"{ROOT}/data/derived/scoring_civicapi/snapshots.csv", parse_dates=["t", "prev_t"], date_format="ISO8601"); rm = race_markets()
mk = {rid: load_market(rm[rid]["tD"], 0.06) for rid in P.race_id.unique()}
def asof(df, ts):
    i = df["t"].searchsorted(ts, side="right") - 1
    return np.where(i >= 0, df["p"].values[np.clip(i, 0, None)], np.nan)
q = lambda p, w: np.where(w == "D", p, 1 - p)
ll = lambda p, w: -np.log(np.clip(q(p, w), 1e-3, 1 - 1e-3)); br = lambda p, w: (1 - np.clip(q(p, w), 0, 1)) ** 2
rng = np.random.default_rng(7); out = []
for L in [0, 10, 20, 30, 60, 120, 240]:
    parts = []
    for rid, g in P.groupby("race_id"):
        p = asof(mk[rid], pd.DatetimeIndex(g.prev_t - pd.Timedelta(minutes=L + 1)))
        d = g.assign(pL=p).dropna(subset=["pL"]); d["gap"] = ll(d.p_bench.values, d.win.values) - ll(d.pL.values, d.win.values)
        parts.append(pd.Series(dict(race_id=rid, state=g.state.iloc[0], p0=g.p0.iloc[0], gap=d.gap.mean() if len(d) else np.nan)))
    R = pd.DataFrame(parts).dropna(); m = R[(R.p0 >= .1) & (R.p0 <= .9)]; m5 = m.drop(m.gap.nlargest(5).index)
    for name, d in [("row 6 type (10-90%)", m), ("row 7 type (drop 5 largest)", m5)]:
        st = d.state.values; us = np.unique(st); ix = {u: np.where(st == u)[0] for u in us}; v = d.gap.values
        bs = [v[np.concatenate([ix[u] for u in rng.choice(us, len(us))])].mean() for _ in range(1000)]
        out.append(dict(L_min=L, sample=name, races=len(d), gap=v.mean(), lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5)))
O = pd.DataFrame(out); O.to_csv(f"{ROOT}/data/derived/lag_sensitivity.csv", index=False); print(O.round(3).to_string(index=False))
