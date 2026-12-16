"""A9e (option E): poll-close floor. No county can report before its polls close, so the time from the race's poll close to the first civicAPI snapshot with a positive county vote total
(delta_c) caps how much earlier than civicAPI anyone could have seen that county's first report. Per county rows to data/derived/poll_close_floor.csv, summary to poll_close_floor_summary.csv.
Poll close is the race-level polls_close of the civicAPI race file; New Hampshire is dropped (town closes differ, A12.4); other split-close states are not adjusted (a county in a later zone is measured from the earlier close, so delta_c overstates the floor there)."""
import json, numpy as np, pandas as pd
from common import RAW, ROOT
import speed_common as sc
C = pd.read_parquet(f"{ROOT}/data/derived/county_series.parquet"); P = sc.panel(); mid = set(P[(P.p0 >= .1) & (P.p0 <= .9)].race_id.unique()); C["tot"] = C.D + C.R + C.O
rows = []
for rid, g in C.groupby("race_id"):
    close = pd.Timestamp(json.load(open(f"{RAW}/civicapi/race/{rid}.json"))["polls_close"]); g = g.sort_values("t")
    fin = g.groupby("county").tot.max(); pos = g[g.tot > 0]; first = pos.groupby("county").t.min()
    t_first_snap = g.t.min()
    for c, tf in first.items(): rows.append(dict(race_id=rid, county=c, state=sc.state_of([rid])[rid], poll_close=close, first_report=tf, delta_min=(tf - close).total_seconds() / 60, final_votes=fin[c], priced91=rid in mid))
O = pd.DataFrame(rows)
O_nh = O[O.state == 'NH']; O = O[O.state != 'NH']  # A12.4: NH towns close at 7, 7:30 or 8 pm (RSA 659:4); no town close times in the data, rows dropped
O.to_csv(f"{ROOT}/data/derived/poll_close_floor.csv", index=False)
def wq(v, w, qs):
    i = np.argsort(v); v, w = np.asarray(v)[i], np.asarray(w)[i]; c = np.cumsum(w) / w.sum(); return [v[np.searchsorted(c, x)] for x in qs]
qs = [.1, .25, .5, .75, .9]; out = []
for name, d in [("all counties", O), ("91 priced races", O[O.priced91])]:
    d = d[d.delta_min >= -60]
    for w, wn in [(np.ones(len(d)), "unweighted"), (d.final_votes.clip(lower=1).values, "weighted by final county votes")]:
        r = dict(sample=name, weighting=wn, counties=len(d)); r.update({f"p{int(x * 100)}": v for x, v in zip(qs, wq(d.delta_min.values, w, qs))})
        for k in (5, 10, 30, 60): r[f"share_le_{k}min"] = w[d.delta_min.values <= k].sum() / w.sum()
        out.append(r)
S = pd.DataFrame(out); S.to_csv(f"{ROOT}/data/derived/poll_close_floor_summary.csv", index=False); pd.set_option("display.width", 250); print("NH rows dropped", len(O_nh), "of which before race close", int((O_nh.delta_min < 0).sum())); print(S.round(2).to_string(index=False)); print(len(O), (O.delta_min < 0).sum(), O.delta_min.describe())
