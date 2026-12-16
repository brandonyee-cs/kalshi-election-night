# Kalshi election-night prices against the public vote count (2026)

How much more accurate were Kalshi's winner prices than a benchmark that starts from the poll-close price and updates only on the public vote count, across all 506 US House, Senate and Governor races of 2026-11-03, and did any lead come from seeing county results sooner or from knowing which ballots were still out. This is the code and the aggregate results behind the Kalshi Midterms Research Grant study. A short writeup is at https://bdyee.com/blog/kalshi-midterm-grant/.

**Status: a draft written before Decision Desk HQ county data arrived. None of the numbers are final.** Timing rests on civicAPI snapshot save times, which are not release times, so the split of the lead into speed and information is not identified. The analysis plan was frozen before the full run (`docs/PREREG.md`); every later change is a dated amendment written before its code ran (`docs/AMENDMENTS.md`).

## What is here

- `code/`: the whole pipeline. Data collection (`civicapi_*.py`, `kalshi_*.py`, `nyt_*.py`), the benchmark and scoring (`benchmark.py`, `run_scoring.py`), robustness (`run_benchmark_family.py`, `oracle_search*.py`, `selection*.py`, `power.py`), the informed benchmark (`informed_*.py`), the speed analyses (`speed_*.py`, `lag_sensitivity.py`, `official_delay.py`), and `ddhq_loader.py`, which swaps in Decision Desk HQ timing once that file exists.
- `docs/`: `PLAN.md` (status), `PREREG.md` (frozen plan), `AMENDMENTS.md`, and one note per analysis (`FAMILY.md`, `LAG.md`, `SPEED.md`, `CALLS.md`, `INFORMED.md`, `OFFICIAL.md`), `TABLES.md` (which script writes which result) and `CLEAN_RUN.md` (a fresh-clone reproduction of Table 1).
- `data/derived/`: aggregate result tables (Table 1 and its variants, the benchmark family, comparators, lag and speed summaries, power).

## What is not here, and why

Kalshi's prices are not included, so per-race and per-snapshot tables that contain them are omitted (display of Kalshi prices depends on a grant agreement that is not yet signed). The raw civicAPI, Kalshi and New York Times downloads, the official-results files and the derived NYT shift table are also omitted; `code/` rebuilds them from the public sources. Because of that, `run_scoring.py` does not run from this repository alone: collect the raw data first (`civicapi_races.py`, `civicapi_snapshots.py`, `kalshi_events.py`, `kalshi_candles.py`, `nyt_fetch.py`, `nyt_build_shift.py`, `nyt2026_s.py`, `parse_panel.py`), then score. The draft paper and the local replay site are not published.

## Sources and credit

County results are from civicAPI (https://civicapi.org), used with credit; election-night expected-vote shares and the 2020 and 2024 calibration come from New York Times election-night feeds; market data come from Kalshi's public market-data API; the official-results sweep is documented in `docs/OFFICIAL.md` with source URLs in `data/inputs/official/MANIFEST_ALL.csv`.

Developed with AI assistance (Claude). Plans, amendments and checks are logged in `docs/` so the order of decisions can be audited.
