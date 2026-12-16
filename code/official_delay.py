"""Generic stamp-to-civicAPI delay against official election-night reports (amendment A17, 2026-12-15, post sweep).
For each (source, county, report version, race): the first civicAPI snapshot whose county vote total (D+R+O) reaches THR of the official total, minus the official stamp (UTC), in minutes; positive = civicAPI later.
THR 0.95 is primary, 0.90 and 0.99 are sensitivities. The delay is a stamp-to-civicAPI delay, NOT a lag bound: stamps are report generation or publication times (docs/LAG.md section 4).
Fields beyond the delay: first-snapshot censoring (civicAPI's series starts at the first snapshot, so a delay measured at snapshot 0 is an upper bound), the previous snapshot (the crossing lies in (prev, first]), civicAPI's total at the stamp
relative to the official one, and the match diagnostics. Clock-only sources (New Mexico, Idaho: county last update against the time civicAPI's county total stopped changing; North Carolina: upload cadence) get their own rows.
Reads files already saved; fetches nothing. Outputs: data/derived/official_delay.csv, official_delay_summary.csv, official_clock_only.csv."""
import glob, json, os, sys
import numpy as np, pandas as pd
from common import ROOT
from official_parsers import norm
from official_parsers.electionware import parse_ks, parse_blackhawk
from official_parsers.multnomah import parse_multnomah
from official_parsers.clark import parse_clark
from official_parsers.clocks import parse_nm, parse_id, parse_nc
D = f"{ROOT}/data/inputs/official"; OUT = f"{ROOT}/data/derived"
THRS = (0.90, 0.95, 0.99)

# ---- civicAPI county series
RM = json.load(open(f"{OUT}/race_map.json")); KEY2ID = {tuple(v["key"]): int(v["civicapi_ids"][0]) for v in RM.values()}
C = pd.read_parquet(f"{OUT}/county_series.parquet"); C["tot"] = C.D + C.R + C.O; C["ck"] = C.county.map(norm)
C = C.sort_values(["race_id", "ck", "t"]).drop_duplicates(["race_id", "ck", "t"], keep="last")
SER = {k: g.reset_index(drop=True) for k, g in C.groupby(["race_id", "ck"])}

def series(race_key, county):
    rid = KEY2ID.get(tuple(race_key)); return rid, SER.get((rid, county)) if rid else None

def delay_row(rec):
    rid, s = series(rec["race_key"], rec["county"]); T = rec["stamp_utc"]; tot = rec["official_total"]
    r = dict(source=rec["source"], county=rec["county"], race=f"{rec['race_key'][0]}-{rec['race_key'][1]}" + (f"-{rec['race_key'][2]}" if rec["race_key"][2] else ""), civicapi_race_id=rid, version=rec["version"],
             stamp_utc=T, stamp_raw=rec.get("stamp_raw"), tz_assumed=rec["tz"], stamp_alt_utc=rec.get("stamp_alt_utc", pd.NaT), official_total=tot, total_note=rec["total_note"])
    if s is None or len(s) == 0:
        r["status"] = "no_civicapi_series"; return r
    r["civic_first_snapshot_utc"], r["civic_last_snapshot_utc"], r["civic_snapshots"] = s.t.iloc[0], s.t.iloc[-1], len(s)
    if T > s.t.iloc[-1]:
        r["status"] = "stamp_after_civicapi_window"; return r
    before = s[s.t <= T]
    if len(before):
        r["civic_total_at_stamp"] = int(before.tot.iloc[-1]); r["civic_over_official_at_stamp"] = round(before.tot.iloc[-1] / tot, 4)
        r["civic_at_stamp"] = "ahead (>=95% of official)" if before.tot.iloc[-1] >= 0.95 * tot else "behind (<95% of official)"
    else:
        r["civic_at_stamp"] = "no snapshot before stamp"
    ok = True
    for th in THRS:
        hit = s[s.tot >= th * tot]; tag = f"{int(round(th * 100))}"
        if len(hit):
            i = hit.index[0]; tc = s.t[i]
            r[f"first_ge{tag}_utc"] = tc; r[f"delay{tag}_min"] = round((tc - T).total_seconds() / 60, 2)
            if tag == "95":
                r["first_snapshot_already_ge95"] = bool(i == 0); r["civic_total_at_first"] = int(s.tot[i]); r["civic_over_official_at_first"] = round(s.tot[i] / tot, 4)
                r["prev_snapshot_utc"] = s.t[i - 1] if i > 0 else pd.NaT; r["delay95_lower_bracket_min"] = round((s.t[i - 1] - T).total_seconds() / 60, 2) if i > 0 else np.nan
                r["crossing_gap_min"] = round((tc - s.t[i - 1]).total_seconds() / 60, 2) if i > 0 else np.nan
        else:
            r[f"delay{tag}_min"] = np.nan
            if tag == "95": ok = False
    r["status"] = "reached" if ok else "not_reached_95"
    if r["status"] == "reached" and r.get("first_snapshot_already_ge95"): r["status"] = "reached_at_first_snapshot"
    return r

