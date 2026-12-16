"""Convert Decision Desk HQ county updates to the series tables in timing.py. NOT RUN until the DDHQ delivery exists.
Expected input (adapt the COLUMN MAP below to the delivered schema, then run once; every other script is unchanged):
  one file per race or one combined file with a release timestamp in ms, race identifier, county FIPS, candidate party, votes, expected-vote share.
Usage: python3 ddhq_loader.py <delivery_dir_or_file>"""
import sys, os, glob
import pandas as pd
from common import ROOT
from timing import check_series, REQUIRED_STATE, REQUIRED_COUNTY, series_path, county_path
COLUMN_MAP = {  # delivered column -> canonical; EDIT when the file arrives
    "timestamp_ms": "t_ms", "race": "ddhq_race", "fips": "fips", "county": "county", "party": "party", "votes": "votes", "pct_expected_vote": "pct_reporting"}
CROSSWALK = f"{ROOT}/data/derived/ddhq_to_civicapi_race_ids.csv"  # ddhq_race -> race_id; build by state/office/district, then eyeball unmatched
def main(path):
    files = [path] if os.path.isfile(path) else sorted(glob.glob(os.path.join(path, "*.csv")))
    if not files: raise SystemExit("no DDHQ files found at " + path)
    df = pd.concat(pd.read_csv(f) for f in files).rename(columns=COLUMN_MAP)
    df["t"] = pd.to_datetime(df["t_ms"], unit="ms", utc=True)
    xw = pd.read_csv(CROSSWALK); df = df.merge(xw, on="ddhq_race", how="inner")
    df["P"] = df["party"].str.upper().str[0].map({"D": "D", "R": "R"}).fillna("O")
    cty = df.pivot_table(index=["race_id", "t", "county", "fips", "pct_reporting"], columns="P", values="votes", aggfunc="sum", fill_value=0).reset_index()
    for c in "DRO": cty[c] = cty.get(c, 0)
    check_series(cty, REQUIRED_COUNTY); cty.to_parquet(county_path("ddhq"))
    st = cty.groupby(["race_id", "t"]).agg(D=("D", "sum"), R=("R", "sum"), O=("O", "sum"), pct_reporting=("pct_reporting", "mean")).reset_index()
    check_series(st, REQUIRED_STATE); st.to_parquet(series_path("ddhq")); print(len(st), len(cty))
if __name__ == "__main__": main(sys.argv[1])
