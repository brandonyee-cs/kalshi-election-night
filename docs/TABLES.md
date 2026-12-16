# Which shipped script writes each paper table and figure

The paper's tables are typeset by hand in `paper/main.tex`; no script generates the LaTeX. Each table's numbers are copied from the output files below, and the comments next to each table in `main.tex` give the row-by-row source. The only script that exports plotted series is `paper/export_data.py`. A "build script kept outside the repo" is not needed to rebuild any number: the producing script and file are listed here. Scripts run from `code/`; the order in `README.md` applies.

| Paper item | Output file(s) | Script that writes it |
|---|---|---|
| Table 1 rows 1 to 5, extra, fresh and stale rows | `data/derived/table1_civicapi.csv` (frozen) | `run_scoring.py` (primary, tuned-2026 and all-spreads runs), assembled by `assemble_table1.py` |
| Table 1 rows S2, S3 (Brier cells, unclipped) | `data/derived/table1_paper_export.csv`, `summaries/clip_arkansas_shares.csv`, `summaries/squared_deviation_share.csv` | `ship_summaries.py` |
| Table 1 rows S4 to S6, Table 2 (benchmark family, oracle minima, carry-forward comparators) | `data/derived/table_family.csv`, `family_versions.csv`, `count_weight_family.csv`, `family_tuned_multipliers.csv` | `run_benchmark_family.py` |
| Table 2 oracle rows | `data/derived/oracle_search.csv`, `oracle_min_inside_resample.csv` | `oracle_search.py`, `oracle_search_c.py` |
| Comparators C1 to C10 (A5) | `data/derived/table_comparators.csv`, `comparators_count_weight.json` | `run_comparators.py` |
| Figure 1 left (lag CCDF) | `data/derived/lag_distribution.csv` exported to `paper/data/ccdf.csv` | `speed_lag_dist.py`, then `paper/export_data.py` |
| Figure 1 right (New Jersey stamp-to-civicAPI delay) | `data/derived/nj_lag_direct.csv` exported to `paper/data/nj_early.csv`, `nj_late.csv` | `nj_lag_direct.py` (parsers in `nj_lag.py`), then `paper/export_data.py` |
| Lag percentiles in the text | `data/derived/lag_distribution_summary.csv`, `summaries/lag_percentiles_summary.csv` | `speed_lag_dist.py`, `speed_summaries.py` |
| Table 3 (earliest clock, NYT-clock variant, residual lag) | `data/derived/earliest_clock.csv`, `earliest_clock_nyt_benchmark.csv`, `earliest_clock_snapshots.csv`, `earliest_clock_paired.csv` | `speed_earliest_clock.py`, `speed_summaries.py`, `speed_paired.py` |
| Table 3 stale and fresh rows on all snapshots | `data/derived/table1_civicapi.csv` rows 6, 7, fresh; `lag_sensitivity.csv` | `run_scoring.py`, `lag_sensitivity.py` |
| Random-lag stress test | `data/derived/lag_random.csv`, `lag_random_summary.csv` | `speed_lag_random.py` |
| Quiet windows | `data/derived/quiet_window.csv`, `quiet_window_snapshots.csv` | `speed_quiet.py` |
| Poll-close floor | `data/derived/poll_close_floor.csv`, `poll_close_floor_summary.csv` | `speed_poll_close.py` |
| New Jersey checks (04:05 cluster, Gloucester) | `data/derived/nj_save_gap_check.csv`, `nj_0405_county_jumps.csv`, `nj_gloucester_check.csv`, `summaries/nj_0405_summary.csv`, `summaries/nj_gloucester_summary.csv` | `nj_lag_direct.py`, `speed_summaries.py` |
| Table 4 and the informed rows (T2.x) | `data/derived/table2_civicapi.csv`, `informed/race_gaps_table2.csv`, `scoring_informed_civicapi/*` | `run_scoring_informed.py` with `informed_benchmark.py`, `informed_data.py`, `informed_diagnostics.py` |
| Informed calibration and parameter summaries | `data/derived/summaries/informed_*.csv` | `informed_summaries.py` (not `speed_summaries.py`) |
| Figure 2 (price before the call), call statistics | `data/derived/calls/calls_races.csv`, `half_vote.csv`; plotted series `paper/data/call*.csv` | `calls.py`, then `paper/export_data.py` |
| Half-vote and leader-lost counts | `data/derived/halfvote_logloss.csv`, `halfvote_leader_lost.csv` (copy in `calls/`) | `run_benchmark_family.py`, `ship_summaries.py` |
| Table 5 (reliability by decile) | `data/derived/reliability.csv` | `run_benchmark_family.py` |
| Table 6 and power section | `data/derived/power/mde.csv`, `power_at_proposal_effects.csv`; `paper/data/trim_mde.csv` | `power.py`; `paper/export_data.py` for the trimmed minimum detectable lead |
| Figure 3 (selection ECDFs), dropped races, reweighting | `data/derived/selection/universe_status.csv`, `row1_races.csv`, `sensitivity.csv`, `breakeven.csv`, `reweighted_row1.csv`; `paper/data/ecdf_*.csv` | `selection.py`, then `paper/export_data.py` |
| Share counted (NYT eevp) and shift table | `data/derived/nyt_eevp_2026.parquet`, `data/inputs/shift_2020_24.csv` | `nyt2026_s.py`, `nyt_build_shift.py` |
| sigma0 | `data/inputs/sigma0_2024.json` | `fit_sigma0.py` |

Not shipped, by choice: `data/derived/scoring_civicapi/snapshots.csv` (holds Kalshi prices) and the v1 table with the 0.145 headline are cited in comments only. `races_scored.csv` in the material folder is `data/derived/scoring_civicapi/races.csv`; `README_repo.md` is this repository's `README.md`. `nj_lag.csv` was removed in A9f.
