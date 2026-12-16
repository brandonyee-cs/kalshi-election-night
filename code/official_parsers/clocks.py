"""End-of-count clocks without tallies: New Mexico county 'Last Updated' page, Idaho county JSON lastUpdated, North Carolina S3 version times."""
import re, glob, json, os, html
import xml.etree.ElementTree as ET
import pandas as pd
from . import norm

def parse_nm(path):
    t = open(path).read(); t = re.sub(r"<script.*?</script>|<style.*?</style>", "", t, flags=re.S); t = html.unescape(re.sub(r"(\s*\|\s*)+", "|", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "|", t))))
    rows = []
    for m in re.finditer(r"\|([A-Z][A-Za-z .]+)\|((?:Nov|Dec) \d+ 2026 \d{1,2}:\d{2}[AP]M)\|", t):
        ts = pd.Timestamp(pd.to_datetime(m.group(2), format="%b %d %Y %I:%M%p")).tz_localize("America/Denver").tz_convert("UTC")
        rows.append(dict(source="NM county last-updated", county=norm(m.group(1)), official_last_update_utc=ts, stamp_raw=m.group(2), tz="America/Denver (MST, assumed; page header says MT)"))
    return rows

def parse_id(dirpath):
    rows = []
    for f in sorted(glob.glob(f"{dirpath}/*-county-id.nov2026.json")):
        d = json.load(open(f)); c = os.path.basename(f).split("-county-")[0]
        rows.append(dict(source="ID county lastUpdated", county=norm(c.replace("-", " ")), official_last_update_utc=pd.Timestamp(d["lastUpdated"]).tz_convert("UTC"), stamp_raw=d["lastUpdated"], tz="UTC (Z)"))
    return rows

def parse_nc(path):
    ns = {"s": "http://s3.amazonaws.com/doc/2006-03-01/"}; r = ET.parse(path).getroot()
    return sorted(pd.Timestamp(v.find("s:LastModified", ns).text).tz_convert("UTC") for v in r.findall("s:Version", ns))
