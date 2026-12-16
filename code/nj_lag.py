"""Parsers for New Jersey county election-night PDF reports (used by nj_lag_direct.py). No output is written here.
counted(pdf): ballots tallied = early votes + election-day votes + vote-by-mail tallied, from the 'Municipality TOTALS' line (None when the layout differs).
stamp(pdf): the report's printed as-of time in UTC. It is the time the PDF was generated, not the time any batch of votes was released.
The earlier version of this file scaled the report by a last-day ratio and used a 99.5 percent threshold; its 11-03 rows were all empty and nj_lag.csv was removed (amendment A9f)."""
import re
import pandas as pd, pypdf
def nums(l): return [int(x.replace(",", "")) for x in re.findall(r"-?\d[\d,]*", l)]
def counted(pdf):
    t = "\n".join(p.extract_text() for p in pypdf.PdfReader(pdf).pages)
    for key in ("Municipality TOTALS", "Congressional TOTALS", "Legislative TOTALS"):
        for l in t.split("\n"):
            if l.startswith(key):
                n = nums(l)
                if len(n) >= 8: return n[-8] + n[-5] + n[-2]
    return None
def stamp(pdf):
    t = pypdf.PdfReader(pdf).pages[0].extract_text().replace("\n", " ")
    m = re.search(r"(\d{1,2}/\d{1,2}/\d{2,4})\s+(\d{1,2}:\d{2}(?::\d{2})?\s?[AP]M)", t)
    return pd.Timestamp(m.group(1) + " " + m.group(2), tz="America/New_York").tz_convert("UTC") if m else None
