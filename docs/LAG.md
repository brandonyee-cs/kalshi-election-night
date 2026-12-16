# Lag between civicAPI and the other clocks, and what it does to the speed split

Post-freeze analyses of amendment A9 (2026-12-15, after the first review). Table 1 (`data/derived/table1_civicapi.csv`) is unchanged and byte-identical; nothing here restates a Table 1 row. Scripts are in `code/` (`speed_*.py`, `nj_lag_direct.py`), outputs in `data/derived/`. The summary of what can and cannot be bounded is in `docs/SPEED.md`.

## 1. How late is civicAPI relative to NYT (A9a)

`code/speed_lag_dist.py` takes each NYT update in a 2026 race whose statewide D+R fraction rises by at least 1 percentage point (6,093 events, 407 races) and finds the first civicAPI snapshot showing the same fraction (within 0.5 points). Delay is that snapshot's save time minus NYT's `greatest_updated_at`, positive when civicAPI is later. Both counts are normalized at the end of civicAPI's snapshot window, because the two sources differ in level. Events are in `data/derived/lag_distribution.csv`, percentiles in `lag_distribution_summary.csv`.

| Sample | Events | Median | 75th | 90th | 95th | 99th | civicAPI later |
|---|---|---|---|---|---|---|---|
| Primary, all offices | 6,093 | 1.35 | 10.5 | 59 | 143 | 1,080 | 91 percent |
| House | 4,936 | 1.35 | 10.5 | 68 | 149 | 1,129 | 91 percent |
| Senate | 596 | 1.38 | 8.6 | 37 | 95 | 1,034 | 93 percent |
| Governor | 561 | 1.34 | 12.6 | 44 | 102 | 1,422 | 90 percent |
| 91 priced races | 1,427 | 1.36 | 7.8 | 45 | 117 | 790 | 93 percent |
| Raw totals instead of fractions | 6,088 | 1.18 | 5.1 | 34 | 94 | 1,034 | 86 percent |
| Exploratory, NYT time before 12:00 UTC on 11-04 | 5,770 | 1.32 | 9.0 | 50 | 126 | 944 | 91 percent |

Minutes. The auditor's figures (median 1.2, 75th 4.9, 95th 49) come from no file on the branch. The median reproduces (1.2 to 1.4 across definitions, 1.18 on raw totals). The 75th percentile is 5.1 on raw totals, which reproduces the audit's 4.9, and 7.8 to 10.5 on fractions. The 95th percentile does not reproduce on any primary definition: it is 94 on raw totals and 117 to 149 on fractions, and the audit's 49 matches only the 90th percentile of the election-night subset (49.9). The paper should therefore quote the table above, with the matching definition stated, and not the audit's tail. The upper tail is heavy: about one event in six is more than 30 minutes late, and the 99th percentile is many hours (long stalls of single counties, see section 5 for New Jersey).

Which clock is earlier, and why it matters. NYT is earlier in 91 percent of events by a median of about 1.4 minutes, so civicAPI is the slower of the two clocks. Neither is a release time: both are the time a processor saw and published a count, so the true release is at or before the earlier of the two. This matters for the stale bound of Table 1 rows 6 and 7. That bound scores the market at the previous civicAPI save time, which is a lower bound on the release time only if civicAPI's own lag is zero. Where NYT showed a batch before civicAPI's previous save, the market price at that save may already contain it, which would make the market look better and overstate the net lead. Section 3 measures this directly and finds no difference on average (0.136 under both clocks), so the median lag does little harm; the cost sits in the minority of events that are tens of minutes late, which is what section 2 prices.

## 2. Random lag, a stress test (A9b)

This section is a stress test, not an estimate of the realistic lag. Drawing a lag from the empirical distribution and attaching it to an arbitrary snapshot puts lags of hours on snapshots where nothing was late, and mostly measures stale prices. The measure that uses each event's actual NYT time is the earliest-clock rescoring of section 3, which leads.

`code/speed_lag_random.py` redraws each snapshot's lag from the empirical delays above (floored at 0, so civicAPI already ahead counts as no lag) and rescores the stale bound at previous save time minus lag minus one minute. Twenty seeds, state bootstrap (1,000 draws, five largest gaps re-chosen in each draw for the row 7 type). Output `data/derived/lag_random.csv` and `lag_random_summary.csv`. With lag fixed at 0 the code returns 0.120 and 0.048, as in the uniform table below.

