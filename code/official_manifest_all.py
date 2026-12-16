"""Combine the five sweep manifests (data/inputs/official/_manifests/group1..5.csv) into data/inputs/official/MANIFEST_ALL.csv with a usable-in-A17 column and a reason.
The group files are read, not edited. New Jersey's county reports were collected earlier and are in no group manifest, so they are added as one row."""
import glob, re
import pandas as pd
from common import ROOT
M = f"{ROOT}/data/inputs/official"
ren = {"fetched_at": "fetched_at_utc", "what_timestamp_means": "timestamp_meaning", "versions_available_1103_to_1105": "versions_available_11-03_to_11-05", "why_not_or_notes": "notes_or_block_reason",
       "why_not_reachable": "notes_or_block_reason", "terms_or_license_as_stated": "terms_or_license_notes"}
parts = []
for f in sorted(glob.glob(f"{M}/_manifests/group*.csv")):
    d = pd.read_csv(f).rename(columns=ren); d.insert(0, "group", f.split("/")[-1][:-4]); parts.append(d)
A = pd.concat(parts, ignore_index=True)
if A.columns.duplicated().any(): A = A.T.groupby(level=0).first().T   # group4 has two columns mapped to notes_or_block_reason
cols = ["group", "state", "source_name", "url", "local_path", "fetched_at_utc", "timestamp_meaning", "time_zone_stated", "granularity", "offices_covered", "versions_available_11-03_to_11-05", "reachable", "notes_or_block_reason", "terms_or_license_notes", "usefulness"]
A = A[[c for c in cols if c in A.columns]]
nj = dict(group="added (not in a group manifest)", state="NJ", source_name="New Jersey county election-night periodic reports (21 counties, PDFs)", url="see data/inputs/official/nj/_manifests/urls.txt", local_path="data/inputs/official/nj/2026-110[345]-*.pdf",
          timestamp_meaning="Printed as-of time of each report (generation time, Eastern); 11-04 and 11-05 reports are provisional and mail-in tables, not cumulative", time_zone_stated="Eastern (printed)", granularity="county (municipality lines)", offices_covered="US Senate and US House by district",
          **{"versions_available_11-03_to_11-05": "3 days of reports; only the 11-03 election-night report is cumulative"}, reachable="yes", notes_or_block_reason="Bergen layout parses to a wrong total and Cape May has a different column layout: 19 of 21 used", terms_or_license_notes="not recorded", usefulness="medium")
A = pd.concat([A, pd.DataFrame([nj])], ignore_index=True)

def classify(r):
    st, nm, reach, use = r.state, str(r.source_name), str(r.reachable).lower(), str(r.usefulness)
    if st == "KS" and ("Sedgwick" in nm or "Johnson" in nm): return "tally_delay", "Electionware county PDFs, printed generation time; 5 versions each on 11-03 to 11-04 parse and match civicAPI's county totals"
    if st == "IA" and "Black Hawk" in nm: return "tally_delay", "one election-night PDF at 59 of 59 precincts, printed generation time 10:20 PM CST; parses and matches"
    if st == "OR" and "Multnomah" in nm:
        n = int(re.search(r"Update #(\d+)", nm).group(1)); return ("tally_delay", "announced release time (publication clock) with run stamp as sensitivity; Senate and Governor county totals match civicAPI") if n <= 5 else ("no", "report published after 11-05, beyond civicAPI's Multnomah window (ends 11-06 03:02 UTC)")
    if st == "WA" and "Clark" in nm: return "tally_delay", "3 stamped reports, run time printed in header; WA-3 county total matches civicAPI exactly"
    if st == "WA" and "daily web results" in nm: return "no", "stamp unclear: HTTP Last-Modified times (11-04 23:11, 11-05 17:59, 11-06 19:03 GMT) are 18 hours or more after the count each file holds (the 11-03 file equals civicAPI's 04:26 UTC 11-04 King total); no clock inside the CSV"
    if st == "NJ": return "tally_delay", "existing nj_lag_direct input; 19 of 21 counties parse"
    if st == "NM" and "Last Updated" in nm: return "clock_only", "county last-update time, no tallies by version; compared with the time civicAPI's county total reached its level"
    if st == "ID" and "county ENR" in nm: return "clock_only", "county lastUpdated, no tallies by version"
    if st == "NC" and "S3 version listing" in nm: return "clock_evidence_only", "S3 upload times of 81 night versions; every GET of an old version returned 403, so no tally and no delay is computed"
    if st == "OK" and "Review of Results" in nm: return "clock_evidence_only", "narrative of when two counties' results reached the state site; no counts"
    if reach.startswith("no"): return "no", "blocked or not found; see notes_or_block_reason (bot challenges and WAFs were not bypassed)"
    if use == "none": return "no", "no usable result data"
    return "no", "final or single-snapshot data only, no election-night version history, or a single small county"
A[["usable_in_A17", "usable_reason"]] = A.apply(lambda r: pd.Series(classify(r)), axis=1)
A.to_csv(f"{M}/MANIFEST_ALL.csv", index=False)
print(len(A), A.usable_in_A17.value_counts().to_dict()); print(A.usefulness.value_counts().to_dict())