def collect():
    recs = []
    ksd = f"{D}/ks"
    sed = [("1st (7:04 PM CST 11-03)", "2026-general-1st-unofficial-results"), ("2nd", "2026-general-2nd-unofficial-results"), ("3rd", "2026-general-3rd-unofficial-results"),
           ("final election night", "2026-general-final-election-night-unofficial-results"), ("Wednesday 11-04", "2026-general-wednesday-unofficial-results")]
    recs += parse_ks([(l, f"{ksd}/sedgwick_{f}.pdf") for l, f in sed], "sedgwick")
    joh = [("Advance", "Unofficial_Partial_Results_-_Advance"), ("Update 1", "Unofficial_Partial_Results_-_Update_1"), ("Update 2", "Unofficial_Partial_Results_-_Update_2_0"),
           ("Final", "Unofficial_Final_Results_1"), ("Wednesday 11-04", "Unofficial_Final_Results_Wednesday_Update")]
    recs += parse_ks([(l, f"{ksd}/johnson_{f}.pdf") for l, f in joh], "johnson")
    recs += parse_blackhawk(f"{D}/ia/2026_general_election_2026_11_03_99882_.pdf")
    for n in range(1, 6): recs += parse_multnomah(f"{D}/or/multnomah_2026-11_report_{n:02d}.pdf", n)
    for n in range(1, 4): recs += parse_clark(f"{D}/wa/clark_report{n}.pdf", n)
    return recs

def nj_rows():
    """New Jersey, same rule: the election-night report per county (ballots tallied, scaled by nothing), nj_lag parsers. 11-04 and 11-05 reports are provisional/mail-in tables, not cumulative, and are not used."""
    from nj_lag import counted, stamp
    recs = []
    for f in sorted(glob.glob(f"{D}/nj/2026-1103-*.pdf")):
        cty = os.path.basename(f).split("-")[2]; c = counted(f); T = stamp(f)
        if cty in ("bergen", "capemay") or not c or T is None: continue
        recs.append(dict(source="NJ county reports", county=cty, race_key=("S", "NJ", None), version="election-night report", stamp_utc=T, stamp_raw="printed as-of time", tz="America/New_York",
                         official_total=c, total_note="ballots tallied (early + election day + VBM tallied) vs civicAPI D+R+O, unscaled; undervotes make 95% of ballots about 97% of votes", file=os.path.basename(f)))
    return recs

def clock_rows():
    """End-of-count clock only. Official: the county's last-update time. civicAPI: the first snapshot at which the county total reached 99 percent of its own last in-window total (the strict 'last change' time is kept but is dominated by
    small revisions at the end of the window and is flagged). No tally is matched, so this is not a tally delay. Counties whose official last update falls after civicAPI's last snapshot cannot be compared."""
    out = []
    for src, rows, state in (("NM county last-updated", parse_nm(f"{D}/nm/nm_county_lastupdated.html"), "NM"), ("ID county lastUpdated", parse_id(f"{D}/id/counties"), "ID")):
        for rec in rows:
            for office in ("S", "G"):
                rid, s = series((office, state, None), rec["county"]); U = rec["official_last_update_utc"]
                row = dict(source=src, county=rec["county"], race=f"{office}-{state}", official_last_update_utc=U, stamp_raw=rec["stamp_raw"], tz_assumed=rec["tz"], election_night_update=bool(U <= pd.Timestamp("2026-11-04 12:00", tz="UTC")))
                if s is None or len(s) == 0 or s.tot.iloc[-1] == 0: row["status"] = "no_civicapi_series"; out.append(row); continue
                end = s.t.iloc[-1]; fin = s.tot.iloc[-1]; ch = s[s.tot != s.tot.shift()]
                row.update(civic_window_end_utc=end, civic_final_total=int(fin), civic_changes_after_first_snapshot=len(ch) - 1)
                if U > end: row["status"] = "official_update_after_civicapi_window"; out.append(row); continue
                i = s.index[s.tot >= 0.99 * fin][0]; row.update(civic_99_of_final_utc=s.t[i], civic_first_snapshot_already_99=bool(i == 0), civic_prev_snapshot_utc=s.t[i - 1] if i > 0 else pd.NaT)
                row["delay_99_of_civic_final_min"] = round((s.t[i] - U).total_seconds() / 60, 1); row["delay_99_lower_bracket_min"] = round((s.t[i - 1] - U).total_seconds() / 60, 1) if i > 0 else np.nan
                if len(ch) > 1:
                    row["civic_last_change_utc"] = ch.t.iloc[-1]; row["delay_last_change_min"] = round((ch.t.iloc[-1] - U).total_seconds() / 60, 1); row["last_change_at_window_end"] = bool(ch.t.iloc[-1] == end)
                row["status"] = "ok"; out.append(row)
    return pd.DataFrame(out)