| Lag | Row 6 type (91 races) | Row 7 type (86 races) |
|---|---|---|
| None (L = 0) | 0.120 (0.045, 0.236) | 0.048 (0.006, 0.099) |
| Empirical lags, 20 seeds | 0.101 (seed range 0.095 to 0.106), mean lower limit 0.026, highest 0.034 | 0.029 (0.025 to 0.033), mean interval (-0.015, 0.079) |
| Empirical lags doubled | 0.096 (0.086 to 0.103), mean lower limit 0.019 | 0.024 (0.015 to 0.030), mean interval (-0.021, 0.074) |

Restricting the pool to election-night events changes nothing beyond 0.002. Under this stress the row 6 type lead stays near 0.10 with its lower limit above zero in 20 of 20 seeds, and the row 7 type falls to 0.03 with its lower limit above zero in none. A uniform 10 minute lag over-penalizes the market on most events, and random draws over-penalize it on arbitrary ones; neither says what the net lead is. The earliest-clock rows give the trimmed conclusion on actual timing: lower limit -0.002.

The uniform-L sweep stays as a stress test (`data/derived/lag_sensitivity.csv`, rerun on the v1.1 panel, trim fixed per L, so the row 7 type intervals are slightly narrower than with re-chosen trims):

| L (minutes) | Row 6 type (91) | Row 7 type (86) |
|---|---|---|
| 0 | 0.120 (0.049, 0.234) | 0.048 (0.003, 0.089) |
| 10 | 0.099 (0.029, 0.208) | 0.028 (-0.008, 0.064) |
| 20 | 0.084 (0.009, 0.201) | 0.012 (-0.036, 0.055) |
| 30 | 0.076 (0.004, 0.197) | 0.003 (-0.050, 0.048) |
| 60 | 0.045 (-0.032, 0.179) | -0.028 (-0.094, 0.029) |

Beyond about 60 minutes the stale price is too old to carry information about the count, so larger L mostly measures staleness (negative gaps at 120 and 240 minutes are expected). The headline total lead (row 1, 0.143) does not depend on timing.

## 3. Earliest-clock rescoring (A9c), the lead measure

Headline of the speed analysis: 0.136 with the benchmark on civicAPI's clock, 0.078 with both the market and the benchmark on the earlier clock (row 1 type; trimmed 0.047 and 0.022). The base for 0.136 is the 3,300 count-rise snapshots of the 91 priced races, where the unadjusted lead is 0.163 (0.074 trimmed), not Table 1's 0.143 on all snapshots.

`code/speed_earliest_clock.py` takes each civicAPI snapshot of the 91 priced races whose statewide D+R fraction rises (3,300 snapshots; 8,799 in all 408 scored races), finds the first NYT update showing at least half of that rise, and sets e_k to the earlier of the two clocks. The market is scored one minute before e_k, minus a residual lag r on the faster clock. Benchmark and counts at snapshot time as in Table 1. Output `data/derived/earliest_clock.csv`, per-snapshot panel `earliest_clock_snapshots.csv`. On 82 percent of these snapshots NYT is earlier, by a median of 1.0 minute.

| Market scored at | Row 1 type (91) | Row 3 type (86) |
|---|---|---|
| Snapshot plus 2 minutes (Table 1 row 1 timing, count-rise snapshots only) | 0.163 (0.075, 0.303) | 0.074 (0.030, 0.124) |
| Fresh bound, t_k - 1 | 0.157 (0.067, 0.290) | 0.066 (0.025, 0.123) |
| Stale bound, t_(k-1) - 1 | 0.136 (0.048, 0.264) | 0.047 (0.002, 0.099) |
| Earliest clock e_k - 1, residual lag 0 | 0.136 (0.052, 0.264) | 0.047 (-0.002, 0.101) |
| Earliest clock, residual lag 2 | 0.132 (0.045, 0.256) | 0.043 (-0.004, 0.098) |
| Earliest clock, residual lag 5 | 0.125 (0.039, 0.255) | 0.036 (-0.015, 0.090) |
| Earliest clock, residual lag 10 | 0.113 (0.028, 0.237) | 0.024 (-0.025, 0.079) |
| Latest non-showing time lb_k - 1, residual lag 0 | 0.147 (0.061, 0.282) | 0.056 (0.008, 0.109) |
| Latest non-showing time, residual lag 10 | 0.123 (0.039, 0.254) | 0.033 (-0.008, 0.088) |

