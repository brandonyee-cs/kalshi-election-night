"""Race calls vs the Kalshi winner-market price path (does not need Decision Desk HQ data).
Writes data/derived/calls/calls_races.csv (one row per race with a D-market and a D or R winner), data/derived/calls/half_vote.csv
and prints the summary numbers used in docs/CALLS.md.
Definitions
  call            first civicAPI snapshot whose called_at is set; called_at is the field value (the snapshot lags it by under a minute at the median).
  called winner   candidate with winner=true in that snapshot, mapped to D, R or O by party label.
  price           eventual winner's price = D midpoint (spread <= 0.06, last valid midpoint carried) for a D winner, 1 minus it for an R winner,
                  read at the last candle at or before the time; NaN when that candle is older than STALE minutes or the time is after market close.
  half            first snapshot with NYT eevp >= 0.5 (eevp as of the snapshot); counted leader by D minus R votes; price read at snapshot + 2 minutes,
                  the run_scoring.py rule; benchmark from the primary inputs (shift_2020_24.csv, sigma0 0.0908).
Usage: python3 calls.py"""
import gzip, json, os
import numpy as np, pandas as pd
from common import RAW, ROOT
from kalshi_prices import load_market, race_markets
from benchmark import ShiftTable, prior_margin, prob_D
CAP, STALE, SIGMA0 = 0.06, 60, 0.0908
OUT = f"{ROOT}/data/derived/calls"; os.makedirs(OUT, exist_ok=True)
def party(p):
    p = (p or "").lower(); return "D" if p.startswith("democrat") else "R" if p.startswith("republic") else "O"
def pw_asof(mk, t, stale=STALE):
    """Eventual-D price at the last candle at or before t; (price, minutes since that candle)."""
    i = mk["t"].searchsorted(t, side="right") - 1
    if i < 0: return np.nan
    age = (t - mk["t"].iloc[i]).total_seconds() / 60
    return mk["p"].iloc[i] if age <= stale else np.nan
def first_cross(pw_t, pw_p, thr):
    k = np.where(pw_p >= thr)[0]; return pw_t[k[0]] if len(k) else pd.NaT
def stable_from(pw_t, pw_p, thr, end):
    """Start of the final uninterrupted run at or above thr that reaches the last candle at or before `end`."""
    m = pw_t <= end
    if not m.any(): return pd.NaT
    p = pw_p[m]; t = pw_t[m]
    if p[-1] < thr: return pd.NaT
    bad = np.where(p < thr)[0]; return t[bad[-1] + 1] if len(bad) else t[0]
def load_inputs():
    S = pd.read_parquet(f"{ROOT}/data/derived/state_series.parquet")
    EE = pd.read_parquet(f"{ROOT}/data/derived/nyt_eevp_2026.parquet")
    meta = {int(f[:-5]): json.load(open(f"{RAW}/civicapi/race/{f}")) for f in os.listdir(f"{RAW}/civicapi/race")}
    h = pd.read_csv(f"{ROOT}/data/inputs/shift_2020_24.csv"); h = h[h.office != "president"]
    T = ShiftTable.fit(h.s.values, (h.final_margin - h.margin).values)
    return S, EE, meta, T
def called_winner(rid, t_first, meta):
    """Winner flags in the first snapshot with called_at set (file named by civicAPI save time); party labels are taken from the final race file
    by candidate name because early snapshots can carry a placeholder label (NM Senate reads 'Nonpartisan' for both candidates)."""
    import glob
    pm = {c["name"]: party(c.get("party")) for c in meta[rid]["candidates"]}
    for f in sorted(glob.glob(f"{RAW}/civicapi/snap/{rid}/*.json.gz")):
        d = json.load(gzip.open(f))
        if pd.Timestamp(d["timestamp"]) >= t_first:
            return [pm.get(c["name"], party(c.get("party"))) for c in d["data"]["candidates"] if c.get("winner")]
    return []
