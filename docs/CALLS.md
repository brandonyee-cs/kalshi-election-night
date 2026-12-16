# Race calls, sample selection and power (no Decision Desk HQ data)

Scripts: `code/calls.py`, `code/selection.py`, `code/power.py`. Outputs: `data/derived/calls/`, `data/derived/selection/`, `data/derived/power/`. Nothing here edits `run_scoring.py`, `docs/PREREG.md` or anything under tag `prereg-v1`; the scoring logic in `selection.py` is a copy with extra settings, and at the primary setting it reproduces `data/derived/scoring_civicapi/races.csv` exactly (408 races, gaps equal). All three scripts were rerun on 2026-12-15 after amendment A1 (spread rounding), so every number below is on the v1.1 panel of 408 scored races, 91 of them priced 10 to 90 at poll close; the first version of this file described the pre-A1 panel (407 and 90). `data/derived/calls/half_vote.csv` is now the unfiltered table of all 362 races with a half-vote read under any of the three definitions (it used to hold only the 333 with the primary read, which is why its leader-lost counts for the other two definitions were 58 and 47 instead of 60 and 49). Primary inputs throughout: spread cap 0.06, NYT eevp as the share counted, `data/inputs/shift_2020_24.csv`, sigma0 0.0908. All numbers below are from civicAPI timestamps, so every timing statement carries the snapshot band described in `docs/PLAN.md`. Not audited.

## 1. Race calls against the price path

Of the 489 scoreable races, 431 carry a `called_at` value in some snapshot and 58 never do within the download window. `called_at` is the call time as published by civicAPI, not an independent record. The first snapshot carrying it trails the field value by 0.8 minutes at the median (75th percentile 2.2, 90th 40, 95th 115, maximum 27 hours), and for 65 races the gap exceeds 5 minutes because civicAPI saves a snapshot only when something changes, so some calls were backfilled hours later. The field value is used as the call time and every call time here is approximate; for 45 races the first appearance is more than 30 minutes after the stamp, so dating calls by first appearance would be wrong. Calls come a median 130 minutes after poll close (quartiles 80 and 203). The called winner equals the market's resolved winner in 430 of 431 races. The exception is South Carolina Senate, which civicAPI first called for the Republican at 02:58 UTC and corrected to the Democrat 2 minutes later; the market priced the Democrat at 0.994 at the first call, so the miscall did not move it. New Mexico Senate shows a placeholder party label in early snapshots, handled by matching candidate names to the final race file.

Kalshi closes a market near the call but not at it: the close is before the call in 150 of 431 races, and the median close is 8.5 minutes after the call (quartiles minus 5 and plus 40, with a few days-late closes). A price at the call minute therefore exists for 275 races, and for the rest the last price before close is used where noted.

Price of the eventual winner before the call (all races with a call, then the 60 of them priced 10 to 90 at poll close).

| Read at | All: n | mean | median | min | Priced 10 to 90: n | mean | median | min |
|---|---|---|---|---|---|---|---|---|
| 60 min before | 368 | 0.971 | 0.976 | 0.710 | 56 | 0.956 | 0.975 | 0.710 |
| 30 min before | 355 | 0.978 | 0.981 | 0.860 | 55 | 0.977 | 0.988 | 0.870 |
| 15 min before | 337 | 0.981 | 0.986 | 0.840 | 50 | 0.981 | 0.989 | 0.876 |
| 5 min before | 308 | 0.985 | 0.990 | 0.840 | 41 | 0.986 | 0.991 | 0.876 |
| call minute | 275 | 0.988 | 0.990 | 0.920 | 38 | 0.992 | 0.994 | 0.953 |
| last price before close | 431 | 0.992 | 0.992 | 0.972 | 60 | 0.994 | 0.995 | 0.975 |

The sample shrinks toward the call because markets that closed earlier drop out of each row. The eventual loser was never priced above 0.5 at the call (price at call or at close, 423 races; the lowest winner price is 0.920). On this evidence the call adds almost no information to the price: the median winner price is already 0.976 an hour before.

Minutes before `called_at` at which the winner's price first reached each level. "First" is the first minute at or above the level; "stable" is the start of the final unbroken stretch at or above it through the call (or through close if the market closed earlier).