On the same snapshots the lead falls from 0.163 to 0.136 (17 percent) when the market is scored before any clock showed the change instead of two minutes after the snapshot. The 0.136 is information plus speed minus the value of batch k: the benchmark keeps batch k while the market is scored before it appears, so 0.136 bounds information in neither direction. It is net of civicAPI's lag on the market side only, because the benchmark in that row still reads civicAPI's lagging margin. The public-reading part is estimated at 0.027 of 0.163 (17 percent; paired state-cluster interval 0.011 to 0.058) and 0.027 of 0.074 for the trimmed rows (0.011 to 0.059). This is a point estimate on the market side only. The benchmark's own lag adds a further 0.058: the difference between the civicAPI-clock lead at t+2 and the NYT-clock lead at e_k - 1 is 0.085 (0.031, 0.153), and 0.050 (0.018, 0.083) trimmed (`data/derived/earliest_clock_paired.csv`). It equals the civicAPI stale bound on the same snapshots (0.136, and 0.047 for the row 3 type), so replacing civicAPI's previous save by NYT's earlier showing does not move the bound on average. The row 3 type interval now reaches zero (-0.002, 0.101). Each minute of residual lag on the faster clock removes about 0.002 from both rows; at 10 minutes row 1 is 0.113 with an interval above zero and row 3 is 0.024 with an interval including zero. The latest non-showing bound is the other end of the bracket (a time at which no clock yet showed the change, so the price cannot yet reflect it if no feed lags the release): it gives 0.147 and 0.056.

Variant on one clock (`data/derived/earliest_clock_nyt_benchmark.csv`, with the caveat in the file). Rebuilding the benchmark from NYT votes and NYT eevp as of e_k (`NYT-clock` rows in the CSV) puts the share counted and the margin on the same clock and gives the benchmark the same information the earliest clock showed: row 1 type 0.078 (0.028, 0.151) and row 3 type 0.022 (-0.010, 0.073) at residual lag 0, falling to 0.056 (0.000, 0.135) and 0.000 at 10 minutes. This is 0.58 of the earliest-clock lead above on row 1 (about 40 percent less) and 0.479 of it on the trimmed row (0.022 against 0.047, about half less). Caution: the benchmark in this variant is no longer the pre-registered one. Its two inputs are on one clock and it sees the NYT count as of e_k, which is the first appearance of about half of the batch, so it is a better-informed forecaster than the Table 1 benchmark by construction. The variant shows how much of the headline depends on the benchmark being built from civicAPI's slower clock (F6 of the audit moved the share counted by 5 to 20 minutes and found little; moving the margin and the share together to the faster clock cuts the lead by about 40 percent, and by about half on the trimmed row), and it does not by itself say the Table 1 comparison is wrong.

## 4. What the New Jersey reports show (A9f)

`code/nj_lag_direct.py` writes `data/derived/nj_lag_direct.csv` with the 95 percent threshold the paper states: for each county's election-night report, the first civicAPI NJ Senate snapshot whose county total (D+R+O) reaches 95 percent of the report's ballots tallied, minus the report's stamp. The quantity is the stamp-to-civicAPI delay. It is not a lag bound: the stamp is the time the PDF was generated, and a tally can have been released well before or after it, so a positive value mixes civicAPI's lag with posting delay and a negative value only says civicAPI was ahead of the PDF. Nineteen of 21 counties are used; Bergen (the report layout parses to a wrong total) and Cape May (a different column layout) are not. The earlier `nj_lag.py` (99.5 percent threshold, ratio scaling, all-empty 11-03 rows) is reduced to the PDF parsers and its output `nj_lag.csv` is removed. The new file reproduces every row of the previously plotted `nj_lag_direct.csv`.

Results: civicAPI had at least 95 percent of the report tally before the stamp for 15 counties (3 to 151 minutes), and after it for 4: Union 9 minutes, Essex 29, Warren 86, Gloucester 639. The median delay is -21.9 minutes (-23.4 without Gloucester).

The 04:05 UTC cluster. Eight of 19 counties first cross at 04:05:08 UTC (`nj_save_gap_check.csv`, `nj_0405_county_jumps.csv`). It is not a save gap: civicAPI saved NJ Senate every 2 to 19 minutes through the evening (longest gap 19.2 minutes, 03:40 to 03:59), and the 03:59 and 04:05 saves are 5.9 minutes apart. It is a bulk update inside the data: 12 of 21 counties changed at that one save, adding 501,022 votes and 14.0 points of statewide share counted, after a stall in which civicAPI's NJ count fell behind NYT's by 12 minutes at 03:05, 29 at 03:21, 48 at 03:40 and 67 at 03:59 (the time since NYT showed the count that civicAPI was showing). At 04:05 civicAPI jumped to NYT's level (14 minutes ahead of it) and stayed within about 7 minutes of it afterwards. This is a genuine staleness episode of up to about an hour for most NJ counties, ended by a bulk update, and Essex's 29 minutes (its tally sat below 95 percent at 03:59 and crossed at 04:05) is part of it, not snapshot spacing. For the paper this means the NJ cluster is one event, not eight independent ones, and it is the same heavy tail as the 95th and 99th percentiles in section 1.

