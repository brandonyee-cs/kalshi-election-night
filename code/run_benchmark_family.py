"""Amendment A8: the family of benchmark versions, rows 1 and 3 against every version, the minimum taken inside each state resample,
the market-at-t+0 row, median / symmetric-trim / winsorized rows, reliability table, half-vote log loss and count weights.
Reads data/derived/scoring_civicapi/snapshots.csv (the primary frozen run; nothing in it is rescored or edited) and the shift table in data/inputs.
Writes data/derived/table_family.csv, reliability.csv, halfvote_logloss.csv, halfvote_leader_lost.csv, count_weight_family.csv, family_versions.csv.
Positive gap = the market scores better (loss of the benchmark minus loss of the market). Same clip (0.001), same state-cluster resampling as Table 1.
Usage: python3 run_benchmark_family.py"""
import json, os
import numpy as np, pandas as pd
from common import ROOT
from kalshi_prices import load_market, race_markets
from benchmark import ShiftTable, prior_margin, prob_D
CLIP, SIGMA0_FROZEN = 0.001, 0.0908
SIGMAS = (0.064, 0.0908, 0.114); MULTS_POOLED = (1.0, 1.5, 2.0, 3.0); TUNE_GRID = np.arange(0.5, 4.01, 0.25)
D = f"{ROOT}/data/derived"
STATS = ["row1", "row3", "median", "sym5", "wins5"]  # mean; five largest dropped; median; five largest and five smallest dropped; winsorized 5+5 (all trims re-chosen inside each resample)

def ll(p, win): q = np.where(win == "D", p, 1 - p); return -np.log(np.clip(q, CLIP, 1 - CLIP))
def load_panel():
    P = pd.read_csv(f"{D}/scoring_civicapi/snapshots.csv"); P["t"] = pd.to_datetime(P.t, utc=True)
    R0 = pd.read_csv(f"{D}/scoring_civicapi/races.csv").set_index("race_id"); return P, R0
def shift_tables():
    h = pd.read_csv(f"{ROOT}/data/inputs/shift_2020_24.csv"); h = h[h.office != "president"]
    return {k: ShiftTable.fit(d.s.values, (d.final_margin - d.margin).values) for k, d in [("2020", h[h.year == 2020]), ("2024", h[h.year == 2024]), ("pooled", h)]}
def scaled(T, k): return ShiftTable(T.s, T.tau * k)
def bench_p(P, sigma0, T):
    return prob_D(prior_margin(P.p0.values, sigma0), sigma0, P.m.values, P.s.values, T)
def race_mean(P, v, ids):
    """Mean over snapshots within race, in the order of ids."""
    return pd.Series(v, index=P.race_id.values).groupby(level=0).mean().loc[ids].values
def count_weight(T, sigma0, s): return (1 / T(s) ** 2) / (1 / sigma0 ** 2 + 1 / T(s) ** 2)
def versions():
    """Fixed 18 plus the tuned one (key, fit, mult, sigma0)."""
    out = []
    for fit, mult in [("2020", 1.0), ("2024", 1.0)] + [("pooled", k) for k in MULTS_POOLED]:
        for s0 in SIGMAS: out.append((f"{fit}|x{mult:g}|s{s0:g}", fit, mult, s0))
    return out
def tuned_multipliers(P, T):
    """Leave-one-state-out choice of the tau multiplier on 2026 mean race log loss over all scored races (pooled table, sigma0 0.0908)."""
    ids = np.sort(P.race_id.unique()); st = P.groupby("race_id").state.first().loc[ids].values
    L = np.column_stack([race_mean(P, ll(bench_p(P, SIGMA0_FROZEN, scaled(T, k)), P.win.values), ids) for k in TUNE_GRID])
    ch = {}
    for s in np.unique(st): ch[s] = float(TUNE_GRID[np.argmin(L[st != s].mean(0))])
    return ch
def tuned_ll(P, T):
    ch = tuned_multipliers(P, T); out = np.zeros(len(P))
    for s, k in ch.items():
        m = (P.state == s).values; out[m] = ll(bench_p(P[m], SIGMA0_FROZEN, scaled(T, k)), P.win.values[m])
    return out, ch
