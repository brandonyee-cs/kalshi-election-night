"""Who run_scoring.py drops, and how much dropping could move Table 1 row 1 (races priced 10 to 90% at poll close, log-loss gap).
run_scoring.py is not imported or edited; its snapshot loop is copied into score() below with three knobs (spread cap, p0 staleness cap, s fallback)
and checked against data/derived/scoring_civicapi/races.csv at the primary setting (must reproduce every race and gap in that file; 408 races, 91 priced 10 to 90 after amendment A1).
`last_margin` is the Democratic minus Republican margin of the last downloaded civicAPI snapshot in the window, not a certified final margin (amendment A6).
Writes data/derived/selection/*.csv and prints the numbers used in docs/CALLS.md.  Usage: python3 selection.py"""
import json, os
import numpy as np, pandas as pd
from scipy.stats import norm
from scipy.optimize import minimize
from common import RAW, ROOT
from kalshi_prices import load_market, race_markets
from benchmark import ShiftTable, prior_margin, prob_D
SIGMA0 = 0.0908; OUT = f"{ROOT}/data/derived/selection"; os.makedirs(OUT, exist_ok=True)
S = pd.read_parquet(f"{ROOT}/data/derived/state_series.parquet"); EE = pd.read_parquet(f"{ROOT}/data/derived/nyt_eevp_2026.parquet")
rm = race_markets()
meta = {int(f[:-5]): json.load(open(f"{RAW}/civicapi/race/{f}")) for f in os.listdir(f"{RAW}/civicapi/race")}
h = pd.read_csv(f"{ROOT}/data/inputs/shift_2020_24.csv"); h = h[h.office != "president"]; T = ShiftTable.fit(h.s.values, (h.final_margin - h.margin).values)
def asof(df, t):
    i = df["t"].searchsorted(t, side="right") - 1
    return (df["p"].iloc[i], (t - df["t"].iloc[i]).total_seconds() / 60) if i >= 0 else (np.nan, np.nan)
def score(spread=0.06, stale=60, s_fallback=False):
    """Returns (race table with gaps, status table with one drop reason per scoreable race). Logic copied from run_scoring.py (nyt s source)."""
    rows, status = [], []
    for rid, g in S.groupby("race_id"):
        if rid not in rm: continue
        r = rm[rid]; mk = load_market(r["tD"], spread)
        if mk is None: continue
        win = "D" if r["resD"] == "yes" else "R" if r["resR"] == "yes" else None
        if win is None: continue
        close = pd.Timestamp(meta[rid]["polls_close"]); mclose = pd.Timestamp(r["close"])
        g = g.sort_values("t").drop_duplicates("t").reset_index(drop=True)
        tot = (g.D + g.R + g.O).replace(0, np.nan); g["m"] = ((g.D - g.R) / tot).fillna(0); g["s"] = g.pct_reporting / 100
        e = EE[EE.race_id == rid]; fb = False
        if e.empty:
            if not s_fallback: status.append((rid, "no_eevp")); continue
            fb = True
        else: g["s"] = pd.merge_asof(g[["t"]], e[["t", "eevp"]], on="t", direction="backward")["eevp"].fillna(0).values
        last_margin = g.m.iloc[-1]; p0, st0 = asof(mk, close)
        if np.isnan(p0) or st0 > stale: status.append((rid, "no_p0")); continue
        prev = close; n0 = len(rows)
        for _, x in g.iterrows():
            if x.t < close: prev = x.t; continue
            if x.t > mclose: break
            pm, _ = asof(mk, x.t + pd.Timedelta(minutes=2)); pstale, _ = asof(mk, prev - pd.Timedelta(minutes=1)); pfresh, _ = asof(mk, x.t - pd.Timedelta(minutes=1))
            if not (np.isnan(pm) or np.isnan(pstale) or np.isnan(pfresh)):
                rows.append(dict(race_id=rid, state=r["key"][1], office=r["key"][0], win=win, s=x.s, m=x.m, last_margin=last_margin, p0=p0, st0=st0, p_mkt=pm, p_stale=pstale, p_fresh=pfresh, fb=fb))
            prev = x.t
        status.append((rid, "scored" if len(rows) > n0 else "no_snapshot_in_window"))
    P = pd.DataFrame(rows)
    mu0 = prior_margin(P.p0.values, SIGMA0); P["p_bench"] = prob_D(mu0, SIGMA0, P.m.values, P.s.values, T)
    def ll(p, win): q = np.where(win == "D", p, 1 - p); return -np.log(np.clip(q, 1e-3, 1 - 1e-3))
    for c in ["bench", "mkt", "stale", "fresh"]: P[f"ll_{c}"] = ll(P[f"p_{c}"].values, P.win.values)
    g = P.groupby("race_id"); R = g.agg(state=("state", "first"), office=("office", "first"), n=("s", "size"), p0=("p0", "first"), st0=("st0", "first"), fb=("fb", "first"), last_margin=("last_margin", "first"))
    for k in ["bench", "mkt", "stale", "fresh"]: R[f"ll_{k}"] = g[f"ll_{k}"].mean()
    R["gap_ll"] = R.ll_bench - R.ll_mkt; R["gap_ll_stale"] = R.ll_bench - R.ll_stale; R["gap_ll_fresh"] = R.ll_bench - R.ll_fresh
    return R, pd.DataFrame(status, columns=["race_id", "status"]).set_index("race_id")