def build():
    S, EE, meta, T = load_inputs(); rm = race_markets(); rows, half = [], []
    for rid, r in sorted(rm.items()):
        win = "D" if r["resD"] == "yes" else "R" if r["resR"] == "yes" else None
        if win is None: continue
        mk = load_market(r["tD"], CAP)
        if mk is None: continue
        g = S[S.race_id == rid].sort_values("t").drop_duplicates("t").reset_index(drop=True)
        if len(g) < 2: continue
        mclose = pd.Timestamp(r["close"]); pclose = pd.Timestamp(meta[rid]["polls_close"])
        W = (lambda pd_: pd_ if win == "D" else 1 - pd_)  # D price -> eventual winner's price
        pt = mk["t"].dt.tz_convert("UTC").dt.tz_localize(None).values; pp = W(mk["p"].values)
        row = dict(race_id=rid, office=r["key"][0], state=r["key"][1], district=r["key"][2], winner=win, polls_close=pclose, market_close=mclose,
                   last_candle=mk["t"].iloc[-1])
        c = g[g.called_at.notna()]
        if len(c):
            t1 = c.t.iloc[0]; ca = pd.Timestamp(c.called_at.iloc[0]); fl = called_winner(rid, t1, meta)
            cw = fl[0] if len(fl) == 1 else ("multi" if fl else "none")
            row.update(called_at=ca, first_snap_called=t1, snap_lag_min=(t1 - ca).total_seconds() / 60, called_winner=cw, n_called_changes=c.called_at.nunique(), called_at_last=pd.Timestamp(c.called_at.iloc[-1]),
                       call_after_close_min=(ca - pclose).total_seconds() / 60, close_minus_call_min=(mclose - ca).total_seconds() / 60)
            for k in (60, 30, 15, 5, 0):
                row[f"pw_m{k}"] = W(pw_asof(mk, ca - pd.Timedelta(minutes=k))) if ca - pd.Timedelta(minutes=k) <= mclose else np.nan
            row["pw_at_close"] = pp[-1]
            end = min(ca, mclose).tz_convert("UTC").tz_localize(None).to_datetime64()
            for thr, nm in ((.95, "95"), (.99, "99")):
                f = first_cross(pt, pp, thr); s_ = stable_from(pt, pp, thr, end)
                row[f"min_before_first{nm}"] = (ca.tz_convert("UTC").tz_localize(None) - pd.Timestamp(f)).total_seconds() / 60 if pd.notna(f) else np.nan
                row[f"min_before_stable{nm}"] = (ca.tz_convert("UTC").tz_localize(None) - pd.Timestamp(s_)).total_seconds() / 60 if pd.notna(s_) else np.nan
            pe = pw_asof(mk, min(ca, mclose)); row["pw_call_or_close"] = W(pe) if pd.notna(pe) else np.nan
            pl = row["pw_call_or_close"]; row["loser_priced_above_half_at_call"] = (pl < 0.5) if pd.notna(pl) else np.nan
        # half-vote reads, same snapshot and price rule as run_scoring.py. Variants of "about half": ge (first snapshot with eevp >= 0.5, primary),
        # lt (last snapshot with eevp < 0.5), near (snapshot with eevp closest to 0.5 within 0.1)
        e = EE[EE.race_id == rid]
        if len(e):
            g = g.copy(); g["s"] = pd.merge_asof(g[["t"]], e[["t", "eevp"]], on="t", direction="backward")["eevp"].fillna(0).values
            tot = (g.D + g.R + g.O).replace(0, np.nan); g["m"] = ((g.D - g.R) / tot).fillna(0)
            gg = g[g.t >= pclose]; pcl = pw_asof(mk, pclose, 60); row["p0"] = pcl
            ch = {"ge": gg[gg.s >= .5].head(1), "lt": gg[gg.s < .5].tail(1), "near": gg[(gg.s - .5).abs() <= .1].assign(d=lambda z: (z.s - .5).abs()).sort_values("d").head(1)}
            for v, ev in ch.items():
                sf = "" if v == "ge" else "_" + v
                if not len(ev): continue
                x = ev.iloc[0]; tp = x.t + pd.Timedelta(minutes=2)
                row.update({f"half_t{sf}": x.t, f"half_s{sf}": x.s, f"half_m{sf}": x.m})
                if tp <= mclose:
                    pD = pw_asof(mk, tp); pwin = W(pD) if pd.notna(pD) else np.nan
                    pb = np.nan
                    if pd.notna(pcl):
                        mu0 = prior_margin(np.array([pcl]), SIGMA0); pbD = prob_D(mu0, SIGMA0, np.array([x.m]), np.array([x.s]), T)[0]
                        pb = pbD if win == "D" else 1 - pbD
                    lead = "D" if x.m > 0 else "R" if x.m < 0 else "tie"
                    row.update({f"half_leader{sf}": lead, f"half_leader_is_loser{sf}": (lead != win and lead != "tie"), f"half_pwin_mkt{sf}": pwin, f"half_pwin_bench{sf}": pb})
        rows.append(row)
    R = pd.DataFrame(rows); R.to_csv(f"{OUT}/calls_races.csv", index=False); return R