# ---------- bootstrap
def stat_matrix(X):
    """X: V x n. Returns V x 5 in STATS order."""
    Xs = np.sort(X, axis=1); w = Xs.copy(); w[:, :5] = Xs[:, [5]]; w[:, -5:] = Xs[:, [-6]]
    return np.stack([X.mean(1), Xs[:, :-5].mean(1), np.median(X, 1), Xs[:, 5:-5].mean(1), w.mean(1)], axis=1)
def boot_matrix(M, states, B, seed):
    """M: V x R race-level gaps. Returns point (V,5) and draws (B,V,5); states resampled with replacement, all trims redone inside each resample."""
    rng = np.random.default_rng(seed); us = np.unique(states); idx = {u: np.where(states == u)[0] for u in us}
    est = stat_matrix(M); dr = np.empty((B, M.shape[0], len(STATS)))
    for b in range(B): dr[b] = stat_matrix(M[:, np.concatenate([idx[u] for u in rng.choice(us, len(us))])])
    return est, dr
def pct(d): return np.percentile(d, 2.5, axis=0), np.percentile(d, 97.5, axis=0)

def main():
    P, R0 = load_panel(); T = shift_tables(); mid = R0.index[(R0.p0 >= .1) & (R0.p0 <= .9)].values; assert len(mid) == 91
    ids = np.sort(mid); Pm = P[P.race_id.isin(mid)].copy(); win = P.win.values
    st91 = Pm.groupby("race_id").state.first().loc[ids].values
    # ---- versions on the 91 priced races
    vs = versions(); keys, cols, meta = [], [], []
    llm = race_mean(Pm, ll(Pm.p_mkt.values, Pm.win.values), ids)
    for key, fit, mult, s0 in vs:
        p = bench_p(Pm, s0, scaled(T[fit], mult)); keys.append(key); cols.append(race_mean(Pm, ll(p, Pm.win.values), ids) - llm); meta.append(dict(version=key, fit=fit, tau_mult=mult, sigma0=s0, tuned=False))
    frozen_key = f"pooled|x1|s{SIGMA0_FROZEN:g}"
    chk = race_mean(Pm, ll(Pm.p_bench.values, Pm.win.values), ids) - llm; k0 = keys.index(frozen_key)
    assert np.allclose(chk, cols[k0]), "frozen version does not reproduce snapshots.csv"; assert np.allclose(bench_p(Pm, SIGMA0_FROZEN, T["pooled"]), Pm.p_bench.values)
    # tuned on 2026 (19th version), multiplier chosen on all 408 scored races leave-one-state-out
    lt, ch = tuned_ll(P, T["pooled"]); lt = pd.Series(lt, index=P.index)
    keys.append("tuned2026|loso|s0.0908"); cols.append(race_mean(Pm, lt.loc[Pm.index].values, ids) - llm); meta.append(dict(version=keys[-1], fit="pooled", tau_mult=np.nan, sigma0=SIGMA0_FROZEN, tuned=True))
    pd.Series(ch, name="chosen_tau_mult").rename_axis("state").to_csv(f"{D}/family_tuned_multipliers.csv")
    nfix = len(vs); G = np.vstack(cols)
    # ---- extra comparison rows (not part of the minimum)
    llc = race_mean(Pm, ll(Pm.p0.values, Pm.win.values), ids); llb = race_mean(Pm, ll(Pm.p_bench.values, Pm.win.values), ids)
    extra = {"carry_over_market": llc - llm, "bench_over_carry": llc - llb}
    # market at t+0: price at the snapshot minute, last candle at or before t
    rm = race_markets(); p0m = np.full(len(Pm), np.nan); pos = {i: n for n, i in enumerate(Pm.index)}
    for rid, g in Pm.groupby("race_id"):
        mk = load_market(rm[rid]["tD"], 0.06); j = mk.t.values.searchsorted(g.t.values.astype("datetime64[ns]"), side="right") - 1
        v = np.where(j >= 0, mk.p.values[np.maximum(j, 0)], np.nan); p0m[[pos[i] for i in g.index]] = v
    ok = ~np.isnan(p0m); n_drop = int((~ok).sum()); Pt0 = Pm[ok]; assert set(Pt0.race_id) == set(ids)
    llm0 = race_mean(Pt0, ll(p0m[ok], Pt0.win.values), ids); llb0 = race_mean(Pt0, ll(Pt0.p_bench.values, Pt0.win.values), ids)
    extra["frozen|market_t0"] = llb0 - llm0
    extra["carry_over_market_t0"] = race_mean(Pt0, ll(Pt0.p0.values, Pt0.win.values), ids) - llm0
    ex_keys = list(extra); Ge = np.vstack([extra[k] for k in ex_keys]); GG = np.vstack([G, Ge]); allkeys = keys + ex_keys
    # ---- bootstraps: A (2,000, seed 20261215: rows 1 and 3 for the family) and B (20,000, seed 12345: all five rows)
    rows = []
    for B, seed in [(2000, 20261215), (20000, 12345)]:
        est, dr = boot_matrix(GG, st91, B, seed); lo, hi = pct(dr)
        for i, k in enumerate(allkeys):
            for s, sn in enumerate(STATS):
                if B == 2000 and sn not in ("row1", "row3"): continue
                rows.append(dict(boot=B, seed=seed, version=k, stat=sn, est=est[i, s], lo=lo[i, s], hi=hi[i, s]))
        for nm, sel in [("MIN_fixed18", np.arange(nfix)), ("MIN_all19", np.arange(nfix + 1))]:
            mn = dr[:, sel, :].min(axis=1); l, h = pct(mn)
            for s, sn in enumerate(STATS):
                if B == 2000 and sn not in ("row1", "row3"): continue
                a = sel[np.argmin(est[sel, s])]; rows.append(dict(boot=B, seed=seed, version=nm, stat=sn, est=est[sel, s].min(), lo=l[s], hi=h[s], argmin_version=allkeys[a]))
            # share of resamples in which each version is the minimiser, for the row-1 statistic
    T_ = pd.DataFrame(rows); T_.to_csv(f"{D}/table_family.csv", index=False)
    pd.DataFrame(meta).assign(count_weight_at_s0557=[float(count_weight(scaled(T[m["fit"]], 1.0 if np.isnan(m["tau_mult"]) else m["tau_mult"]), m["sigma0"], 0.557)) for m in meta]).to_csv(f"{D}/family_versions.csv", index=False)
    print(f"market-at-t+0 snapshots dropped (no candle at or before t): {n_drop} of {len(Pm)}")
    pd.set_option("display.width", 250); print(T_[T_.boot == 2000].pivot(index="version", columns="stat", values="est").round(3).to_string())
    print(T_[T_.version.str.startswith("MIN")].round(3).to_string())
    # ---- reliability over all reads
    rel = []
    for sample, PP in [("priced91", Pm), ("all408", P)]:
        for nm, col in [("benchmark_frozen", "p_bench"), ("carry_forward", "p0"), ("market", "p_mkt")]:
            d = PP[[col, "win", "race_id"]].copy(); d["y"] = (d.win == "D").astype(int)
            d["bin"] = pd.qcut(d[col], 10, labels=False, duplicates="drop")
            g = d.groupby("bin").agg(reads=("y", "size"), races=("race_id", "nunique"), mean_pred=(col, "mean"), pred_lo=(col, "min"), pred_hi=(col, "max"), realized=("y", "mean")).reset_index()
            g.insert(0, "forecaster", nm); g.insert(0, "sample", sample); rel.append(g)
    pd.concat(rel).to_csv(f"{D}/reliability.csv", index=False)
    # ---- half-vote log loss
    hv = pd.read_csv(f"{D}/calls/half_vote.csv"); hv = hv[hv.winner.isin(["D", "R"]) & hv.half_pwin_mkt.notna() & hv.half_pwin_bench.notna() & hv.p0.notna()].copy()
    # half_pwin_* in half_vote.csv is the probability assigned to the eventual winner; convert to the probability of a Democratic win
    for c in ("half_pwin_mkt", "half_pwin_bench"): hv[c] = np.where(hv.winner == "D", hv[c], 1 - hv[c])
    Tp = T["pooled"]; hv["p_bench2"] = prob_D(prior_margin(hv.p0.values, SIGMA0_FROZEN), SIGMA0_FROZEN, hv.half_m.values, hv.half_s.values, scaled(Tp, 2.0))
    chk = prob_D(prior_margin(hv.p0.values, SIGMA0_FROZEN), SIGMA0_FROZEN, hv.half_m.values, hv.half_s.values, Tp); dmax = float(np.abs(chk - hv.half_pwin_bench.values).max())
    hv["priced"] = (hv.p0 >= .1) & (hv.p0 <= .9); hv["in91"] = hv.race_id.isin(mid); out = []
    for nm, d in [("all races with a half-vote read and a market price", hv), ("p0 in [0.1, 0.9]", hv[hv.priced]), ("the 91 row-1 races with a read", hv[hv.in91])]:
        r = dict(sample=nm, races=len(d))
        for k, c in [("carry_forward", "p0"), ("market", "half_pwin_mkt"), ("benchmark_frozen", "half_pwin_bench"), ("benchmark_tau_x2", "p_bench2")]: r[f"ll_{k}"] = float(ll(d[c].values, d.winner.values).mean())
        out.append(r)
    pd.DataFrame(out).to_csv(f"{D}/halfvote_logloss.csv", index=False); print(pd.DataFrame(out).round(3).to_string()); print("max |bench recompute - half_pwin_bench|:", dmax)
    # leader-lost footnote file (three read definitions) and the leader-probability calibration the review quotes
    ll_rows = []
    for suf, nm in [("", "primary: first snapshot with eevp >= 0.5"), ("_lt", "last snapshot with eevp < 0.5"), ("_near", "snapshot nearest 0.5 within 0.1")]:
        d = pd.read_csv(f"{D}/calls/half_vote.csv"); lc = f"half_leader_is_loser{suf}"; d = d[d[lc].notna()]
        ll_rows.append(dict(definition=nm, reads=len(d), leader_lost=int(d[lc].astype(bool).sum())))
        pw = d[f"half_pwin_bench{suf}"].values; pl = np.where(d[f"half_leader{suf}"] == d.winner, pw, 1 - pw); lost = d[lc].astype(bool).values
        for lo_, hi_ in [(0.5, 0.7), (0.7, 0.9)]:
            k = (pl >= lo_) & (pl < hi_); ll_rows.append(dict(definition=nm + f" | benchmark prob for the count leader in [{lo_}, {hi_})", reads=int(k.sum()), leader_lost=int(lost[k].sum()), mean_leader_prob=float(pl[k].mean()) if k.any() else np.nan, leader_won_share=float(1 - lost[k].mean()) if k.any() else np.nan))
    pd.DataFrame(ll_rows).to_csv(f"{D}/halfvote_leader_lost.csv", index=False); print(pd.DataFrame(ll_rows).round(3).to_string())
    # ---- count weight at the half-vote read
    hs = pd.read_csv(f"{D}/calls/half_vote.csv").half_s.dropna(); cw = []
    for fit in ("2020", "2024", "pooled"):
        for s0 in SIGMAS: cw.append(dict(fit=fit, sigma0=s0, tau_at_s0557=float(T[fit](0.557)), weight_at_s0557=float(count_weight(T[fit], s0, 0.557)), weight_at_s0548=float(count_weight(T[fit], s0, 0.548)), median_weight_over_half_reads=float(np.median(count_weight(T[fit], s0, hs.values)))))
    pd.DataFrame(cw).to_csv(f"{D}/count_weight_family.csv", index=False); print(pd.DataFrame(cw).round(3).to_string())
if __name__ == "__main__": main()
