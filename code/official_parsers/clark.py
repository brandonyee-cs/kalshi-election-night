"""Clark County WA 'Report No. N' PDFs: Run Time and Run Date on every page header (report generation time, Pacific). WA-3 total = Cast Votes + Write-ins (civicAPI's O includes write-ins here)."""
import re, os
import pypdf, pandas as pd
from . import num
TZ = "America/Los_Angeles"

def parse_clark(pdf, n):
    pages = [p.extract_text() for p in pypdf.PdfReader(pdf).pages]; t = "\n".join(pages)
    m = re.search(r"(\d{1,2}:\d{2} [AP]M)\s+(\d{2}/\d{2}/\d{4})", pages[0])
    st = pd.Timestamp(pd.to_datetime(f"{m.group(2)} {m.group(1).replace(' ', '')}", format="%m/%d/%Y %I:%M%p")).tz_localize(TZ).tz_convert("UTC")
    mm = re.search(r"United States Representative 3rd Congressional District[\s\S]{0,400}?Cast Votes:\s+([\d,]+)[\s\S]{0,200}?Write-ins:\s+([\d,]+)", t)
    return [dict(source="WA Clark", county="clark", race_key=("H", "WA", "03"), version=f"Report {n}", stamp_utc=st, stamp_raw=m.group(0).replace("\n", " "), tz=TZ,
                 official_total=num(mm.group(1)) + num(mm.group(2)), total_note="Cast Votes + Write-ins; no scaling", file=os.path.basename(pdf))]
