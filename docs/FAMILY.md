# Benchmark family and the three-number table (amendment A8, 2026-12-15)

Specified in `docs/AMENDMENTS.md` (A8, committed before scoring). Code: `code/run_benchmark_family.py`; outputs `data/derived/table_family.csv`, `family_versions.csv`, `family_tuned_multipliers.csv`, `count_weight_family.csv`, `reliability.csv`, `halfvote_logloss.csv`, `halfvote_leader_lost.csv`. Gaps are log loss of the first-named forecast's rival minus its own, so positive means the market (or the benchmark in the third column) scores better. 91 priced races, 33 states, 95 percent state-cluster intervals, trims redone inside every resample. Table 1 files are unchanged.

## Three numbers

Intervals from 20,000 state resamples, seed 12345 (`table_family.csv`, boot 20000).

| Comparison | Row 1 (mean gap) | Row 3 (five largest dropped) |
|---|---|---|
| Market over poll-close price held fixed | 0.246 (0.164, 0.327) | 0.191 (0.114, 0.274) |
| Market over the weakest version in the family (minimum inside each resample) | 0.124 (0.054, 0.186) | 0.061 (0.019, 0.101) |
| Frozen benchmark over poll-close price held fixed | 0.103 (-0.042, 0.222) | 0.034 (-0.105, 0.153) |
| Memo: market over the frozen benchmark | 0.143 (0.070, 0.258) | 0.072 (0.031, 0.118) |

The weakest version is the one that gives the market the smallest lead in the sample: the 2020-only shift table with sigma0 0.064 on row 1 (0.124) and the pooled table with sigma0 0.064 on row 3 (0.061). Taking the minimum over the 18 fixed versions or over all 19 (the 19th is tuned on 2026) gives the same numbers, because the tuned version (tau multiplier chosen leave-one-state-out, lead 0.139 on row 1) is never the weakest. With the 2,000-resample, seed 20261215 pass the same rows read 0.124 (0.053, 0.186) and 0.061 (0.020, 0.101).

## Headline table with the hardest benchmark found (amendment A11)

Positive favors the market. Log loss, 91 priced races, 95 percent state-cluster intervals; rows marked "post hoc" were chosen using 2026 outcomes.

| Benchmark (comparator) | Row 1 | Row 3 (five largest dropped) | Median race gap |
|---|---|---|---|
| Frozen (pooled table, sigma0 0.0908) | 0.143 (0.070, 0.258) | 0.072 (0.031, 0.118) | 0.056 (-0.004, 0.093) |
| Weakest of the 18 pre-specified family versions, minimum inside each resample | 0.124 (0.054, 0.186) | 0.061 (0.019, 0.101) | 0.048 (-0.013, 0.079) |
| Count-only tuned leave-one-state-out on the priced races (T2.33, T2.35; A10.1, post hoc) | 0.120 (0.043, 0.227) | 0.050 (0.005, 0.099) | not computed |
| Post-hoc oracle search, sigma0 0.02 to 0.30 and tau x0.5 to x3 (319 versions), minimum inside each resample (A11a) | 0.112 (0.039, 0.176) | 0.045 (0.002, 0.089) | 0.004 (-0.022, 0.046) |

The oracle minima come from `oracle_search.csv` and `oracle_min_inside_resample.csv` (2,000 resamples, seed 20261215, so the frozen and family rows above, which use 20,000 resamples, differ from them only by resampling noise). Each oracle column is the minimum over versions for that statistic alone: row 1 is minimal at sigma0 0.02 with tau x0.75, row 3 at the same version, and the median at sigma0 0.02 with tau x0.5. At the row 1 minimum the median gap is 0.033 (-0.003, 0.066).

