# Working plan: civicAPI as the valid stand-in until Decision Desk HQ arrives

## What civicAPI identifies and what it does not

civicAPI keeps a county-level snapshot of every race roughly every 5 minutes on election night. Each snapshot carries the time civicAPI saved it. Its `last_updated` field equals that save time to within 0.1 seconds (checked on Alabama 2nd district: median gap 0.11 s), so it carries no separate release time.

A county change first visible at snapshot k therefore happened in (t_{k-1} - L, t_k], where L is civicAPI's scrape lag, unknown. On the 9,306 county changes parsed so far (partial download) the band t_k - t_{k-1} has median 7 minutes and 75th percentile 22.5 minutes. The speed share of the market's lead is bounded by scoring the market at its price from the minute before t_{k-1} (stale bound, smallest net lead) and from the minute before t_k (fresh bound, largest net lead). DDHQ's millisecond times collapse the band to a point. L is the one quantity civicAPI cannot supply; the Iowa and eight New Jersey county files with their own timestamps bound it.

This is the same argument the proposal makes ("civicAPI's times still bound the speed share from above and below"). The pilot's own "price from before each new count, median 60 minutes earlier" is the stale bound with AP's 15 to 120 minute spacing; civicAPI's 5 minute spacing makes the band roughly 10 times narrower than the pilot's.

## Status against the proposal

| Element | State |
|---|---|
| Race universe | 506 civicAPI races (435 House, 35 Senate, 36 Governor), the proposal's count |
| Kalshi match | winner events matched for 492 (425 House, 34 Senate, 33 Governor). Unmatched list in `data/match_report.txt` |
| County snapshots, poll close -30 min to +48 h | downloading, resumable, six shards; `data/DOWNLOADS_DONE` marks completion |
| Kalshi 1-minute bid/ask | downloading after snapshots finish |
| Benchmark (poll-close price read as expected margin, update on count) | built (`benchmark.py`); two inputs provisional, below |
| Table 1 rows 1 to 7 | run on the full data after the plan was frozen (tag `prereg-v1`, commit f1e053f): `data/derived/table1_civicapi.csv`, all-spreads variant `table1_civicapi_allspreads.csv`. 408 of 490 races with a market and a D or R winner scored after amendment A1 (82 not scored: 7 no NYT eevp, 43 no poll-close price within 60 minutes at spread 0.06 or less, 32 no snapshot in the window with all three prices; the scoreable count of 489 in `coverage.csv` makes it 408 and 81). Of the 408, 91 are priced 10 to 90 at poll close. Calls, selection and power (`docs/CALLS.md`) were rerun on this panel on 2026-12-15 (minimum detectable lead 0.138, reweighted row 1 0.142, expected dropped races priced 10 to 90: 4.3). Audited twice; not final |
| County release bounds | built (`timing.py: county_events`) |
| DDHQ swap | `ddhq_loader.py` written against assumed columns; edit `COLUMN_MAP` and build `ddhq_to_civicapi_race_ids.csv` when the file arrives |
| Official-file timing check (Iowa, eight NJ counties) | Result in `docs/LAG.md`: civicAPI is usually current but trailed four New Jersey counties by 9 to 639 minutes, and the net-of-speed lead loses significance at an assumed lag of about 10 minutes. NJ: all 21 counties' election-night (11/03) and daily 11/04, 11/05 reports saved in `data/inputs/official/nj/` (62 of 63 carry a printed as-of time; 11/03 reports are stamped 9:59 PM to 12:21 AM ET, with a vote-cast split by machine and mail-in). Each gives one dated tally per county to compare with civicAPI's first snapshot showing it, so one L estimate per county, not a release log. Matching not run until the NJ snapshots finish downloading. Iowa: not obtained; electionresults.iowa.gov returned an empty HTTP 202 from CloudFront to a plain request (not a challenge page; not investigated further), and the Wayback Machine was offline when first tried, county sites post final reports only (owner task) |
| Public website, paper | not started |
| Shift table (2020, 2024) | Jacob's Claude has no count snapshots (round 1, `not yet`); rebuilt from NYT election-night time series instead. `data/inputs/shift_2020_24.csv`: 839 House, Senate and Governor races (410 in 2020, 429 in 2024; 2022 not available from NYT), 91,403 snapshot rows, plus 50 presidential races per year kept out of the fit. 65 files skipped (uncontested, or no single D and R candidate). Built by `nyt_build_shift.py`, which never reads 2026 files |
| 2026 counts, all races | 506 of 506 races have county snapshots (median 27 per race); 490 have a Kalshi D and R market with candles, 489 scoreable (two or more snapshots, D or R winner). `data/derived/coverage.csv`. No scoring run |
| Kalshi pilot material from Jacob's side | received (round 2, `sound`): 2024 candles for 213 markets, six scripts, four result files. Not an input to the 2026 analysis; its spread rule is adopted below |