Gloucester. Not a name or matching problem: the county name matches, and civicAPI's final Gloucester total (113,196) is within 2.2 percent of NYT's (115,712) and 1.2 percent of the report (114,579), the same gap as the other counties. civicAPI's Gloucester feed was frozen at 59,784 votes (45.5 percent) from 02:19 to 14:07 UTC (33 snapshots with the same total) while the report stamped 03:28 UTC already had 114,579 ballots. So the 639 minutes is a real stale county feed in civicAPI, not scrape spacing, and it is not a lag bound because the stamp is not a release time. It is kept, flagged, and the medians are reported with and without it (`nj_gloucester_check.csv`). It is the clearest single example of why the lag distribution has an hours-long tail.

Median lag is about 1.4 minutes, but one event in six is more than 30 minutes late and the tail runs to hours, and civicAPI is the slower clock in 91 percent of events. Against the earliest public clock the lead is 0.136 with the benchmark on civicAPI's clock (trimmed 0.047) and 0.078 with both on the earlier clock (trimmed 0.022; 0.056 and -0.0003 with 10 minutes of residual lag), on a base where the unadjusted lead is 0.163. The random-lag stress test gives about 0.10 and 0.03 trimmed. None of this identifies speed, because the faster clock itself is only an upper bound on the release time; see `docs/SPEED.md`. The headline total lead (0.143) does not depend on timing and keeps its pre-registered reading.

Quiet-window bounds (`docs/SPEED.md`) use the same clocks. A next-window row (no count change from t to t + 2 + X) excludes speed only given that the earlier of the two clocks lags the release by less than X; civicAPI alone is more than 30 minutes late in about one event in six, so the condition rests on NYT being the earlier clock. The 24 races at X = 30 have an all-snapshot lead (0.144) equal to the full sample's; the 16 races at X = 60 (0.208) and the quiet snapshots themselves are atypical. Trimmed by their own quiet gap the next-window lower bounds are 0.025 (-0.005, 0.078) and 0.010, so they exclude zero only untrimmed.


## 5. Official-clock check (all states)

Post-sweep analysis of amendment A17 (2026-12-15); full write-up in `docs/OFFICIAL.md`, code `code/official_delay.py`, outputs `data/derived/official_delay.csv` and `official_delay_summary.csv`. The rule of section 4 is applied to every official source that parses and has a stated clock: the first civicAPI snapshot whose county total (D+R+O) reaches 95 percent of the official total, minus the stamp in UTC, positive when civicAPI is later. It is the stamp-to-civicAPI delay, not a lag bound, and a version counts only if the previous version of that county was below the threshold of it (otherwise the earlier snapshot already passes).

Headline rows (identifiable at 95 percent, one race per county and version), median in minutes with n: Sedgwick KS 8.2 (3), Johnson KS 10.8 (3), Black Hawk IA -44.4 (1), Multnomah OR 3.7 (4; stamp is the announced release, 40 on the run stamp), Clark WA 24.6 (3), New Jersey -21.9 (19, as in section 4). Pooled without New Jersey: median 8.6, quartiles 6.2 and 15.9, 86 percent positive, maximum 32.7 (n = 14); pooled with it: median -3.0, quartiles -25.9 and 10.5 (n = 33), with the New Jersey tail (Gloucester 639, Warren 86) beyond an hour in 2 of 33 rows. Two end-of-count clocks without tallies give Idaho 1.4 (23 counties updated on election night, quartiles 1.05 and 1.8) and New Mexico 6.6 (24 counties), against the time civicAPI's county total reached 99 percent of its own final level. Counties whose official last update came after election night (Canyon and Jerome ID, Otero, San Miguel and Taos NM) show civicAPI at that level only at the end of its window, 18 to 28 hours later, with wide brackets because civicAPI's history thins out after election night. King County WA is dropped (its file times do not date its contents) and North Carolina's upload times are clock evidence only (81 night versions, 403 on every old version).

What it says about the earlier-clock analysis. It fits the NYT-clock result and does not replace it. Where the official clock is a load or publication time (Idaho, Multnomah's announced releases) civicAPI follows it by about a minute or two, as the median of 1.35 minutes in section 1 would suggest; where it is a generation time the delay is 6 to 33 minutes with no identifiable row beyond 33 outside New Jersey; and the hour-plus tail of section 1 has official-clock counterparts in New Jersey and in the late official loads of New Mexico and Idaho. Counties are few (14 non-NJ units), stamps are not release times and versions are serially dependent, so no rate, bound or statewide lag follows, and the report stamps are not a faster clock than civicAPI (civicAPI already held the tally at the stamp in 17 of 33 headline rows), so they cannot replace NYT in section 3. The residual-lag sweep of 0 to 10 minutes covers the typical official-clock delay; no speed row changes.