What the code does (`benchmark.prob_D`). With tau_e = k tau(s) and w = sigma0^2 / (sigma0^2 + tau_e^2), the probit of the forecast is sqrt(1-w) z0 + sqrt(w) m / tau_e, where z0 is the probit of the poll-close price and m the counted margin. Early in the count tau_e is much larger than sigma0, w is small, and the probit is z0 + (sigma0 / k^2) m / tau(s)^2. So early in the count the forecast depends on sigma0 and k only through c = sigma0 / k^2. The ridge is therefore not sigma0 times k, and it is not a fixed count weight. It is exact only early: late in the count tau_e is small and sigma0 still sets the confidence, so the family needs both c and sigma0. Numerically (`summaries/ridge_check.csv`, all priced-race snapshots, sigma0 moved from 0.08 to 0.001): at fixed c = 0.036 the mean absolute change in the forecast is 0.008 for share counted below 0.2, 0.019 for 0.2 to 0.5, 0.055 for 0.5 to 0.8 and 0.142 above 0.8; holding the product sigma0 k fixed it is 0.17 to 0.30 in every bin, and holding the ratio sigma0 / k fixed 0.19 to 0.36. At one early point (p0 0.5, m 0.03, s 0.1, c 0.036) the forecast is 0.5140, 0.5143, 0.5146, 0.5147 for sigma0 0.08, 0.04, 0.01, 0.001, against 0.5147 for the closed-form limit z = z0 + c m / tau(s)^2.

Because of the ridge, the minimum at sigma0 = 0.02 in the (sigma0, k) grid was a point on a path, not a corner: moving along the ridge toward sigma0 = 0 the lead keeps changing until the limit rule. The post-hoc search re-indexed by (c, sigma0) (A14b; c on 41 log-spaced points from 0.01 to 0.2, sigma0 from 0 to 0.30, 1,353 versions, minimum inside each of 2,000 state resamples, seed 20261215; `oracle_search_c_sigma0.csv`, `oracle_min_c_sigma0.csv`) finds the minimum in the interior of the c grid and away from the sigma0 = 0 limit:

| Statistic | Minimum over (c, sigma0) | Estimate (interval, minimum inside each resample) |
|---|---|---|
| Row 1 | c 0.031, sigma0 0.010 (k 0.57) | 0.111 (0.033, 0.171) |
| Row 3 (five largest dropped) | c 0.039, sigma0 0.005 (k 0.36) | 0.035 (-0.007, 0.083) |
| Median race gap | c 0.076, sigma0 0.005 | -0.010 (-0.032, 0.032); not stable, see below |

The lead is flat near sigma0 0 to 0.02 (row 1 minimized over c: 0.113 at sigma0 0, 0.111 at 0.005, 0.111 at 0.01, 0.112 at 0.02, 0.115 at 0.03, 0.120 at 0.05), so the limit is finite and the floor does not keep falling. The sigma0 = 0 limit (poll-close probit plus c m / tau^2) gives 0.113 on row 1 and 0.039 on row 3 at its best c. The median minimum moves between neighbouring grid points (-0.010 at sigma0 0.005, -0.007 at the limit, -0.004 at 0.01, 0.002 at 0.02) and should not be quoted as a stable value; what is stable is that the median interval includes zero against every benchmark tried.

Hardest benchmark found: c = 0.031 at sigma0 0.010 for row 1 (c = 0.036 is the (sigma0 0.02, k x0.75) version of the earlier grid, which scored 0.112 and 0.045). It is a benchmark that leans on the poll-close price early and adds a count term of size c m / tau^2. Final floor sentence: against the hardest count-only benchmarks found (the post-hoc (c, sigma0) minimum and the leave-one-state-out version), the mean lead is about 0.11 to 0.12 (lower limits 0.03 to 0.04), and with the five largest gaps dropped it is 0.035 to 0.050 (lower limits -0.007 to 0.005, so the trimmed lead is no longer distinguishable from zero against the best-in-sample version once the search is paid for); the median race gap's interval includes zero.

Status of the 19th family version: it tunes the tau multiplier on mean race log loss over all 408 scored races, an objective A10.1 discarded because lopsided races dominate it. It is retained in `table_family.csv` only with that caveat (lead 0.139 on row 1, 0.089 trimmed) and is superseded by the priced-race tuning (T2.33, T2.35), which is the row used above.

## Every version (2,000 resamples, seed 20261215)

