# Clean run, 2026-12-16

Run by Claude at the owner's request, not by the owner himself. Final numbers in the owner's rules come from the owner running the pipeline on a clean commit, so treat this as a reproduction check that the owner can repeat with the same commands.

**Commit.** `97584a6960f8bd5f8b46cf656552d7efc99273b5` (the repository was committed and clean; the run used a fresh `git clone` into a new directory with no derived parquet files and no local changes).

**Environment.** Python 3.13.5, pandas 3.1.2, numpy 2.5.5, scipy 1.18.1, pyarrow 26.0.1, 12 cores.

**Inputs.** The raw downloads were not re-fetched. The clone's `data/raw` pointed read-only at the original (`24126` files, 316M, `fetch_log.jsonl` md5 prefix `50cc0bb475ff482a`). Everything under `data/derived` that the steps below produce was regenerated from those raw files and the tracked inputs (`data/inputs/shift_2020_24.csv`, `sigma0_2024.json`).

**Steps, in order** (all exit 0; about 90 seconds in total): `parse_panel.py`; `nyt2026_s.py`; `run_scoring.py` (frozen defaults); `run_scoring.py --tuned2026 --shift loso2026 --s-source nyt --tag _tuned2026`; `run_scoring.py --spread 9 --tag _allspreads`; `assemble_table1.py`; `run_comparators.py`; `run_benchmark_family.py`.

**Result: byte-identical to the committed outputs.** `table1_civicapi.csv`, `table1_civicapi_allspreads.csv`, `scoring_civicapi/{races,snapshots,table1}.csv`, `scoring_civicapi_tuned2026/table1.csv`, `scoring_civicapi_allspreads/{table1,races}.csv`, `table_comparators.csv`, `table_family.csv` and `race_map.json` match by md5; `state_series`, `county_series` and `nyt_eevp_2026` parquet files are equal frame by frame. The bootstrap seeds are fixed in the code.

**Not rerun in this check** (their outputs were produced earlier and audited separately): the informed benchmark and its leave-one-state-out rows, the oracle searches, the speed analyses (earliest clock, quiet windows, surprise regression and its power simulation, which also needs the raw trade prints), the official-clock comparator, the selection and relaxed-rule scoring, the call analysis, and the site and paper builds. To repeat the check the owner can run the same commands from a fresh clone of the repository, with `data/raw` restored.

**Reference md5 (full):**

```
70a3957cd69f3fa1c954d16ff4db15d0  data/derived/table1_civicapi.csv
64f1ad2fcdf67d03a9351dc2faeebaaf  data/derived/table1_civicapi_allspreads.csv
66afef4be0d49333bf12fa8edc269be9  data/derived/scoring_civicapi/races.csv
0cb39655e51f18977fb3d07878d6e24c  data/derived/table_comparators.csv
12c26dbdf57a34fe679136789822f09e  data/derived/table_family.csv
```