def clock_summary(K):
    rows = []
    for (src, race, en), g in K[K.status == "ok"].groupby(["source", "race", "election_night_update"]):
        d = g.delay_99_of_civic_final_min
        if not race.startswith("S"): continue
        rows.append(dict(source=src + " (clock only)", basis=f"end-of-count clock, {race}, " + ("official last update on election night (before 11-04 12:00 UTC)" if en else "official last update later"), n_rows=len(g), n_delay95=len(d), median_min=d.median(), q25_min=d.quantile(.25), q75_min=d.quantile(.75),
                         share_positive=(d > 0).mean(), max_min=d.max(), min_min=d.min(), n_first_snapshot_censored=int(g.civic_first_snapshot_already_99.sum()),
                         caveat="No tally is matched: official county last-update time against the first civicAPI snapshot at 99 percent of that county's last in-window total; negative = civicAPI reached its level before the county's last official load. Not a stamp-to-civicAPI tally delay and not pooled."))
    return pd.DataFrame(rows)

def nc_rows():
    ts = parse_nc(f"{D}/nc/nc_versions.xml"); ts = pd.Series(ts)
    night = ts[(ts >= "2026-11-04 00:00") & (ts < "2026-11-06 00:00")]; gaps = night.diff().dt.total_seconds().div(60).dropna()
    return dict(source="NC S3 upload times", n_versions_listed=len(ts), n_versions_11_04_to_11_05_utc=len(night), first_upload_utc=night.iloc[0], last_upload_utc=night.iloc[-1],
                median_gap_min=round(gaps.median(), 1), p90_gap_min=round(gaps.quantile(.9), 1), max_gap_min=round(gaps.max(), 1), get_of_old_versions="403 (81 of 81), contents not retrievable")

def summarize(R):
    cav = {"KS Sedgwick": "One county, 5 versions, report generation time (printed), within 2.2 min of the PDF CreationDate; early versions may be first-snapshot censored (civicAPI series starts 01:12 UTC); US Senate and US House 4 rows share each release",
           "KS Johnson": "One county, 5 versions, report generation time; Wednesday version printed 4:43 PM but PDF created 4:52 PM; Senate and US House 3 rows share each release",
           "IA Black Hawk": "One county, one report at 59 of 59 precincts, generation time; Senate, Governor and US House 2 rows share the release",
           "OR Multnomah": "One county, stamp is the announced release (publication clock; run stamp is 1 to 2 hours earlier, see delay_runstamp_min); PST assumed, PDF metadata offset +08:00 is inconsistent and ignored; Senate and Governor rows share each release",
           "WA Clark": "One county, 3 reports, generation time, PST assumed; sparse civicAPI snapshots (see crossing_gap_min)",
           "NJ county reports": "19 counties, one report each, generation time; ballots tallied (not votes), no scaling; 99 percent not computed; contains the 04:05 UTC bulk-update cluster and the frozen Gloucester feed"}
    R = R[R.status.isin(["reached", "reached_at_first_snapshot", "not_reached_95"])].copy()
    R["_p"] = R.race.str[0].map({"S": 0, "G": 1, "H": 2}); one = R.sort_values("_p").drop_duplicates(["source", "county", "version"])
    rows = []
    def add(name, df, basis, caveat, ident):
        d95 = df[df.ident95 if ident else slice(None)].delay95_min.dropna(); u = df[(df.ident95 if ident else True) & (df.status == "reached")].delay95_min.dropna()
        d90 = df[df.ident90].delay90_min.dropna(); d99 = df[df.ident99].delay99_min.dropna(); ds = df[df.delay_runstamp_min.notna()].delay_runstamp_min
        v = df[(df.ident95 if ident else slice(None))]; st = v.civic_at_stamp.astype(str)
        rows.append(dict(source=name, basis=basis, n_rows=len(v), n_delay95=len(d95), n_first_snapshot_censored=int((v.status == "reached_at_first_snapshot").sum()), n_not_reached_95=int((v.status == "not_reached_95").sum()),
                         median_min=d95.median(), q25_min=d95.quantile(.25), q75_min=d95.quantile(.75), share_positive=(d95 > 0).mean() if len(d95) else np.nan, max_min=d95.max(), min_min=d95.min(),
                         median_uncensored_min=u.median(), n_uncensored=len(u), n_ident90=len(d90), median_delay90_min=d90.median(), n_ident99=len(d99), median_delay99_min=d99.median(),
                         n_civic_ahead_at_stamp=int(st.str.startswith("ahead").sum()), n_civic_behind_at_stamp=int(st.str.startswith("behind").sum()), median_runstamp_delay_min=ds.median() if len(ds) else np.nan, caveat=caveat))
    pool = "Counties and versions are not a sample of states; stamps differ in meaning (report generation vs announced publication); rows within a county are serially dependent; do not read as a statewide lag or as a lag bound."
    for basis, df, ident in (("headline: identifiable at 95, one race per county-version", one, True), ("all versions with a 95 crossing, one race per county-version", one, False), ("all race rows, all versions", R, False)):
        for s_, g in df.groupby("source"): add(s_, g, basis, cav.get(s_, ""), ident)
        add("POOLED (all sources)", df, basis, pool, ident)
        add("POOLED without NJ", df[df.source != "NJ county reports"], basis, "New sources only (NJ was reported in docs/LAG.md section 4). " + pool, ident)
    return pd.DataFrame(rows)

