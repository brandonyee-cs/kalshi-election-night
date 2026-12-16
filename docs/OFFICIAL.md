# Official-clock check: how long after the official stamp did civicAPI show the same county tally

Post-sweep analysis of amendment A17 (2026-12-15, written into `docs/AMENDMENTS.md` and committed before any number below was computed). Table 1 and every earlier number are unchanged. Code: `code/official_delay.py` with parsers in `code/official_parsers/`, and `code/official_manifest_all.py`. Outputs: `data/derived/official_delay.csv` (one row per source, county, version and race), `official_delay_summary.csv`, `official_clock_only.csv`, `official_nc_clock.csv`, and `data/inputs/official/MANIFEST_ALL.csv`. Everything was computed from files already saved; nothing was fetched.

The measured quantity is the stamp-to-civicAPI delay of `docs/LAG.md` section 4. For a county and an official report, it is the time of the first civicAPI snapshot whose county total (D+R+O of the matched race) reaches 95 percent of the official total, minus the report's stamp converted to UTC, in minutes; positive means civicAPI was later. It is not a lag bound. The stamp is the time a report was generated or announced, a tally can have been posted earlier or later, so a positive value mixes civicAPI's scrape lag with the official site's own posting delay, and a negative value only says civicAPI already had the tally when the report was stamped.

## 1. What was swept and what was reachable

Five agents swept 51 jurisdictions (50 states and DC) for election-night results that carry a time. The five manifests list 109 sources; New Jersey's county reports were collected earlier and are in no manifest, so `MANIFEST_ALL.csv` adds them as row 110.

| | Count |
|---|---|
| Sources listed | 110 |
| Reachable, files saved (yes) | 57 |
| Partly reachable (final files only, one page of several, listing without contents) | 28 |
| Not reachable | 25 |
| Jurisdictions with at least one reachable source | 46 |
| Jurisdictions where nothing was reachable (AZ, KY, NH, SC, WV) | 5 |
| Usefulness as the agents graded it: high / medium / low / none | 2 / 13 / 61 / 34 |
| Usable here for a tally delay (6 sources, 10 manifest rows) | 10 |
| Usable as an end-of-count clock only (NM, ID) | 2 |
| Clock evidence only, no tallies (NC upload times, OK narrative) | 2 |
| Not usable | 96 |

Most reachable sources hold only the final or certified count, a single live snapshot, or a version that overwrote the earlier ones (Enhanced Voting and Clarity serve only the latest publish; Hawaii, Maryland and Montana overwrite in place). Of the 85 reachable or partly reachable rows, 14 are used here.

Blocked sources. The 25 unreachable rows were refused or missing. By the agents' notes: Cloudflare challenges (AZ, MO, TX), Imperva Incapsula (NV, PA), Akamai (NH), a Radware captcha (MN), CloudFront or AWS WAF blocks and empty 202 challenge responses (IA state site, WV, TN, SC, the Clarity hosts for MO and PA, DuPage IL, Ohio county boards), plain 403 pages (Cook IL, Scott IA, KY, NY, OH, OK, WI), and paths that returned 404 or no longer exist (OR, WA, Dallas TX, NH's electionstats). Nothing was bypassed: no challenge was solved, no addresses or browser fingerprints were rotated, and the only repeats were plain requests to the same paths (nine in Iowa) with the same result. NC's S3 listing is public, but every request for an old version returned 403 (81 of 81), so the contents of the night files are not available. The per-row reason is in `notes_or_block_reason` of `MANIFEST_ALL.csv`.

## 2. The usable sources

| Source | Official clock and meaning | Versions used | Race matched to civicAPI | Zone (assumption) |
|---|---|---|---|---|
| Kansas, Sedgwick County | Electionware page footer, report generation time (PDF CreationDate is 1.3 to 2.1 minutes later) | 5 (11-03 7:04 PM to 11-04 2:42 PM) | US Senate (87162), US House 4 (87161) | Central, CST (UTC-6; DST ended 11-01) |
| Kansas, Johnson County | Same; the Wednesday version prints 4:43 PM but the PDF was created 9.3 minutes later | 5 (Advance, Updates 1 and 2, Final, Wednesday) | US Senate, US House 3 (87160) | Central, CST |
| Iowa, Black Hawk County | Electionware footer 10:20 PM, 59 of 59 precincts, generation time | 1 | US Senate (87151), Governor (87152), US House 2 (87148) | Central, CST |
| Oregon, Multnomah County | Announced release ("Released at 8 PM, Nov. 3"), a publication clock, used as the stamp; the run stamp printed in the report is 22 minutes to 1.9 hours earlier and is kept as `stamp_alt_utc` | 5 (Updates 1 to 5) | US Senate (87374), Governor (87375) | Pacific, PST (UTC-8), from the printed text |
| Washington, Clark County | Run time and run date in the header, generation time | 3 (reports 1 to 3) | US House 3 (87516) | Pacific, PST |
| New Jersey, 19 counties | Printed as-of time, generation time (`docs/LAG.md` section 4) | 1 each (the election-night report) | US Senate (87302) | Eastern, EST |

