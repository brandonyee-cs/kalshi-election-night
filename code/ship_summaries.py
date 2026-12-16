"""Amendment A11c-e: Brier-cell check for Table 1 rows S2 and S3, squared-deviation shares, Arkansas clip shares, and the corrected paper export.
Writes data/derived/table1_paper_export.csv (separate from table1_civicapi.csv, which is not touched), data/derived/summaries/squared_deviation_share.csv,
data/derived/summaries/clip_arkansas_shares.csv, and copies halfvote_leader_lost.csv to data/derived/calls/ (the path the paper comment cites).
Reads the clip rerun directories scoring_civicapi_clip0.01_chk and scoring_civicapi_clip0.0001_chk (made with the current run_scoring.py, --clip and --tag)."""
import os, shutil
import numpy as np, pandas as pd
from common import ROOT
D = f"{ROOT}/data/derived"; os.makedirs(f"{D}/summaries", exist_ok=True)
# --- corrected export of S2, S3 (and the base row 1 for reference)
rows = []
base = pd.read_csv(f"{D}/scoring_civicapi/table1.csv").iloc[0]; rows.append(dict(row="row 1", clip=0.001, source="scoring_civicapi/table1.csv", **{k: base[k] for k in ["races", "ll_gap", "ll_lo", "ll_hi", "br_gap", "br_lo", "br_hi"]}))
for rid, c in [("S2", "0.01"), ("S3", "0.0001")]:
    new = pd.read_csv(f"{D}/scoring_civicapi_clip{c}_chk/table1.csv").iloc[0]; old = pd.read_csv(f"{D}/scoring_civicapi_clip{c}/table1.csv").iloc[0]
    rows.append(dict(row=rid, clip=float(c), source=f"scoring_civicapi_clip{c}_chk/table1.csv (rerun, current code)", **{k: new[k] for k in ["races", "ll_gap", "ll_lo", "ll_hi", "br_gap", "br_lo", "br_hi"]},
                     shipped_ll_lo=old.ll_lo, shipped_ll_hi=old.ll_hi, shipped_br_lo=old.br_lo, shipped_br_hi=old.br_hi))
pd.DataFrame(rows).to_csv(f"{D}/table1_paper_export.csv", index=False)
# --- squared deviation shares
g = pd.read_csv(f"{D}/selection/row1_races.csv").gap_ll.values; assert len(g) == 91; d2 = (g - g.mean()) ** 2
big = np.sort(d2[np.argsort(g)[-5:]]).sum() / d2.sum(); absdev = np.sort(d2)[-5:].sum() / d2.sum()
pd.DataFrame([dict(set="five largest gaps (by gap_ll)", share=big), dict(set="five largest absolute deviations from the mean (includes the smallest gap)", share=absdev)]).to_csv(f"{D}/summaries/squared_deviation_share.csv", index=False)
# --- Arkansas clip shares
r1 = {c: pd.read_csv(f"{D}/scoring_civicapi{s}/races.csv").set_index("race_id") for c, s in [(0.001, ""), (0.01, "_clip0.01_chk"), (0.0001, "_clip0.0001_chk")]}
mid = r1[0.001].index[(r1[0.001].p0 >= .1) & (r1[0.001].p0 <= .9)]; out = []
for c in (0.01, 0.0001):
    dm = (r1[c].loc[mid].gap_ll.mean() - r1[0.001].loc[mid].gap_ll.mean()); ar = (r1[c].loc[86946].gap_ll - r1[0.001].loc[86946].gap_ll) / 91
    out.append(dict(clip=c, arkansas_gap_clip001=r1[0.001].loc[86946].gap_ll, arkansas_gap_at_clip=r1[c].loc[86946].gap_ll, row1_change=dm, arkansas_change=ar, arkansas_share=ar / dm))
pd.DataFrame(out).to_csv(f"{D}/summaries/clip_arkansas_shares.csv", index=False)
os.makedirs(f"{D}/calls", exist_ok=True); shutil.copy(f"{D}/halfvote_leader_lost.csv", f"{D}/calls/halfvote_leader_lost.csv")
pd.set_option("display.width", 200); print(pd.DataFrame(rows).round(4).to_string()); print(pd.read_csv(f"{D}/summaries/squared_deviation_share.csv")); print(pd.DataFrame(out).round(4).to_string())