| Level | Sample | Rule | n | Median | Quartiles | Share before the call |
|---|---|---|---|---|---|---|
| 0.95 | all with call | first | 431 | 210 | 173 to 287 | 0.995 |
| 0.95 | all with call | stable | 427 | 184 | 124 to 249 | 1.00 |
| 0.99 | all with call | first | 319 | 42 | 6 to 119 | 0.84 |
| 0.99 | all with call | stable | 234 | 31 | 10 to 82 | 1.00 |
| 0.95 | priced 10 to 90 | first | 60 | 142 | 81 to 299 | 1.00 |
| 0.95 | priced 10 to 90 | stable | 60 | 104 | 56 to 180 | 1.00 |
| 0.99 | priced 10 to 90 | first | 54 | 69 | 20 to 135 | 0.91 |
| 0.99 | priced 10 to 90 | stable | 43 | 25 | 9 to 67 | 1.00 |

Some races never reach 0.99 before their market closes (112 of 431), which is why n falls. The per-race table is `data/derived/calls/calls_races.csv`.

### The half-vote descriptive statistic

The read is the first civicAPI snapshot at or after poll close whose NYT eevp is at least 0.5, with the price at that snapshot plus 2 minutes and the benchmark computed by the `benchmark.py` functions with the primary inputs. 333 races have a read with the market still open; in 58 of them the count leader was the eventual loser (the proposal's pilot: 54 of 289).

| Definition of "about half" | Races where leader lost | Price favored winner | Benchmark favored winner | Both defined: price | Both defined: benchmark |
|---|---|---|---|---|---|
| First snapshot with eevp 0.5 or more (primary) | 58 (57 priced) | 49 of 57 | 19 of 57 | 48 of 56 | 18 of 56 |
| Last snapshot with eevp below 0.5 | 60 | 49 of 57 | 41 of 58 | 48 of 56 | 39 of 56 |
| Snapshot nearest 0.5, within 0.1 | 49 | 39 of 46 | 21 of 49 | 39 of 46 | 18 of 46 |

The market number is stable across definitions (49 of 57 for the first two, 39 of 46 for the third). The benchmark number swings from 19 of 57 to 41 of 58 depending on whether the read sits just after or just before the 0.5 crossing. The primary read sits at a median eevp of 0.557 (mean 0.60) in these races, where the frozen benchmark gives the count a weight of about 0.64 against 0.36 for the poll-close price (the shift sd tau is 0.069 against sigma0 of 0.091; `data/derived/comparators_count_weight.json`), while a read just below 0.5 has tau above 0.087 and the prior dominates. The pilot's benchmark figure of 47 of 49 did not reproduce here and is not a target of this analysis: the pilot benchmark leaned much more on the opening price than the frozen one does. On the 56 leader-lost races with both prices the poll-close price alone favored the winner in 49, the frozen benchmark in 18, the benchmark with sigma0 0.06 in 27, and the benchmark with tau doubled in 45. Those races are also selected because the count leader lost, which favors any forecast that leans on the prior. Among the 56 of those 57 races with a poll-close price, the opening price strictly favored the eventual winner in 49 and sat at exactly 0.5 in one (VA-5, race 87465), so the half-vote price (49 of 57) adds nothing over the opening price. Among the 30 leader-lost races priced 10 to 90 at poll close the price favored the winner in 23 and the benchmark in 7. Amendment A5 (`docs/AMENDMENTS.md`) scores the market against the poll-close price held fixed and against the frozen benchmark side by side.

Eight leader-lost races had the market favoring the loser (race ids 81004, 86918, 87012, 87221, 87303, 87304, 87323, 87451). Three races went the other way, with the leader the winner and the market favoring the trailing loser (North Carolina 5, 6 and 14). The market favored the trailing candidate in 52 of 313 priced reads. The per-race file is `data/derived/calls/half_vote.csv`.

## 2. Who run_scoring.py drops

Of 490 races with a market and a D or R winner, 408 are scored and 82 are not (of the 489 scoreable races in `coverage.csv`, which requires two or more snapshots, 81 are not scored). The reasons, replayed with the same code path, are 7 without NYT eevp, 43 without a poll-close price within 60 minutes at spread 0.06 or less, and 32 others. The others all have a poll-close price but no snapshot between poll close and market close with a price at all three read times, mostly because the market closed or went quiet early. "Margin" below means the Democratic minus Republican margin of the last downloaded civicAPI snapshot, which is not always a final margin (118 of the 408 scored races stop below 95 percent reporting, and California is partial); it is used here only as a descriptive proxy for closeness.

| Status | House | Senate | Governor | Total | Median absolute last downloaded margin |
|---|---|---|---|---|---|
| Scored | 353 | 28 | 27 | 408 | 0.17 |
| No NYT eevp | 5 | 2 | 0 | 7 | 0.21 |
| No poll-close price within 60 min | 43 | 0 | 0 | 43 | 0.32 |
| No snapshot in window | 23 | 4 | 5 | 32 | 0.37 |

Dropped races are all-House for the price reason and lopsided: the mean absolute last downloaded margin is 0.40 for the two largest groups against 0.22 for scored races, and 7 percent of dropped races finished within 0.116 (the 10 to 90 band at sigma0) against 39 percent of scored. Of the 43 without a poll-close price, 37 have a spread-0.06-or-less candle that is 64 to 119 minutes old (median 93), so the 60 minute cap, not a missing market, is the reason for them; the other 6 have no such candle before poll close, 4 of them no candle at all. Fitting the share priced 10 to 90 at poll close on the scored races (logit on absolute last downloaded margin and a Senate indicator, coefficient on margin minus 29.6 with standard error 3.8; the margin-based proxy Phi(margin / sigma0) correlates 0.957 with the actual poll-close price) predicts that 4.3 of the 82 dropped races would be priced 10 to 90: 1.9 of the 43, 1.4 of the 7 and 0.9 of the 32.

Sensitivity of Table 1 row 1 (log loss lead, 95 percent state-cluster bootstrap, seeded):

| Setting | Races scored | Races priced 10 to 90 | Row 1 gap | 95 percent interval | Gap of the newly priced 10 to 90 races | Stale bound row |
|---|---|---|---|---|---|---|
| Primary (60 min) | 408 | 91 | 0.143 | 0.068 to 0.258 | | 0.120 (0.043 to 0.240) |
| Poll-close price up to 120 min old | 441 | 92 | 0.141 | 0.068 to 0.256 | 1 race, mean minus 0.068 | 0.118 (0.046 to 0.233) |
| Up to 360 min old | 441 | 92 | 0.141 | 0.066 to 0.254 | same 1 | 0.118 |
| Any age | 441 | 92 | 0.141 | 0.068 to 0.251 | same 1 | 0.118 |
| All spreads, 120 min | 442 | 92 | 0.141 | 0.070 to 0.250 | 1 race, mean minus 0.055 | 0.117 (0.043 to 0.232) |
| 120 min, plus the 7 no-eevp races on civicAPI share | 448 | 94 | 0.142 | 0.070 to 0.250 | 3 races, mean 0.095 | 0.119 (0.047 to 0.222) |

Loosening the staleness cap adds 33 races but only 1 priced 10 to 90, because the added races are the lopsided ones. Reweighting the 91 by the inverse of the fitted chance of being scored given office and last downloaded margin (weights 1.07 to 1.20) gives 0.142 (0.073 to 0.251). Within the 91, the gap shrinks with distance from a tie: mean 0.238 for the closest third, 0.152 for the middle, 0.036 for the widest, so dropping lopsided races, if anything, removes races with small gaps. For the dropped priced 10 to 90 races to move the estimate to the lower interval limit of 0.068, their mean gap would have to be minus 1.53 with 4.3 such races, minus 0.73 with 8.6 and minus 0.33 with 17.1; the lowest single gap among the 91 is minus 0.37. Selection on the price rule cannot erase row 1. It does not touch the other risk to row 1, which is the five-race tail (section 3).

Scoring the dropped races under a relaxed price rule (amendment A19.1, `code/selection_relaxed.py`, post hoc; outputs `data/derived/selection/relaxed_rows.csv` and `relaxed_races.csv`). The relaxed rule keeps every yes midpoint whatever its spread and carries the last quote to each read time until market close, with no age cap at poll close; the seven races without NYT eevp use the civicAPI percent reporting as the share counted. All 82 dropped races have some candle. Of them 41 can be scored under the relaxed rule. The other 41 cannot: 37 have no snapshot in the window for which a quote exists at all three read times (cause not checked race by race, probably a market that closed or went quiet early), and 4 have no candle before poll close. By the relaxed poll-close price, 3 of the 41 fall in the 10 to 90 band: FL Senate (race 87068, price 0.155, gap 0.253), WI House (race 87488, price 0.230, gap minus 0.055) and OH Senate (race 87527, price 0.805, gap 0.100). The other 38 sit outside the band, and the mean gap over all 41 is minus 0.002. With the three added, row 1 is 0.142 (0.071 to 0.253) on 94 races against 0.143 (0.068 to 0.258) on 91, and the stale-bound row is 0.119 (0.045 to 0.229) against 0.120 (0.045 to 0.236). Trimmed of the five largest gaps, re-chosen in each of 2,000 state resamples, the row is 0.073 (0.031 to 0.116) on 89 races against 0.072 (0.033 to 0.116) on 86. As a worst case, giving each of the three added races the lowest gap among the 91 (minus 0.367) gives 0.127 (0.055 to 0.245), and 0.057 (0.017 to 0.105) trimmed. Two of the three added races are Senate races whose share counted comes from civicAPI and not from eevp, so they are the weakest of the added rows. The fitted proxy above expected 4.3 dropped races in the band; the relaxed rule found 3 among the 41 it can score, and it cannot see the other 41.

## 3. Power with the realized sample

The proposal states 80 percent power for a log loss lead near 0.08 overall, 0.07 net of speed and 0.02 for speed, with 88 races in 34 states. The realized sample is 91 races priced 10 to 90 in 33 states. Standard errors are cluster-robust by state (CR1); the minimum detectable effect uses a two-sided 5 percent test with t quantiles on 32 degrees of freedom.

| Measure | Races | States | Mean | Per-race sd | Cluster SE | Design effect | MDE at 80 percent |
|---|---|---|---|---|---|---|---|
| Total lead | 91 | 33 | 0.143 | 0.455 | 0.048 | 1.00 | 0.138 |
| Lead net of speed (stale bound) | 91 | 33 | 0.120 | 0.457 | 0.048 | 1.01 | 0.139 |
| Speed effect (total minus stale) | 91 | 33 | 0.024 | 0.031 | 0.0024 | 0.55 | 0.007 |
| Total lead, five largest gaps dropped | 86 | 32 | 0.072 | 0.172 | 0.018 | 0.91 | 0.051 |
| Stale-bound lead, five largest dropped | 86 | 32 | 0.048 | 0.175 | 0.018 | 0.91 | 0.052 |

The proposal's 0.08 at 80 percent power implies a standard error of 0.029, which is a per-race sd near 0.27 if races were independent. The realized sd is 0.455, so the minimum detectable total lead is 0.138, about 1.7 times the 0.08 the proposal promised, and the realized row 1 estimate of 0.143 sits right at that limit. At the realized standard errors the chance of detecting the proposal's effect sizes is 37 percent for a total lead of 0.08 (35 percent in a state-cluster bootstrap simulation that keeps the realized skew), 29 percent for a net lead of 0.07 (19 percent in the simulation), and effectively 100 percent for a speed effect of 0.02 (the paired difference has a tiny sd, but the stale bound moves the price by construction, so this is not evidence that the speed share is identified; that needs the exact release times). These are post hoc power figures built on the realized standard error, so the simulation values are the more honest ones.

The widths follow from the tail. The distribution of per-race gaps has median 0.056, a 95th percentile of 0.546 and a maximum of 3.913 (Arkansas 2nd district, where the benchmark gave the eventual winner a probability of 0.00004). The five largest gaps account for 85 percent of the squared deviation from the mean. The row 1 bootstrap interval, 0.068 to 0.258, is asymmetric for that reason; the symmetric t interval would be 0.046 to 0.241. Without the five largest races the interval is 0.033 to 0.116 (the trim redone inside each resample, amendment A2) and the minimum detectable lead is 0.051, which the 0.072 estimate clears; the net-of-speed lead there is 0.048 (0.004 to 0.093) against a detectable 0.052. State clustering barely matters (design effect near 1.0), so the 34 versus 33 states difference is immaterial; the loss of power relative to the proposal is the variance of the gap, not the count of races.

## Weakest points

1. The benchmark half-vote statistic depends on which snapshot stands in for half the vote and on how count-driven the benchmark is (count weight about 0.64 at the half-vote read); the pilot's benchmark figure did not reproduce and is not a target. The market number is the only part that compares across designs.
2. All timing here rests on civicAPI save times and a 5 to 7 minute snapshot band, and 150 of 431 markets close before the call, so price-at-call statistics cover only 275 races and the timing of the 0.99 crossing is censored.
3. The selection bound uses a fitted proxy for the dropped races' poll-close prices (4.3 expected priced 10 to 90) and assumes the gap of unobserved races resembles observed ones; the actual prices were observed for only the 33 races that the 120 minute cap recovers.