def summarize(R):
    out = {}
    out["races"] = len(R); out["with_call"] = int(R.called_at.notna().sum())
    C = R[R.called_at.notna()]
    out["called_winner_agrees_with_market_result"] = int((C.called_winner == C.winner).sum()); out["called_winner_disagrees"] = int((C.called_winner != C.winner).sum())
    out["disagree_detail"] = C[C.called_winner != C.winner][["race_id", "state", "office", "winner", "called_winner"]].to_dict("records")
    out["market_closed_before_call"] = int((C.close_minus_call_min < 0).sum())
    out["call_lag_stats"] = C.close_minus_call_min.describe().round(1).to_dict()
    for k in (60, 30, 15, 5, 0): out[f"pw_m{k}"] = C[f"pw_m{k}"].describe().round(3).to_dict()
    for nm in ("95", "99"):
        for kind in ("first", "stable"):
            v = C[f"min_before_{kind}{nm}"]; out[f"min_before_{kind}{nm}"] = dict(n=int(v.notna().sum()), median=round(v.median(), 1), p25=round(v.quantile(.25), 1), p75=round(v.quantile(.75), 1),
                                                                         frac_before_call=round(float((v > 0).sum() / max(v.notna().sum(), 1)), 3))
    out["loser_priced_above_half_at_call"] = int((C.loser_priced_above_half_at_call == True).sum()); out["price_at_call_available"] = int(C.loser_priced_above_half_at_call.notna().sum())
    out["loser_priced_above_half_call_or_close"] = out.pop("loser_priced_above_half_at_call"); out["price_call_or_close_available"] = out.pop("price_at_call_available")
    for v in ("", "_lt", "_near"):
        H = R[R[f"half_leader{v}"].notna()]; L = H[H[f"half_leader_is_loser{v}"] == True]
        a = L[L[f"half_pwin_mkt{v}"].notna()]; b = L[L[f"half_pwin_bench{v}"].notna()]; both = a[a[f"half_pwin_bench{v}"].notna()]
        out["half" + (v or "_ge")] = dict(races_read=len(H), leader_is_loser=len(L), mkt_favors_winner=(int((a[f"half_pwin_mkt{v}"] > .5).sum()), len(a)),
            bench_favors_winner=(int((b[f"half_pwin_bench{v}"] > .5).sum()), len(b)), mkt_common=(int((both[f"half_pwin_mkt{v}"] > .5).sum()), len(both)),
            bench_common=(int((both[f"half_pwin_bench{v}"] > .5).sum()), len(both)), ties=int((a[f"half_pwin_mkt{v}"] == .5).sum()))
    H = R[R.half_leader.notna()]; L = H[H.half_leader_is_loser == True]
    # trailing candidate favored by the market at half: leader != D side with price > .5 for the trailer
    return out, L
if __name__ == "__main__":
    R = build(); out, L = summarize(R)
    print(json.dumps(out, indent=1, default=str))
    H = R[R.half_leader.notna()].copy()
    pD = np.where(H.winner == "D", H.half_pwin_mkt, 1 - H.half_pwin_mkt)
    H["mkt_favors_trailer"] = np.where(np.isnan(pD), np.nan, np.where(H.half_leader == "D", pD < .5, np.where(H.half_leader == "R", pD > .5, np.nan)))
    print("market favors the trailing candidate at half:", int((H.mkt_favors_trailer == 1).sum()), "of", int(H.mkt_favors_trailer.notna().sum()))
    # half_vote.csv is the UNFILTERED table: every race with a half-vote read under any of the three definitions (ge, lt, near), so the ge, lt and near summaries printed here reproduce from it.
    HA = R[R[["half_leader", "half_leader_lt", "half_leader_near"]].notna().any(axis=1)].copy()
    pDa = np.where(HA.winner == "D", HA.half_pwin_mkt, 1 - HA.half_pwin_mkt)
    HA["mkt_favors_trailer"] = np.where(np.isnan(pDa), np.nan, np.where(HA.half_leader == "D", pDa < .5, np.where(HA.half_leader == "R", pDa > .5, np.nan)))
    HA.to_csv(f"{OUT}/half_vote.csv", index=False)
    # races priced 10 to 90% at poll close (p0 read as in run_scoring.py): timing of the 0.95 and 0.99 crossings relative to the call
    M = R[(R.p0 >= .1) & (R.p0 <= .9) & R.called_at.notna()]
    print("MID subset: races with call", len(M))
    for nm in ("95", "99"):
        for kind in ("first", "stable"):
            v = M[f"min_before_{kind}{nm}"]; print(kind, nm, "n", int(v.notna().sum()), "median", round(v.median(), 1), "p25", round(v.quantile(.25), 1), "p75", round(v.quantile(.75), 1), "share before call", round(float((v > 0).sum() / max(v.notna().sum(), 1)), 3))
    print(M[["pw_m60", "pw_m30", "pw_m15", "pw_m5", "pw_m0", "pw_at_close", "pw_call_or_close"]].agg(["count", "mean", "median", "min"]).round(3).to_string())
    print("market closed before call, mid subset:", int((M.close_minus_call_min < 0).sum()), " min price at call or close", round(M.pw_call_or_close.min(), 3))
    Z = H[(H.half_leader_is_loser == True) & (H.mkt_favors_trailer == 1)]; print("leader is loser and market favored the loser:", len(Z)); print(Z[["race_id", "state", "office", "district", "half_s", "half_m", "p0", "half_pwin_mkt", "half_pwin_bench"]].round(3).to_string())
    print("half_s of the 'ge' read among leader-loser races", H[H.half_leader_is_loser == True].half_s.describe().round(3).to_dict())
    print("races with no call:", int(R.called_at.isna().sum()), "; call after close minutes quantiles", R.call_after_close_min.quantile([.1, .25, .5, .75, .9]).round(0).to_dict())
    for k in (60, 30, 15, 5, 0): print(k, "n price", int(R[f"pw_m{k}"].notna().sum()))