class Logit:
    """Plain maximum-likelihood logit (statsmodels is not installed); L2 penalty 1e-6 only for numerical safety."""
    def __init__(self, y, X): self.y, self.X = np.asarray(y, float), X
    def fit(self, disp=0):
        Xv = self.X.values.astype(float)
        f = lambda b: -(self.y * (Xv @ b) - np.log1p(np.exp(Xv @ b))).sum() + 1e-6 * (b ** 2).sum()
        r = minimize(f, np.zeros(Xv.shape[1]), method="BFGS"); self.b = r.x; self.cols = list(self.X.columns)
        p = 1 / (1 + np.exp(-Xv @ r.x)); H = (Xv * (p * (1 - p))[:, None]).T @ Xv; se = np.sqrt(np.diag(np.linalg.inv(H)))
        self.params = pd.Series(r.x, self.cols); self.pvalues = pd.Series(2 * norm.sf(np.abs(r.x / se)), self.cols); self.se = pd.Series(se, self.cols); return self
    def predict(self, X): return pd.Series(1 / (1 + np.exp(-X.values.astype(float) @ self.b)), X.index)
    class _S:
        pass
    @property
    def summary(self): return lambda: None
class sm:
    @staticmethod
    def add_constant(d): d = d.copy(); d.insert(0, "const", 1.0); return d
    Logit = Logit
rng = np.random.default_rng(20261215)
def boot_mean(v, st, B=2000):
    us = np.unique(st); idx = {u: np.where(st == u)[0] for u in us}
    bs = [v[np.concatenate([idx[u] for u in rng.choice(us, len(us))])].mean() for _ in range(B)]
    return v.mean(), np.percentile(bs, 2.5), np.percentile(bs, 97.5)
def row1(R, col="gap_ll"):
    m = R[(R.p0 >= .1) & (R.p0 <= .9)]; est, lo, hi = boot_mean(m[col].values, m.state.values)
    return dict(races=len(m), states=m.state.nunique(), gap=est, lo=lo, hi=hi)
