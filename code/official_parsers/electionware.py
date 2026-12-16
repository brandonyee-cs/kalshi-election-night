"""Electionware 'Summary Results Report' PDFs (Kansas Sedgwick and Johnson, Black Hawk County Iowa).
The stamp is the 'MM/DD/YYYY H:MM PM' printed in the page footer, which is the time the report was generated (Electionware run time), not a release time.
Total = 'Total Votes Cast' of the contest, which includes write-in votes. civicAPI's O column excludes write-ins in Kansas and Iowa, so civicAPI is at most about 0.3 percent below the report total even when level."""
import re, glob, os
import pypdf, pandas as pd
from . import num

STAMP = re.compile(r"(\d{2}/\d{2}/\d{4})\s*(\d{1,2}:\d{2}\s?[AP]M)")

def _pages(pdf, n=None):
    r = pypdf.PdfReader(pdf)
    return [p.extract_text() for p in (r.pages if n is None else r.pages[:n])], r

def _stamp(pages, tz):
    t = pages[0].replace("\n", " ")
    # the footer of page 1 carries the report time; take the last stamp-like match on the page
    ms = STAMP.findall(t)
    d, tm = ms[-1]
    return pd.Timestamp(pd.to_datetime(f"{d} {tm.replace(' ', '')}", format="%m/%d/%Y %I:%M%p")).tz_localize(tz).tz_convert("UTC"), f"{d} {tm}"

def _creation(reader):
    s = reader.metadata.get("/CreationDate")  # D:YYYYMMDDHHMMSS-06'00'
    m = re.match(r"D:(\d{14})([+-]\d{2})'(\d{2})", s)
    off = pd.Timedelta(hours=int(m.group(2)), minutes=int(m.group(3)) * (1 if int(m.group(2)) >= 0 else -1))
    return (pd.to_datetime(m.group(1), format="%Y%m%d%H%M%S") - off).tz_localize("UTC")

def _contest_total(pages, header_regex):
    """first 'Total Votes Cast N' after a line matching header_regex"""
    t = "\n".join(pages)
    m = re.search(header_regex + r"[\s\S]{0,600}?Total Votes Cast\s+([\d,]+)", t)
    return num(m.group(1)) if m else None

def parse_ks(pdf_list, county, tz="America/Chicago"):
    """pdf_list: list of (version_label, path). Races: US Senate, US House (KS-04 for Sedgwick, KS-03 for Johnson). Governor is not on civicAPI's race list."""
    out = []
    house = "04" if county == "sedgwick" else "03"
    for label, f in pdf_list:
        pages, rd = _pages(pdf := f)
        st, raw = _stamp(pages, tz); cr = _creation(rd)
        sen = _contest_total(pages, r"(?:United States Senate|US Senate)\s+Vote For 1")
        hou = _contest_total(pages, r"(?:United States Representative|US Rep 3)\s+Vote For 1")
        for key, tot in ((("S", "KS", None), sen), (("H", "KS", house), hou)):
            if tot is None: continue
            out.append(dict(source=f"KS {county.title()}", county=county, race_key=key, version=label, stamp_utc=st, stamp_raw=raw, tz=tz, pdf_creation_utc=cr,
                            official_total=tot, total_note="Total Votes Cast incl write-ins; no scaling", file=os.path.basename(f)))
    return out

def parse_blackhawk(pdf, tz="America/Chicago"):
    pages, rd = _pages(pdf); st, raw = _stamp(pages, tz); cr = _creation(rd); out = []
    for key, rx in ((("S", "IA", None), r"U\.S\. Senator\s+Vote For 1"), (("H", "IA", "02"), r"U\.S\. Representative District 2\s+Vote For 1"), (("G", "IA", None), r"Governor/Lt\. Governor\s+Vote For 1")):
        tot = _contest_total(pages, rx)
        if tot: out.append(dict(source="IA Black Hawk", county="blackhawk", race_key=key, version="election-night (59 of 59 precincts)", stamp_utc=st, stamp_raw=raw, tz=tz, pdf_creation_utc=cr,
                                official_total=tot, total_note="Total Votes Cast incl write-ins; no scaling", file=os.path.basename(pdf)))
    return out
