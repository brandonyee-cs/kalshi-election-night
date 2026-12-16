"""Stamp-to-civicAPI delay for New Jersey (amendment A9f). For each county's election-night report (stamped T, counting ballots tallied = early + election day + vote-by-mail tallied),
the first civicAPI NJ Senate snapshot whose county total (D+R+O) reaches 95 percent of the report total, minus T, in minutes. Positive: civicAPI showed that tally after the report's stamp.
Not a lag bound: the stamp is when the PDF was generated, and the tally can have been released earlier or later than that. Bergen (layout parses to a wrong total) and Cape May (layout differs) are not used.
Also writes the two diagnostics behind the 04:05 UTC cluster (nj_save_gap_check.csv) and Gloucester (nj_gloucester_check.csv). Threshold 0.95 as stated in the paper."""
import glob, gzip, json, os, re
import numpy as np, pandas as pd
from common import ROOT, RAW
from nj_lag import counted, stamp
import speed_common as sc
THR = 0.95; D = f"{ROOT}/data/inputs/official/nj"
rid = int([v["civicapi_ids"][0] for v in json.load(open(f"{ROOT}/data/derived/race_map.json")).values() if v["key"][:2] == ["S", "NJ"]][0])
C = pd.read_parquet(f"{ROOT}/data/derived/county_series.parquet"); C = C[C.race_id == rid].copy(); C["tot"] = C.D + C.R + C.O; C["key"] = C.county.str.replace("[-_ ]", "", regex=True).str.lower()
dn = json.load(gzip.open(f"{RAW}/nyt/2026/new-jersey_senate.json.gz")); rr = dn["races"][0]
nyt_c = {re.sub("[-_ ]", "", u["name"].lower()): u["total_votes"] for u in rr["reporting_units"] if u["level"] == "county"}
rows = []
for f in sorted(glob.glob(f"{D}/2026-1103-*.pdf")):
    cty = os.path.basename(f).split("-")[2]; c = counted(f); T = stamp(f); cc = C[C.key == cty].sort_values("t")
    if cty in ("bergen", "capemay") or not c or T is None or cc.empty: continue
    hit = cc[cc.tot >= THR * c]; tc = hit.t.iloc[0] if len(hit) else pd.NaT
    rows.append(dict(county=cty, stamp_utc=T, report=c, civic_first_ge95=tc, stamp_to_civic_delay_min=round((tc - T).total_seconds() / 60, 1) if pd.notna(tc) else np.nan,
                     civic_total_at_first=int(hit.tot.iloc[0]) if len(hit) else np.nan, civic_final=int(cc.tot.iloc[-1]), nyt_final=nyt_c.get(cty)))
O = pd.DataFrame(rows); O.to_csv(f"{ROOT}/data/derived/nj_lag_direct.csv", index=False); pd.set_option("display.width", 250); print(O.to_string(index=False))
d = O.stamp_to_civic_delay_min; print("counties", len(O), "civic after stamp", int((d > 0).sum()), "positive:", O[d > 0][["county", "stamp_to_civic_delay_min"]].values.tolist(), "median", d.median(), "median without gloucester", d[O.county != "gloucester"].median())
print("first crossing at 04:05 UTC:", int((O.civic_first_ge95.dt.strftime("%H:%M") == "04:05").sum()), "of", len(O))
# ---- 04:05 cluster: civicAPI snapshot times and statewide counts against NYT's statewide count, county jumps at the 04:05 save
S = sc.civic_state(); s = S[S.race_id == rid].reset_index(drop=True); N = sc.nyt_votes(); n = N[N.race_id == rid].sort_values("t").reset_index(drop=True); n["DR"] = n.D + n.R
w = s[(s.t >= "2026-11-04 02:30") & (s.t <= "2026-11-04 04:45")].copy(); w["gap_to_prev_min"] = s.t.diff().dt.total_seconds().div(60).loc[w.index].round(1)
w["civic_DR"] = w.DR; w["nyt_DR_at_save"] = [n.DR[n.t <= t].max() for t in w.t]
w["nyt_first_time_at_civic_level"] = [n.t[n.DR >= v].min() for v in w.DR]; w["civic_behind_nyt_min"] = ((w.t - w.nyt_first_time_at_civic_level).dt.total_seconds() / 60).round(1)
w[["t", "gap_to_prev_min", "pct_reporting", "civic_DR", "nyt_DR_at_save", "nyt_first_time_at_civic_level", "civic_behind_nyt_min"]].to_csv(f"{ROOT}/data/derived/nj_save_gap_check.csv", index=False); print(w[["t", "gap_to_prev_min", "pct_reporting", "civic_DR", "nyt_DR_at_save", "civic_behind_nyt_min"]].to_string(index=False))
a = C[C.t == pd.Timestamp("2026-11-04 03:59:14.747", tz="UTC")].set_index("county").tot; b = C[C.t == pd.Timestamp("2026-11-04 04:05:08.865", tz="UTC")].set_index("county").tot
jump = (b - a).sort_values(ascending=False); print("counties changing at the 04:05:08 save:", int((jump > 0).sum()), "of", len(jump), "votes added", int(jump.sum()), "(statewide D+R share rise", round(float(s.pct_reporting[s.t == pd.Timestamp('2026-11-04 04:05:08.865', tz='UTC')].iloc[0] - s.pct_reporting[s.t == pd.Timestamp('2026-11-04 03:59:14.747', tz='UTC')].iloc[0]), 1), "pp)"); jump.rename("votes_added_at_0405").to_csv(f"{ROOT}/data/derived/nj_0405_county_jumps.csv")
# ---- Gloucester
g = C[C.key == "gloucester"].sort_values("t"); gg = g.drop_duplicates("tot")[["t", "D", "R", "O", "tot", "pct_reporting"]]
gg = gg.assign(report_total=O[O.county == "gloucester"].report.iloc[0], report_stamp=O[O.county == "gloucester"].stamp_utc.iloc[0], nyt_final=nyt_c["gloucester"]); gg.to_csv(f"{ROOT}/data/derived/nj_gloucester_check.csv", index=False); print(gg.to_string(index=False))
print("civic Gloucester snapshots", len(g), "between 02:19 and 14:07 unchanged:", int(((g.t > "2026-11-04 02:19:25") & (g.t < "2026-11-04 14:07")).sum()), "all snapshots with same total", int((g.tot == 59784).sum()))