| Version (fit year, tau multiplier, sigma0) | Count weight at s = 0.557 | Row 1 | Row 3 |
|---|---|---|---|
| 2020 only, x1, 0.064 | 0.35 | 0.124 (0.055, 0.220) | 0.064 (0.022, 0.106) |
| 2020 only, x1, 0.0908 | 0.52 | 0.134 (0.062, 0.237) | 0.070 (0.029, 0.113) |
| 2020 only, x1, 0.114 | 0.63 | 0.144 (0.070, 0.251) | 0.077 (0.036, 0.121) |
| 2024 only, x1, 0.064 | 0.63 | 0.145 (0.070, 0.262) | 0.069 (0.028, 0.114) |
| 2024 only, x1, 0.0908 | 0.77 | 0.169 (0.091, 0.286) | 0.084 (0.041, 0.135) |
| 2024 only, x1, 0.114 | 0.84 | 0.186 (0.105, 0.306) | 0.096 (0.049, 0.153) |
| Pooled, x1, 0.064 | 0.48 | 0.129 (0.056, 0.240) | 0.061 (0.021, 0.104) |
| Pooled, x1, 0.0908 (frozen) | 0.65 | 0.143 (0.068, 0.258) | 0.072 (0.031, 0.117) |
| Pooled, x1, 0.114 | 0.74 | 0.156 (0.080, 0.272) | 0.081 (0.039, 0.127) |
| Pooled, x1.5, 0.064 / 0.0908 / 0.114 | | 0.125 / 0.129 / 0.134 | 0.072 / 0.074 / 0.078 |
| Pooled, x2, 0.064 / 0.0908 / 0.114 | | 0.133 / 0.133 / 0.135 | 0.092 / 0.089 / 0.090 |
| Pooled, x3, 0.064 / 0.0908 / 0.114 | | 0.160 / 0.155 / 0.153 | 0.124 / 0.119 / 0.117 |
| Tuned on 2026 (LOSO multiplier), 0.0908 | | 0.139 (0.080, 0.215) | 0.089 (0.045, 0.132) |

Full intervals for every row are in `table_family.csv`. The count weight is 1/tau^2 over 1/sigma0^2 + 1/tau^2 at the median half-vote read (`count_weight_family.csv`): 0.52 for the 2020-only table and 0.77 for the 2024-only table at sigma0 0.0908, and 0.48 to 0.74 across the sigma0 interval for the pooled table. The review's 0.52, 0.77 and 0.48 to 0.74 reproduce exactly.

## Other rows of row 1 (frozen benchmark, 20,000 resamples, seed 12345)

| Statistic | Estimate (95% interval) | Minimum over the 18 versions, minimum inside each resample |
|---|---|---|
| Mean (row 1) | 0.143 (0.070, 0.258) | 0.124 (0.054, 0.186) |
| Five largest dropped (row 3) | 0.072 (0.031, 0.118) | 0.061 (0.019, 0.101) |
| Median race gap | 0.056 (-0.004, 0.093) | 0.048 (-0.013, 0.079) |
| Symmetric trim, five largest and five smallest dropped | 0.093 (0.053, 0.137) | 0.081 (0.038, 0.118) |
| Winsorized 5 + 5 | 0.105 (0.060, 0.160) | 0.085 (0.041, 0.132) |
| Market scored at the snapshot minute (t+0), mean | 0.138 (0.065, 0.253) | |
| Same, five largest dropped | 0.066 (0.026, 0.113) | |

The median race gap's interval reaches zero for the frozen benchmark and for the family minimum, as the review said. The t+0 row removes the two-minute edge: no snapshot lacked a candle at or before t (0 of 3,825), and the lead falls by 0.005 on row 1 and 0.006 on row 3. Market at t+0 over carry-forward: 0.241 (0.160, 0.320).

## Reliability and half-vote log loss

Reliability over all reads (`reliability.csv`, deciles of the predicted probability of a Democratic win; reads weighted equally, so races with many snapshots count more). On the 91 priced races the frozen benchmark is overconfident in the middle (mean prediction 0.49 against a realized frequency of 0.42 in decile 5, 0.63 against 0.46 in decile 6) and underconfident above 0.85 (0.90 against 0.98); the mean absolute calibration error weighted by reads is 0.052 for the benchmark, 0.114 for the poll-close price held fixed and 0.035 for the market. Across all 408 scored races the three are 0.034, 0.039 and 0.026. The benchmark is better calibrated than carry-forward in total, and the market is better calibrated than either; only the mid-range of the benchmark is off.

