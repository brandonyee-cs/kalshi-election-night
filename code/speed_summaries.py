"""A12.5: one-row-per-quantity summaries of figures the paper cites, written to data/derived/summaries/. Reads existing output files only; nothing is recomputed under new rules.
Also writes data/derived/earliest_clock_nyt_benchmark.csv (A12.3)."""
import os
import numpy as np, pandas as pd
from common import ROOT
d = f"{ROOT}/data/derived"; os.makedirs(f"{d}/summaries", exist_ok=True)
# A12.3: NYT-clock benchmark rows, with the caveat in the file
E = pd.read_csv(f"{d}/earliest_clock.csv"); b = E[E.spec.str.startswith("NYT-clock")].copy()
b["caveat"] = "benchmark better informed than Table 1's by construction: one clock (NYT votes and eevp as of e_k), sees the first NYT appearance of about half the batch; not the pre-registered benchmark"
b["compare_with_civic_clock_benchmark"] = [E[(E.spec == s.replace("NYT-clock benchmark, ", "")) & (E.row == r)].gap.iloc[0] for s, r in zip(b.spec, b.row)]
b.to_csv(f"{d}/earliest_clock_nyt_benchmark.csv", index=False)
# Gloucester
g = pd.read_csv(f"{d}/nj_gloucester_check.csv", parse_dates=["t"]); C = pd.read_parquet(f"{d}/county_series.parquet")
frozen = g[g.tot == 59784]; first_new = g[g.tot > 59784].t.min()
n_same = int(((C.race_id == 87302) & (C.county == "gloucester") & (C.D + C.R + C.O == 59784)).sum())
pd.DataFrame([dict(quantity="gloucester", civic_frozen_total=59784, frozen_from=frozen.t.min(), frozen_until=first_new, snapshots_at_frozen_total=n_same, report_total=int(g.report_total.iloc[0]), report_stamp=g.report_stamp.iloc[0],
                   civic_final=int(g.tot.iloc[-1]), nyt_final=int(g.nyt_final.iloc[0]), civic_final_over_nyt=g.tot.iloc[-1] / g.nyt_final.iloc[0], civic_final_over_report=g.tot.iloc[-1] / g.report_total.iloc[0], source="nj_gloucester_check.csv; county_series.parquet")]).to_csv(f"{d}/summaries/nj_gloucester_summary.csv", index=False)
# 04:05 bulk update
j = pd.read_csv(f"{d}/nj_0405_county_jumps.csv"); s = pd.read_csv(f"{d}/nj_save_gap_check.csv")
pd.DataFrame([dict(quantity="nj_0405_bulk_update", counties_changed=int((j.iloc[:, 1] > 0).sum()), counties=len(j), votes_added=int(j.iloc[:, 1].sum()), civic_behind_nyt_min_at_0359=float(s[s.t.str.startswith("2026-11-04 03:59")].civic_behind_nyt_min.iloc[0]),
                   max_gap_between_saves_min=float(s.gap_to_prev_min.max()), source="nj_0405_county_jumps.csv; nj_save_gap_check.csv")]).to_csv(f"{d}/summaries/nj_0405_summary.csv", index=False)
# informed calibration summaries are owned by code/informed_summaries.py and are not written here (A15)
# lag percentiles and speed headline rows
L = pd.read_csv(f"{d}/lag_distribution_summary.csv"); L.to_csv(f"{d}/summaries/lag_percentiles_summary.csv", index=False)
Q = pd.read_csv(f"{d}/quiet_window.csv"); Q.to_csv(f"{d}/summaries/quiet_window_summary.csv", index=False)
H = E[E.spec.isin(["market at snapshot + 2 min (row 1 type, count-rise snapshots only)", "Table 1 stale bound (t_{k-1} - 1)", "earliest clock e_k, residual lag 0 min", "earliest clock e_k, residual lag 10 min", "NYT-clock benchmark, earliest clock e_k, residual lag 0 min", "NYT-clock benchmark, earliest clock e_k, residual lag 10 min"])].copy()
H["base"] = "91 priced races, count-rise snapshots (3,300); unadjusted lead on this base 0.163 (0.074 trimmed), Table 1 row 1 on all snapshots 0.143 (0.072 trimmed)"
H.to_csv(f"{d}/summaries/speed_headline_summary.csv", index=False)
R = pd.read_csv(f"{d}/lag_random_summary.csv"); R.assign(role="stress test, not a realistic lag").to_csv(f"{d}/summaries/lag_random_stress_summary.csv", index=False)
print(pd.read_csv(f"{d}/summaries/nj_gloucester_summary.csv").T.to_string()); print(pd.read_csv(f"{d}/summaries/nj_0405_summary.csv").T.to_string()); print(b[["spec","row","gap","lo","hi"]].round(4).to_string())
