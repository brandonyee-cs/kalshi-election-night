#!/bin/zsh
# waits for the six snapshot shards, then fills gaps (races added after the shards started), pulls candles, rebuilds panels
cd "$(dirname "$0")"
while pgrep -f "civicapi_snapshots.py [0-9] 6" > /dev/null; do sleep 30; done
python3 civicapi_snapshots.py 0 1 > ../data/snap_run_fill.log 2>&1
python3 match_races.py > ../data/match_report.txt 2>&1
python3 kalshi_candles.py > ../data/candles_run.log 2>&1
python3 parse_panel.py > ../data/parse_run.log 2>&1
python3 -c "import pandas as pd; from timing import county_events; C=pd.read_parquet('../data/derived/county_series.parquet'); county_events(C).to_parquet('../data/derived/county_events.parquet')" >> ../data/parse_run.log 2>&1
echo finished > ../data/DOWNLOADS_DONE