if __name__ == "__main__":
    R0, st0 = score(); chk = pd.read_csv(f"{ROOT}/data/derived/scoring_civicapi/races.csv").set_index("race_id")
    assert len(R0) == len(chk) and (R0.index.sort_values() == chk.index.sort_values()).all() and np.allclose(R0.gap_ll.sort_index(), chk.gap_ll.sort_index()), "baseline does not reproduce run_scoring.py"
    print("baseline reproduces run_scoring.py:", len(R0), "races;", st0.status.value_counts().to_dict())
    # --- who is dropped
    cov = pd.read_csv(f"{ROOT}/data/derived/coverage.csv").set_index("race_id")
    U = st0.join(cov[["office", "state"]], lsuffix="", rsuffix="_c")
    fm = S.sort_values("t").groupby("race_id").apply(lambda g: ((g.D - g.R) / (g.D + g.R + g.O).replace(0, np.nan)).fillna(0).iloc[-1], include_groups=False)
    U["last_margin"] = fm; U["absm"] = U.last_margin.abs()
    U["office"] = U.index.map(lambda i: rm[i]["key"][0]); U["state"] = U.index.map(lambda i: rm[i]["key"][1])
    U["dropped"] = U.status != "scored"
    # does a poll-close price exist at all (any spread, any age)? and how old is it
    info = {}
    for rid in U.index:
        mk = load_market(rm[rid]["tD"], 9); close = pd.Timestamp(meta[rid]["polls_close"]); p, a = asof(mk, close) if mk is not None else (np.nan, np.nan)
        mk6 = load_market(rm[rid]["tD"], 0.06); p6, a6 = asof(mk6, close) if mk6 is not None else (np.nan, np.nan)
        info[rid] = dict(p0_any=p, age_any=a, p0_6=p6, age_6=a6, first_candle_after_close=bool(mk is not None and mk.t.iloc[0] > close))
    U = U.join(pd.DataFrame(info).T.astype({"first_candle_after_close": bool}))
    U.to_csv(f"{OUT}/universe_status.csv")
    print(U.groupby("status").size())
    print("by office\n", pd.crosstab(U.office, U.status, margins=True))
    print("closeness |final margin| by status\n", U.groupby("status").absm.describe().round(3))
    print("first candle after poll close, by status\n", U.groupby("status").first_candle_after_close.mean().round(2))
    print("age of last valid (<=0.06) poll-close candle among no_p0, quantiles", U[U.status == "no_p0"].age_6.quantile([.1, .25, .5, .75, .9]).round(0).to_dict())
    print("p0 with any spread among no_p0:", U[U.status == "no_p0"].p0_any.describe().round(3).to_dict())
    # proxy: P(priced 10-90 at poll close | |final margin|, office) fitted on scored races
    Sc = U[U.status == "scored"].join(R0[["p0"]]); Sc["mid"] = ((Sc.p0 >= .1) & (Sc.p0 <= .9)).astype(int)
    X = lambda d: sm.add_constant(pd.DataFrame({"absm": d.absm, "sen": (d.office != "H").astype(float)}))
    fit = sm.Logit(Sc.mid, X(Sc)).fit(disp=0); print(pd.DataFrame({"coef": fit.params, "se": fit.se, "p": fit.pvalues}).round(3))
    U["p_mid_hat"] = fit.predict(X(U)); k_all = U[U.dropped].p_mid_hat.sum(); k_reason = U[U.dropped].groupby("status").p_mid_hat.agg(["sum", "size"])
    print("expected number of dropped races that would be priced 10-90:", round(k_all, 1), "\n", k_reason.round(1))
    print("scored mid races", int(Sc.mid.sum()), " share of races with |final margin|<0.116 (|z|<1.28 sigma0) among dropped", round((U[U.dropped].absm < 0.116).mean(), 3), "scored", round((U[~U.dropped].absm < 0.116).mean(), 3))
    # proxy from the outcome-only Phi(M/sigma0): agreement with actual p0 on scored races
    print("corr(actual p0, Phi(final margin/sigma0)) on scored races:", round(np.corrcoef(Sc.p0, norm.cdf(Sc.last_margin / SIGMA0))[0, 1], 3))
    U.to_csv(f"{OUT}/universe_status.csv")
    # --- sensitivity grid
    res = []; base = row1(R0); res.append(dict(setting="primary (spread 0.06, p0 within 60 min)", n_scored=len(R0), **base))
    keep = {}
    for nm, kw in [("p0 within 120 min", dict(stale=120)), ("p0 within 360 min", dict(stale=360)), ("p0 any age", dict(stale=1e9)),
                   ("all spreads, p0 within 120 min", dict(spread=9, stale=120)), ("all spreads, p0 any age", dict(spread=9, stale=1e9)),
                   ("p0 within 120 min, no-eevp races with civicAPI share", dict(stale=120, s_fallback=True))]:
        R, st = score(**kw); keep[nm] = (R, st)
        new = R.index.difference(R0.index); r = row1(R); r2 = row1(R, "gap_ll_stale");
        nm_mid = R.loc[new]; nm_mid = nm_mid[(nm_mid.p0 >= .1) & (nm_mid.p0 <= .9)]
        res.append(dict(setting=nm, n_scored=len(R), newly_scored=len(new), new_mid=len(nm_mid), new_mid_gap=nm_mid.gap_ll.mean() if len(nm_mid) else np.nan, stale_gap=r2["gap"], stale_lo=r2["lo"], stale_hi=r2["hi"], **r))
    G = pd.DataFrame(res); G.to_csv(f"{OUT}/sensitivity.csv", index=False); print(G.round(3).to_string())
    for nm, (R, st) in keep.items():
        new = R.index.difference(R0.index)
        if len(new): R.loc[new].assign(setting=nm).to_csv(f"{OUT}/newly_scored_{nm.replace(' ', '_').replace(',', '')[:40]}.csv")
    # --- reweighting: weight priced-10-90 races by 1 / P(scored | office, |final margin|) estimated on the 489 scoreable races
    U["scored"] = (~U.dropped).astype(int)
    fw = sm.Logit(U.scored, X(U)).fit(disp=0); U["pr_scored"] = fw.predict(X(U))
    mid = R0[(R0.p0 >= .1) & (R0.p0 <= .9)].join(U[["pr_scored", "absm"]])
    w = 1 / mid.pr_scored; wmean = np.sum(w * mid.gap_ll) / w.sum()
    us = mid.state.unique(); idx = {u: np.where(mid.state.values == u)[0] for u in us}; bs = []
    for _ in range(2000):
        ii = np.concatenate([idx[u] for u in rng.choice(us, len(us))]); bs.append(np.sum(w.values[ii] * mid.gap_ll.values[ii]) / w.values[ii].sum())
    print("reweighted row 1 (inverse P(scored | office, |margin|)):", round(wmean, 4), np.percentile(bs, [2.5, 97.5]).round(4), "weights range", round(w.min(), 2), round(w.max(), 2))
    pd.DataFrame([dict(statistic="row 1 reweighted by inverse P(scored | office, |last downloaded margin|)", races=len(mid), est=wmean, lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5), weight_min=w.min(), weight_max=w.max(), unweighted_row1=mid.gap_ll.mean())]).to_csv(f"{OUT}/reweighted_row1.csv", index=False)
    mid.assign(weight=w).to_csv(f"{OUT}/reweighted_row1_races.csv")
    # --- gap by closeness among the 90 (does closeness predict the gap?)
    mid["tertile"] = pd.qcut(mid.absm, 3, labels=["closest", "middle", "widest"])
    print(mid.groupby("tertile", observed=True).gap_ll.agg(["size", "mean", "median"]).round(3)); print("by office", mid.groupby("office").gap_ll.agg(["size", "mean"]).round(3))
    # --- break-even: how large a mean gap would the dropped mid-priced races need to move the estimate to the lower CI limit or to zero
    n, g0 = len(mid), mid.gap_ll.mean(); lo = base["lo"]; bt = []
    for k in (k_all, 2 * k_all, 4 * k_all):
        for tgt, nm in ((lo, "lower 95% limit"), (0.0, "zero")):
            bt.append(dict(extra_mid_races=round(k, 1), target=nm, required_mean_gap_of_dropped=(tgt * (n + k) - n * g0) / k))
    B = pd.DataFrame(bt); B.to_csv(f"{OUT}/breakeven.csv", index=False); print(B.round(3).to_string())
    print("per-race gap, 90 races: min", mid.gap_ll.min().round(3), "p5", mid.gap_ll.quantile(.05).round(3), "median", mid.gap_ll.median().round(3), "max", mid.gap_ll.max().round(3))
    pd.DataFrame({"term": fit.params.index, "coef": fit.params.values, "p": fit.pvalues.values}).to_csv(f"{OUT}/mid_logit.csv", index=False)
    mid.to_csv(f"{OUT}/row1_races.csv")