Decisions taken while verifying each file against civicAPI.

- Kansas Governor is not on civicAPI's race list (`race_map.json` has the Senate and four House races for Kansas), so only the Senate and House rows exist. The Friday 11-06 versions of both counties fall outside the 11-03 to 11-05 window of the brief and are not used.
- Multnomah reports 6 to 10 were published after 11-05 and after civicAPI's Multnomah series ends (11-06 03:02 UTC), so only Updates 1 to 5 are used. Updates 3 and 4 do not carry the date in their release line ("Released at midnight", "Released at 4:30 PM"); the date is taken as the first occurrence of that clock time after the run stamp. The manifest note says 4 PM for Update 4; the file says 4:30 PM, and the file is used. The PDF metadata offset (+08:00) contradicts the printed Pacific time and is ignored: the printed times match civicAPI's first Multnomah snapshot (04:06 UTC, which holds exactly Update 1's 213,748 votes).
- King County WA is dropped. Its daily CSVs carry no clock, and the HTTP Last-Modified times (11-04 23:11, 11-05 17:59 and 11-06 19:03 GMT) are 18 hours or more after the count each file holds: the file named 11-03 equals the King total that civicAPI first showed at 04:26 UTC on 11-04. The stamp has no usable meaning, so no delay is computed for King.
- New Jersey: 19 of 21 counties, as in `nj_lag_direct.py` (Bergen parses to a wrong total, Cape May has a different layout). The 11-04 and 11-05 reports are provisional and mail-in tables, not cumulative, and are not used. The new code reproduces every row of `nj_lag_direct.csv` (checked by an assertion in the script).
- Black Hawk has a second, 298-page precinct PDF with the same stamp; only the county summary is used. Linn, Polk, Scott and Jefferson (KS) are final or blocked.

Totals compared. The official total is each contest's "Total Votes Cast" (Electionware), the contest "Total" (Multnomah) or Cast Votes plus Write-ins (Clark), compared with civicAPI's D+R+O as vote totals, never its percent or precinct fields. civicAPI's O column excludes write-ins in Kansas and Iowa (Black Hawk's write-ins appear only on 11-05) and includes them in Oregon and Washington, so civicAPI sits at most 0.2 percent below the official total when level; the ratio at the first crossing is 0.99 or more for every non-NJ row (`civic_over_official_at_first`). New Jersey reports ballots tallied, not votes. As in `nj_lag_direct.py` there is no scaling: 95 percent of ballots tallied is compared with civicAPI's candidate votes, and because undervotes make votes about 98 percent of ballots (civicAPI's first-crossing total is 0.97 to 0.99 of the report in most counties), 95 percent of ballots is about 97 percent of votes. For that reason the 99 percent sensitivity is not computed for New Jersey.

## 3. Delay results

Reading the tables. Identifiability matters. A later version of a county is informative at threshold th only if the previous version was below th of it; otherwise civicAPI's snapshot for the earlier version already passes the test and the row measures nothing about the new batch (Sedgwick's "final election night" report is 1.4 percent larger than the one before, and its 95 percent delay of -31 minutes is the earlier version showing through). Rows that fail the test are marked n/i and left out of the headline (`ident90`, `ident95`, `ident99` in the CSV). The bracket low column is the delay if the crossing happened at civicAPI's previous snapshot, so the true first-show time lies between the bracket and the delay; "censored" means the crossing happened at civicAPI's first snapshot, so the delay is an upper bound. "civicAPI at stamp" is the ratio of civicAPI's last total at or before the stamp to the official total ("ahead" at 0.95 or more).

Per version, non-NJ sources, one race per county and version (the House and Governor rows are in the CSV and agree with the Senate rows to within 3 minutes):