Log loss at the half-vote read (first snapshot with eevp 0.5 or more, clip 0.001; `halfvote_logloss.csv`):

| Sample | Carry-forward | Market | Frozen benchmark | Benchmark, tau x2 |
|---|---|---|---|---|
| All 296 races with a read and a price | 0.185 | 0.130 | 0.292 | 0.175 |
| 90 of the 91 row-1 races (p0 10 to 90, one has no half-vote read) | 0.462 | 0.287 | 0.546 | 0.427 |

These reproduce the review. The frozen benchmark loses to the fixed price at half vote in both samples. The review's calibration remark reproduces except for one cell: with the benchmark probability for the count leader between 0.5 and 0.7 (24 reads, mean 0.600) the leader won 25 percent of the time, and between 0.7 and 0.9 (39 reads, mean 0.834) it won 59 percent (the review says 61; `halfvote_leader_lost.csv`). The leader-lost counts (58, 60 and 49 under the three read definitions) now live in that file as a footnote, and Table 3 should be replaced by the reliability table.

## Brier cells of Table 1 rows S2 and S3, and the squared-deviation share (amendment A11c, A11d)

The Brier gap does not depend on the probability clip, and the shipped clip runs agree with row 1 on the point estimate (0.0461). Their intervals did not: `scoring_civicapi_clip0.01/table1.csv` and `scoring_civicapi_clip0.0001/table1.csv` print 0.027 to 0.068 where row 1 prints 0.028 to 0.072. Cause: those two directories were written by an earlier state of `run_scoring.py` whose bootstrap stream differs from the current one. Rerunning the current `run_scoring.py` with `--clip 0.01` and `--clip 0.0001` (tags `_clip0.01_chk`, `_clip0.0001_chk`; `races.csv` and `snapshots.csv` byte-identical to the shipped ones, so the point estimates and the Arkansas clip data are unaffected) gives Brier cells equal to row 1's, 0.046 (0.028, 0.072), and log loss intervals that differ slightly from the shipped ones: S2 0.128 (0.068, 0.208) against the shipped (0.073, 0.208), S3 0.159 (0.070, 0.304) against (0.075, 0.312). So the Brier cells were wrong because of stale intervals, and the S2 and S3 log loss intervals are also stale. The corrected cells are in `data/derived/table1_paper_export.csv` (shipped values kept alongside); `table1_civicapi.csv` is unchanged. The paper's table should take S2 and S3 from the export. The Arkansas race (86946) accounts for 88.7 percent of the clip 0.01 change in row 1 (-0.0135 of -0.0152) and 82.9 percent of the clip 0.0001 change (`data/derived/summaries/clip_arkansas_shares.csv`).

Share of the squared deviation of the 91 gaps from their mean (`data/derived/summaries/squared_deviation_share.csv`): the five largest gaps carry 0.842; the five largest absolute deviations from the mean, a set that includes the -0.367 race, carry 0.8465. The first number is the set the paper's sentence is about (the five races that the trim removes).

## Files added in this round (A11e)

`code/oracle_search.py` (widened), `code/ship_summaries.py`, `data/derived/oracle_search.csv` (v2), `oracle_search_v1.csv`, `oracle_min_inside_resample.csv`, `table1_paper_export.csv`, `summaries/squared_deviation_share.csv`, `summaries/clip_arkansas_shares.csv`, `calls/halfvote_leader_lost.csv` (copy of the file in `data/derived`, the path the paper comment cites), and the clip reruns `scoring_civicapi_clip0.01_chk/` and `scoring_civicapi_clip0.0001_chk/`. Every other path cited in `paper/main.tex`, `paper/export_data.py` and `paper/figure.md` already exists in the tree (`paper/data/trim_mde.csv`, the clip directories, `scoring_informed_civicapi/calibration_informed_rows.csv`, and the speed summaries under `data/derived/summaries/`); the Gloucester totals and the 2.96 and 0.47 figures are in `data/derived/summaries/nj_gloucester_summary.csv` and `informed_calibration_summary.csv`.
