"""Multnomah County OR 'Election Results - Update #N' PDFs. Two clocks per report: the announced release ('Released at 8 PM, Nov. 3', publication clock, used as the stamp) and the run stamp
printed under the contest header (report generation time, kept as stamp_alt). Both are Pacific local time; the PDF metadata carries a +08:00 offset that is inconsistent with the printed time, so PST (UTC-8) is assumed from the printed text."""
import re, os
import pypdf, pandas as pd
from . import num
TZ = "America/Los_Angeles"

def _release(t, run_local):
    """Stated release clock. Reports 3 and 4 omit the date ('Released at midnight', 'Released at 4:30 PM'): the date is taken as the first occurrence of that clock time on or after the run stamp (midnight = the coming midnight)."""
    m = re.search(r"Released at (midnight|noon|\d{1,2}(?::\d{2})? ?[AP]M)(?:,? \(?Nov\.? (\d+)(?: to (\d+))?\)?)?", t)
    what, d1, d2 = m.group(1), m.group(2), m.group(3)
    hh = {"midnight": "12:00AM", "noon": "12:00PM"}.get(what) or (what.replace(" ", "") if ":" in what else what.replace(" ", "").replace("AM", ":00AM").replace("PM", ":00PM"))
    if d1:
        day = int(d2) if (what == "midnight" and d2) else int(d1)
        loc = pd.to_datetime(f"2026-11-{day:02d} {hh}", format="%Y-%m-%d %I:%M%p")
    else:
        loc = pd.to_datetime(f"{run_local.strftime('%Y-%m-%d')} {hh}", format="%Y-%m-%d %I:%M%p")
        if what == "midnight" or loc < run_local: loc = loc + pd.Timedelta(days=1)
    return pd.Timestamp(loc).tz_localize(TZ).tz_convert("UTC"), m.group(0)

def parse_multnomah(pdf, n):
    t = "\n".join(p.extract_text() for p in pypdf.PdfReader(pdf).pages)
    m = re.search(r"(\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2}:\d{2})", t)
    run_local = pd.to_datetime(f"{m.group(1)} {m.group(2)}"); run = pd.Timestamp(run_local).tz_localize(TZ).tz_convert("UTC")
    rel, raw = _release(t, run_local)
    out = []
    for key, rx in ((("S", "OR", None), r"US Senator \(VGNone\)"), (("G", "OR", None), r"Governor \(VGNone\)")):
        mm = re.search(rx + r"[\s\S]{0,700}?\nTotal ([\d]+) ", t)
        out.append(dict(source="OR Multnomah", county="multnomah", race_key=key, version=f"Update #{n}", stamp_utc=rel, stamp_raw=raw, tz=TZ, stamp_alt_utc=run,
                        official_total=num(mm.group(1)), total_note="contest 'Total' incl write-ins; no scaling; stamp = announced release, alt = run stamp", file=os.path.basename(pdf)))
    return out