| Source | Version | Stamp (UTC) | Official total | civicAPI at stamp | Delay at 95 (min) | Bracket low (min) | Delay at 90 / 99 where identifiable |
|---|---|---|---|---|---|---|---|
| IA Black Hawk | election-night (59 of 59 precincts) | 11-04 04:20 | 52,761 | ahead (1.00) | -44.4 | -45.5 | -44.4 / -44.4 |
| KS Johnson (S-KS) | Advance | 11-04 01:31 | 191,707 | behind (0.00) | 18.7 | 17.9 | 18.7 / 18.7 |
| KS Johnson (S-KS) | Update 1 | 11-04 02:22 | 251,588 | behind (0.76) | 10.8 | 8.1 | 10.8 / 10.8 |
| KS Johnson (S-KS) | Update 2 | 11-04 03:03 | 296,030 | behind (0.85) | 8.5 | 6.9 | 8.5 / 8.5 |
| KS Johnson (S-KS) | Final | 11-04 03:40 | 296,408 | ahead (1.00) | -28.5 (n/i) | -30.1 | n/i / n/i |
| KS Johnson (S-KS) | Wednesday 11-04 | 11-04 22:43 | 296,801 | ahead (1.00) | -1171.5 (n/i) | -1173.1 | n/i / n/i |
| KS Sedgwick (S-KS) | 1st (7:04 PM CST 11-03) | 11-04 01:04 | 97,105 | no snapshot yet | 8.2 censored |  | 8.2 / 8.2 |
| KS Sedgwick (S-KS) | 2nd | 11-04 02:24 | 135,488 | behind (0.72) | 6.1 | 2.7 | 6.1 / 6.1 |
| KS Sedgwick (S-KS) | 3rd | 11-04 03:30 | 178,738 | behind (0.76) | 8.7 | 7.2 | 8.7 / 8.7 |
| KS Sedgwick (S-KS) | final election night | 11-04 04:10 | 181,306 | ahead (0.99) | -31.3 (n/i) | -32.9 | n/i / 22.0 |
| KS Sedgwick (S-KS) | Wednesday 11-04 | 11-04 20:42 | 182,455 | ahead (0.99) | -1023.3 (n/i) | -1024.8 | n/i / n/i |
| OR Multnomah (S-OR) | Update #1 | 11-04 04:00 | 213,748 | no snapshot yet | 6.5 censored |  | 6.5 / 6.5 |
| OR Multnomah (S-OR) | Update #2 | 11-04 06:00 | 239,597 | behind (0.89) | 1.0 | -13.7 | 1.0 / 1.0 |
| OR Multnomah (S-OR) | Update #3 | 11-04 08:00 | 251,965 | ahead (0.95) | -119.0 (n/i) | -133.7 | n/i / 1.8 |
| OR Multnomah (S-OR) | Update #4 | 11-05 00:30 | 273,302 | ahead (1.00) | -12.6 | -28.9 | n/i / -12.6 |
| OR Multnomah (S-OR) | Update #5 | 11-06 00:00 | 325,638 | behind (0.84) | 17.7 | -0.5 | 17.7 / 17.7 |
| WA Clark (H-WA-03) | Report 1 | 11-04 04:01 | 166,863 | no snapshot yet | 32.7 | 25.9 | 32.7 / 32.7 |
| WA Clark (H-WA-03) | Report 2 | 11-05 01:05 | 185,228 | behind (0.90) | 10.5 | -22.4 | n/i / 10.5 |
| WA Clark (H-WA-03) | Report 3 | 11-06 01:26 | 214,755 | behind (0.86) | 24.6 | -30.2 | 24.6 / 24.6 |

Per source, headline basis (identifiable at 95, one race per county-version; minutes):

| Source | n | Median | Quartiles | Share positive | Max | n censored | Median at 90 (n) | Median at 99 (n) |
|---|---|---|---|---|---|---|---|---|
| IA Black Hawk | 1 | -44.4 | -44.4 to -44.4 | 0.00 | -44.4 | 0 | -44.4 (1) | -44.4 (1) |
| KS Johnson | 3 | 10.8 | 9.6 to 14.7 | 1.00 | 18.7 | 0 | 10.8 (3) | 10.8 (3) |
| KS Sedgwick | 3 | 8.2 | 7.2 to 8.4 | 1.00 | 8.7 | 1 | 8.2 (3) | 8.4 (4) |
| NJ county reports | 19 | -21.9 | -46.1 to -4.9 | 0.21 | 639.2 | 0 | -33.9 (19) |  (0) |
| OR Multnomah | 4 | 3.7 | -2.4 to 9.3 | 0.75 | 17.7 | 1 | 6.5 (3) | 1.8 (5) |
| WA Clark | 3 | 24.6 | 17.6 to 28.7 | 1.00 | 32.7 | 0 | 28.7 (2) | 24.6 (3) |
| POOLED (all sources) | 33 | -3.0 | -25.9 to 10.5 | 0.48 | 639.2 | 2 | -12.5 (31) | 8.6 (16) |
| POOLED without NJ | 14 | 8.6 | 6.2 to 15.9 | 0.86 | 32.7 | 2 | 8.6 (12) | 8.6 (16) |

