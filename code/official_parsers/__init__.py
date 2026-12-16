"""Parsers for the official election-night sources used by official_delay.py (amendment A17).
Each parse_* function returns a list of dicts with: source, county (normalized), race_key (office, state, district), version, stamp_utc, stamp_raw, tz, official_total, total_note, plus optional stamp_alt_utc.
Reading only; nothing is fetched."""
import re
import pandas as pd

def norm(s):
    return re.sub(r"[-_ .']", "", str(s).lower().replace(" county", ""))

def num(s):
    return int(str(s).replace(",", ""))

def to_utc(date_str, time_str, tz, fmt):
    return pd.Timestamp(pd.to_datetime(f"{date_str} {time_str}", format=fmt)).tz_localize(tz, ambiguous="NaT", nonexistent="NaT").tz_convert("UTC")