def flag_identifiable(R):
    """A version's delay at threshold th says something about that version only if the previous version of the same county and race was below th of it (otherwise civicAPI's earlier snapshot already satisfied the test).
    New Jersey totals are ballots, which exceed votes by the undervote share, so its 99 percent threshold cannot be met on level and is not computed."""
    R = R.sort_values(["source", "county", "race", "stamp_utc"]).reset_index(drop=True)
    prev = R.groupby(["source", "county", "race"]).official_total.shift(1); R["prev_version_over_this"] = (prev / R.official_total).round(4)
    for th in THRS:
        tag = f"{int(round(th * 100))}"; R[f"ident{tag}"] = R.prev_version_over_this.isna() | (R.prev_version_over_this < th)
    R.loc[R.source == "NJ county reports", "ident99"] = False
    for th in THRS:
        tag = f"{int(round(th * 100))}"
        if tag == "99": R.loc[R.source == "NJ county reports", "delay99_min"] = np.nan
    return R

if __name__ == "__main__":
    R = pd.DataFrame([delay_row(r) for r in collect() + nj_rows()])
    # New Jersey must reproduce the existing nj_lag_direct.csv at 95 percent
    old = pd.read_csv(f"{OUT}/nj_lag_direct.csv").set_index("county").stamp_to_civic_delay_min; new = R[R.source == "NJ county reports"].set_index("county").delay95_min
    assert (old - new.reindex(old.index)).abs().max() < 0.051, "NJ does not reproduce nj_lag_direct.csv"; print("NJ reproduces nj_lag_direct.csv:", len(old), "counties")
    R = flag_identifiable(R)
    # run-stamp sensitivity for Multnomah (generation clock)
    m = R.stamp_alt_utc.notna()
    for i in R.index[m]:
        rid, s = series(("S", "OR", None) if R.race[i] == "S-OR" else ("G", "OR", None), R.county[i]); hit = s[s.tot >= 0.95 * R.official_total[i]]
        R.loc[i, "delay_runstamp_min"] = round((hit.t.iloc[0] - R.stamp_alt_utc[i]).total_seconds() / 60, 2) if len(hit) else np.nan
    # consistency checks of the parsers
    chk = pd.DataFrame(collect())
    bad = chk[(chk.get("pdf_creation_utc").notna()) & ((chk.stamp_utc - chk.pdf_creation_utc).abs() > pd.Timedelta(minutes=5))] if "pdf_creation_utc" in chk else []
    print("printed stamp vs PDF CreationDate differing by > 5 min:", len(bad))
    R.to_csv(f"{OUT}/official_delay.csv", index=False)
    S = summarize(R); S.to_csv(f"{OUT}/official_delay_summary.csv", index=False)
    K = clock_rows(); K.to_csv(f"{OUT}/official_clock_only.csv", index=False)
    S = pd.concat([S, clock_summary(K)], ignore_index=True); S.to_csv(f"{OUT}/official_delay_summary.csv", index=False)
    N = pd.DataFrame([nc_rows()]); N.to_csv(f"{OUT}/official_nc_clock.csv", index=False)
    pd.set_option("display.width", 250, "display.max_columns", 40, "display.max_rows", 300)
    print(R[["source", "county", "race", "version", "stamp_utc", "official_total", "civic_over_official_at_stamp", "status", "first_ge95_utc", "delay95_min", "delay95_lower_bracket_min", "ident95", "delay90_min", "delay99_min", "ident99", "delay_runstamp_min"]].to_string(index=False))
    print(S.to_string(index=False)); print(K.status.value_counts()); print(N.to_string(index=False))