New Jersey's 19 rows are the ones in LAG.md section 4. Including the versions that fail the identifiability test changes the non-NJ pooled median from 8.6 to 6.5 (n = 19, quartiles -29.9 and 10.6) and brings in values of -1,023, -1,171 and -119 minutes that only say the earlier version was already shown; those are in `official_delay_summary.csv` under the basis "all versions with a 95 crossing".

Multnomah on the generation clock. Using the run stamp instead of the announced release, the delay for the identifiable Updates 1, 2, 4 and 5 is 119, 53, 40 and 40 minutes (Update 3 is not identifiable): the report is generated 22 minutes to 1.9 hours before it is announced, and civicAPI's totals appear close to the announced time and well after the run stamp, which is what the announced time being the publication clock would show. civicAPI's Multnomah snapshots are about 15 to 18 minutes apart (`crossing_gap_min`), so no Multnomah delay is resolved better than that.

End-of-count clocks (New Mexico and Idaho; no tally is matched). Official: the county's last-update time. civicAPI: the first snapshot at which that county's Senate total reached 99 percent of its own last in-window total. The strict "last change" time is also in `official_clock_only.csv`, but it is dominated by small revisions at civicAPI's last snapshots (almost every New Mexico county changes at 11-05 17:20 UTC by 0.2 to 0.4 percent) and is flagged.

| Source | Counties with the official last update on election night (before 11-04 12:00 UTC) | Median (min) | Quartiles | Range | Censored at civicAPI's first snapshot |
|---|---|---|---|---|---|
| Idaho, county lastUpdated (UTC) | 23 | 1.4 | 1.05 to 1.8 | -12.1 to 3.1 | 0 |
| New Mexico, county last updated (MST assumed; the page header says "MT") | 24 | 6.6 | 4.8 to 8.1 | -155.6 to 34.0 | 3 (Curry, Grant, Harding: upper bounds) |

Counties whose official last update came after election night behave differently. In Idaho, Canyon (11-04 16:58 UTC) and Jerome (15:56) reach civicAPI's level at 11-05 19:43, 1,604 and 1,667 minutes later, with brackets from -92 and -30 minutes; in New Mexico, Otero, San Miguel and Taos (updated 11-04 17:43 to 23:17 UTC) reach it at 11-05 17:20, 1,084 to 1,418 minutes later, with brackets from about -900 to -570 minutes. civicAPI's snapshot history is sparse after election night (the snapshots before and after are hours apart), so these rows only say that the late official loads were not visible in civicAPI until the last snapshots of its window, not when they first became visible. Dona Ana and Rio Arriba (NM) and Lewis, Owyhee and Valley (ID) go the other way (-937 to -2,347 minutes): their official last updates are later small loads after civicAPI's total had already passed 99 percent of its final level. North Carolina's upload times are clock evidence only: 81 versions of the precinct file were uploaded between 11-04 01:19 and 11-05 21:45 UTC (median gap 2.8 minutes, 90th percentile 60 minutes, longest 1,001 minutes), and no tally delay is computed because no version could be downloaded. Oklahoma's review narrative says Cleveland County's results reached the state site shortly after 10:00 PM CT on 11-03 and Comanche's data entry finished just after 1:00 PM on 11-04; it has no counts.

## 4. Caveats

