"""A15.4: paired state-cluster intervals for the public-reading part of the lead, on the same snapshots as earliest_clock.csv.
market side: lead(market at t+2, civicAPI-clock benchmark) minus lead(market at e_k - 1, civicAPI-clock benchmark);
with the benchmark's own lag: lead(t+2, civicAPI-clock benchmark) minus lead(e_k - 1, NYT-clock benchmark).
Race means over the 91 priced races; the trimmed rows drop the five races with the largest t+2 gap, re-chosen in each draw. 2,000 draws. Output data/derived/earliest_clock_paired.csv."""
import numpy as np, pandas as pd
from common import ROOT
D = pd.read_csv(f"{ROOT}/data/derived/earliest_clock_snapshots.csv", parse_dates=["t", "e"], date_format="ISO8601")
from kalshi_prices import load_market, race_markets
q = lambda p, w: np.where(w == "D", p, 1 - p); ll = lambda p, w: -np.log(np.clip(q(p, w), 1e-3, 1 - 1e-3))
D = D.dropna(subset=["p_mkt", "p_e0", "p_benchN"]); D = D[(D.p0 >= .1) & (D.p0 <= .9)]
D["g_t2"] = ll(D.p_bench.values, D.win.values) - ll(D.p_mkt.values, D.win.values); D["g_e"] = ll(D.p_bench.values, D.win.values) - ll(D.p_e0.values, D.win.values); D["g_eN"] = ll(D.p_benchN.values, D.win.values) - ll(D.p_e0.values, D.win.values)
R = D.groupby("race_id").agg(state=("state", "first"), t2=("g_t2", "mean"), e=("g_e", "mean"), eN=("g_eN", "mean")).reset_index()
rng = np.random.default_rng(20261219); out = []
st = R.state.values; us = np.unique(st); ix = {u: np.where(st == u)[0] for u in us}
for name, a, b in [("market side: lead(t+2) - lead(e_k - 1), civicAPI-clock benchmark", "t2", "e"), ("market and benchmark: lead(t+2, civicAPI clock) - lead(e_k - 1, NYT-clock benchmark)", "t2", "eN")]:
    for trim in (0, 5):
        def f(ii):
            r = R.iloc[ii]; k = np.argsort(r.t2.values)[:-trim] if trim else np.arange(len(r)); r = r.iloc[k]; return r[a].mean() - r[b].mean(), r[a].mean()
        est = f(np.arange(len(R))); bs = np.array([f(np.concatenate([ix[u] for u in rng.choice(us, len(us))])) for _ in range(2000)])
        out.append(dict(quantity=name, trim=trim, races=len(R) - trim, unadjusted_lead_t2=est[1], difference=est[0], lo=np.percentile(bs[:, 0], 2.5), hi=np.percentile(bs[:, 0], 97.5), share_of_unadjusted=est[0] / est[1]))
O = pd.DataFrame(out); O.to_csv(f"{ROOT}/data/derived/earliest_clock_paired.csv", index=False); pd.set_option("display.width", 250); print(O.round(3).to_string(index=False))
