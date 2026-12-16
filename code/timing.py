"""Timing layer. Everything downstream (run_scoring.py) reads a *series* table with one row per count release:
    race_id, t (UTC, release time), D, R, O (statewide votes), pct_reporting
and, for the speed split, a county table: race_id, t, county, fips, D, R, O, pct_reporting.

civicapi : t is the civicAPI SAVE time. A change first visible at snapshot k happened in (t_{k-1} - L, t_k], where L >= 0 is
           civicAPI's unknown scrape lag. With ~5 minute snapshots the band is ~5 min + L. L is bounded with official files (docs/PLAN.md).
ddhq     : t is DDHQ's ms-resolution release time (loader below); the band collapses to the point.
The same scoring code runs on either; only the series path and the band assumption change."""
import pandas as pd
from common import ROOT
REQUIRED_STATE = ["race_id", "t", "D", "R", "O", "pct_reporting"]
REQUIRED_COUNTY = ["race_id", "t", "county", "fips", "D", "R", "O", "pct_reporting"]
def series_path(timing): return f"{ROOT}/data/derived/state_series{'' if timing == 'civicapi' else '_' + timing}.parquet"
def county_path(timing): return f"{ROOT}/data/derived/county_series{'' if timing == 'civicapi' else '_' + timing}.parquet"
def check_series(df, cols=REQUIRED_STATE):
    miss = [c for c in cols if c not in df.columns]
    if miss: raise ValueError(f"series missing columns {miss}")
    if str(df["t"].dtype) != "datetime64[ns, UTC]" and not str(df["t"].dtype).startswith("datetime64"): raise ValueError("t must be a UTC timestamp")
    return df
def county_events(C):
    """Per county, each change in (D,R,O): the release lies in (t_prev, t]. Returns one row per change with its bounds."""
    out = []
    for (rid, cty), g in C.sort_values("t").groupby(["race_id", "county"]):
        g = g.reset_index(drop=True); ch = (g[["D", "R", "O"]].diff().abs().sum(axis=1) > 0)
        for i in g.index[ch]:
            out.append(dict(race_id=rid, county=cty, fips=g.fips[i], t_lo=g.t[i - 1], t_hi=g.t[i], dD=g.D[i] - g.D[i - 1], dR=g.R[i] - g.R[i - 1], dO=g.O[i] - g.O[i - 1], width_min=(g.t[i] - g.t[i - 1]).total_seconds() / 60))
    return pd.DataFrame(out)