- Stamp meaning. The sources mix generation clocks (Electionware, Clark, New Jersey) and an announced publication clock (Multnomah). Generation precedes posting, so a positive delay from a generation stamp contains the posting delay, and a negative one means civicAPI had the tally before the report was stamped (New Jersey, Black Hawk, the later Kansas versions). Neither is a release time.
- Single counties. Kansas, Iowa, Oregon and Washington each contribute one or two counties; the 14 headline non-NJ rows are 3 Sedgwick, 3 Johnson, 1 Black Hawk, 4 Multnomah and 3 Clark versions. Versions of one county are serially dependent and several races share one release. There is no inference here and no statewide reading.
- PDF rounding and totals. Stamps are printed to the minute (Multnomah's run stamp to the second), so a delay carries about half a minute of rounding. Totals are exact counts; the 0.2 percent write-in difference is far inside the 95 percent threshold but matters for the 99 percent sensitivity in Kansas and Iowa, where civicAPI cannot reach 100 percent.
- civicAPI resolution. The crossing is observed at a snapshot; the true first-show time lies in (previous snapshot, crossing snapshot]. The gap between the snapshot before the crossing and the crossing snapshot has a median of 1.5 to 2 minutes in Kansas and Iowa (up to 16), about 2 to 5 minutes in Idaho and New Mexico on election night (from the brackets), 15 to 18 minutes in Multnomah, 7 to 55 minutes in Clark, and hours for any late update.
- Censoring. Sedgwick's first version and Multnomah's Update 1 are crossed at civicAPI's first snapshot (civicAPI's Kansas series starts 01:12 UTC and its Oregon series 04:06 UTC), so their delays (8.2 and 6.5 minutes) are upper bounds.
- Time zones. Central, Pacific and Eastern times are converted with the standard-time offsets (daylight saving ended on 11-01). New Mexico's offset (UTC-7) is assumed from the page header "MT". Multnomah's PDF metadata offset is ignored as stated above. A one-hour error in any zone would show as a delay of about 60 minutes, which no identifiable row shows outside the New Jersey tail.
- Threshold. 95 percent is primary; the 90 and 99 percent medians are in the summary and agree with it within about 4 minutes in Kansas, Clark and Multnomah where they are identifiable (Black Hawk and Kansas identically).

## 5. What this says about civicAPI's scrape lag, and what it does not

It cannot confirm or replace the NYT-clock result of `docs/LAG.md` section 1 (median 1.35 minutes, 95th percentile 143, civicAPI later in 91 percent of 6,093 events across 407 races). That result compares two processors on the same events. The official-clock check compares civicAPI with report stamps in a handful of counties, so it has 14 non-NJ units plus New Jersey's 19, and the stamps are not release times.

Within that limit the two sets of results fit together in three ways. First, where the official clock is closest to a load or publication time, civicAPI follows it by about as little as the NYT-clock median: Idaho's county load times give a median of 1.4 minutes (23 counties, quartiles 1.05 and 1.8), Multnomah's announced releases give +1.0 minute for Update 2 and +1.8 minutes at the 99 percent threshold for Update 3 inside a 15-minute snapshot gap, and New Mexico's election-night counties a median of 6.6 minutes. Second, where the stamp is a generation time the delay is larger and spread over 6 to 33 minutes (Kansas 6 to 19, Clark 10 to 33), with no non-NJ identifiable row beyond 33 minutes; this is what a lag of a few minutes plus an unknown generation-to-posting gap would give, and the data cannot split the two. Third, the tail in LAG.md (one event in six more than 30 minutes late, 95th percentile 143, 99th percentile 1,080) has official-clock counterparts: New Jersey's Gloucester (639 minutes, a frozen civicAPI county feed), Warren (86) and the 04:05 UTC bulk update, and the late official loads in New Mexico and Idaho that civicAPI shows only at the end of its window. In the headline sample two of 33 rows exceed an hour, which is a floor-level estimate of the tail on a few counties and not a rate.

What it does not say. It gives no bound on civicAPI's lag: positive delays contain the posting delay, negative delays say the stamp is late. It does not say how much earlier than civicAPI the market could see a count, so it does not bear on the speed share. It does not show that the earlier-clock analysis is wrong or right: report stamps in Kansas, Clark and New Jersey do not serve as a faster public clock than civicAPI's own snapshots (civicAPI already held the tally at the stamp in 17 of the 33 headline rows and was behind in 13; 3 had no earlier snapshot), so they cannot replace NYT as the earlier clock of section 3. For the speed rows the practical reading is that the residual-lag sweep of 0 to 10 minutes (row 1 type 0.136 to 0.113, row 3 type 0.047 to 0.024) spans the typical official-clock delay (non-NJ median 8.6 minutes, quartiles 6.2 and 15.9), and the 30-minute uniform lag stress row covers its upper end; no row changes.