## Provisional or blocked inputs

1. **Past-margin shift table (replaces the 468-race AP table).** *Resolved with NYT feeds, see Status; the text below is the original problem.*  civicAPI has the 2020 to 2024 races but no snapshot history for them (race 115468, 2022, returns "no history found"), so it cannot supply the calibration. The pilot's AP counts copied from NBC are not on this machine. Until the owner supplies that file (`--shift file:<csv>` with columns race_id, s, margin, final_margin), `run_scoring.py` falls back to a leave-one-state-out fit on 2026 outcomes. That fallback is the proposal's "tuned on 2026" robustness row and cannot be the primary result.
2. **Prior margin uncertainty (sigma0).** The proposal takes it from Kalshi's margin markets. Only some races have one (KXGENERALMOV, mostly Senate). `--sigma0` defaults to 0.06 as a placeholder and is flagged in `run.json`.
3. **Share of expected vote.** The shift table is in NYT `eevp` units (AP or Edison expected-vote share). civicAPI's `percent_reporting` is a reporting-unit share, so using it for 2026 would mis-calibrate the benchmark. Recommendation: use NYT's 2026 `eevp`, joined to each civicAPI snapshot by last NYT update at or before the snapshot time (`nyt2026_s.py`, 498 of 506 races covered; `run_scoring.py --s-source nyt`). This is a source the proposal did not name, so it needs your decision before the plan is frozen. In the 2020 and 2024 files `eevp` is revised over the night and falls between snapshots in 24% of races, and in 2020 its source switches between Edison and AP within a race (`eevp_source` kept in the CSV).
4. **Price rule.** Jacob's pilot used the Kalshi midpoint only when the spread was 0.06 or less and otherwise carried the last value forward. `kalshi_prices.py` takes the midpoint at any spread. The plan must fix one rule; recommendation is the pilot's 0.06 filter, with all-spreads as a robustness row.

## Findings that change the design

- Kalshi closes each market at the call, not 48 hours after poll close. Pennsylvania Governor closed 01:13 UTC, 13 minutes after the polls; Michigan 7th closed the next day at 20:13 UTC. The scored window therefore ends at market close, and races called early contribute few snapshots. The proposal's "48 hours after polls close" describes the DDHQ delivery window, not the price window.
- The benchmark and market can only be compared while the market trades, so the "trailing candidate favored" claim applies to the open-market window only.

## Pre-registration

Frozen 2026-12-15 as tag `prereg-v1` after the owner delegated the open choices to the assistant. The earlier partial debug run is described below; the full run followed the freeze.

The proposal commits to a public plan that fixes every step and table row before scoring the full data. The scoring code has been run once on a partial download (110 races, 25 priced 10 to 90 percent) to debug it; those outputs were deleted and no choice here depends on them. `docs/PREREG.md` fixes the choices now so that the full scoring run happens after the plan is frozen.
