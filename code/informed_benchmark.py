"""Informed benchmark: the count-only benchmark plus the 2024 vote of the counties still counting.
Model (all margins are (D - R) / all votes):
  counted margin by county, county 2024 vote V0_c and margin m0_c from the NYT 2024 file of the same office (statewide) or the same
  district (House county portions).
  turnout ratio k  : weighted median of (counted_c / pct_c) / V0_c over counties with pct >= 20; else (counted / eevp) / sum V0
  expected total   : T_c = counted_c / pct_c (pct >= 20), else k * V0_c; remaining_c = max(T_c - counted_c, 0), 0 when pct >= 99.5
  state swing delta: sum_c w_c (margin_c - m0_c) / sum_c w_c, w_c = counted_c * pct_c
  remaining margin : m0_c + delta + lam_c * (margin_c - m0_c - delta), lam_c = A / (A + 1 / counted_c)   (county deviation persists)
  forecast         : M_hat = counted + sum remaining_c * remaining margin_c, over all votes
  uncertainty      : sd^2 = A * sum rem_c^2 / Vt^2 + B * (sum rem_c / Vt)^2,  A, B fitted by Gaussian MLE on 2024 pseudo snapshots
Ballot-type counting order is NOT modelled (not estimable from the files on disk, see docs/INFORMED.md).
Run `python3 informed_benchmark.py` to build the 2024 validation (writes data/derived/informed/)."""
import json, os, re, sys
import numpy as np, pandas as pd
from scipy.stats import norm
from scipy.optimize import minimize
from common import ROOT
INF = f"{ROOT}/data/derived/informed"
SD_FLOOR = 0.003

def norm_name(x):
    x = str(x).lower().replace("_", " ").replace(".", "").replace("'", "").strip()
    x = re.sub(r"\s+(town|city|township|borough|plantation)$", "", x)
    return x

def norm_county_key(x):
    """Name key for the county join when civicAPI carries no fips (amendment A6): lower case, every non-alphanumeric character removed
    ("Lac qui Parle" and lac_qui_parle both give lacquiparle; "St. Joseph" and st_joseph both give stjoseph)."""
    return re.sub(r"[^a-z0-9]", "", str(x).lower())

def county_name_lookup(d):
    """Returns f(civicapi_county_name) -> 2024 county fips or None, from the county-level NYT 2024 units of one race (amendment A6).
    Exact normalized match first ('roanoke_city' -> NYT 'Roanoke City'). If the civicAPI name ends in 'city' and has no exact match, the suffix is dropped
    and the match is restricted to independent-city fips (county code 500 or above, as in Virginia), so 'lynchburg_city' reaches NYT 'Lynchburg' (51680)
    and never the county of the same name ('roanoke_city' cannot reach Roanoke County 51161)."""
    u = d[d.level != "township"]; exact, indep = {}, {}
    for f, n in zip(u.fips, u.name):
        k = norm_county_key(n); exact.setdefault(k, f)
        if int(str(f)[2:]) >= 500: indep.setdefault(k, f)
    def f(name):
        k = norm_county_key(name)
        if k in exact: return exact[k]
        if k.endswith("city") and k[:-4] in indep: return indep[k[:-4]]
        return None
    return f

class Prior:
    """County-level 2024 prior for one race: arrays V0 (votes), m0 (margin), keyed by county fips or normalized town name."""
    def __init__(self, df, mode):
        self.mode = mode
        if mode == "county": key = df.fips
        else: key = df.name.map(norm_name)
        g = df.assign(key=key).groupby("key")[["D", "R", "tot"]].sum()
        g = g[g.tot > 0]
        self.keys = list(g.index); self.V0 = g.tot.values.astype(float); self.m0 = ((g.D - g.R) / g.tot).values
        self.ix = {k: i for i, k in enumerate(self.keys)}
        self.total = self.V0.sum()

def weighted_median(x, w):
    o = np.argsort(x); x, w = x[o], w[o]; c = np.cumsum(w); return x[np.searchsorted(c, c[-1] / 2)]

def forecast(v, mrg, pct, V0, m0, A, B, s_eevp=None, v_extra=0.0, d_extra=0.0):
    """v, mrg, pct, V0, m0: arrays over prior units. v_extra, d_extra: counted votes and counted D-R vote difference in regions without a prior.
    Returns (M_hat, sd, diagnostics) or None when the turnout ratio cannot be set."""
    v = np.asarray(v, float); pct = np.asarray(pct, float)
    cnt = v.sum() + v_extra
    if cnt <= 0: return None
    ok = (pct >= 20) & (v > 0) & (V0 > 0)
    if ok.any(): k = weighted_median((v[ok] / (pct[ok] / 100)) / V0[ok], V0[ok])
    elif s_eevp and s_eevp > 0: k = cnt / s_eevp / V0.sum()
    else: return None
    T = np.where(ok, v / np.maximum(pct, 1e-9) * 100, k * V0)
    T = np.maximum(T, v); rem = np.where(pct >= 99.5, 0.0, T - v)
    w = v * pct; dsw = (w * (mrg - m0)).sum() / w.sum() if w.sum() > 0 else 0.0
    g = np.where(v > 0, mrg - m0 - dsw, 0.0); lam = A / (A + 1 / np.maximum(v, 1.0))
    mrem = np.clip(m0 + dsw + lam * g, -1, 1)
    Vt = cnt + rem.sum(); M = ((v * mrg).sum() + d_extra + (rem * mrem).sum()) / Vt
    sd = np.sqrt(A * (rem ** 2).sum() / Vt ** 2 + B * (rem.sum() / Vt) ** 2)
    return M, max(sd, SD_FLOOR), dict(k=k, delta=dsw, rem_share=rem.sum() / Vt, r2=(rem ** 2).sum() / Vt ** 2, r1=(rem.sum() / Vt) ** 2)

# ------------------------------------------------------------------ 2024 validation on pseudo snapshots
def pseudo_snapshots(d, rng):
    """d: units of one 2024 statewide race with final D, R, tot and 2020 presidential D20, R20, tot20 (aggregated to county fips).
    Yields pseudo-snapshots: a prefix of counties (in one of several orders) is fully counted, the rest not at all."""
    d = d[(d.tot > 0) & (d.tot20 > 0)].reset_index(drop=True)
    if len(d) < 6: return
    n = len(d); fin = d.tot.values; Mf = (d.D - d.R).sum() / fin.sum(); m20 = ((d.D20 - d.R20) / d.tot20).values
    orders = {"size_asc": np.argsort(fin), "size_desc": np.argsort(-fin), "lean_R_first": np.argsort(m20), "lean_D_first": np.argsort(-m20)}
    for r in range(3): orders[f"random{r}"] = rng.permutation(n)
    for name, o in orders.items():
        cum = np.cumsum(fin[o]) / fin.sum()
        for f in np.arange(0.1, 0.95, 0.1):
            j = int(np.argmin(np.abs(cum - f)))
            if j < 0 or j >= n - 1: continue
            c = o[: j + 1]; mask = np.zeros(n, bool); mask[c] = True
            yield dict(order=name, f=f, mask=mask, s=fin[mask].sum() / fin.sum(), Mf=Mf)

def _unused(P24):
    """Pseudo-snapshot table with the informed forecast ingredients for A, B = (1, 1); the quantities are linear in A and B except lam, so refit by loop."""
    return P24

def build_units_2024():
    d = pd.read_parquet(f"{INF}/nyt24_county.parquet")
    # a unit is a county; townships are summed to their county fips
    pres = d[d.office == "P"].groupby(["state", "fips"], as_index=False)[["D20", "R20", "tot20"]].sum()
    races = {}
    for (off, st, dist), g in d[d.office.isin(["S", "G", "P"])].groupby(["office", "state", "district"], dropna=False):
        u = g.groupby("fips", as_index=False)[["D", "R", "tot", "D20", "R20", "tot20"]].sum()
        if off != "P":  # 2020 presidential prior from the President file of the same state
            u = u[["fips", "D", "R", "tot"]].merge(pres[pres.state == st][["fips", "D20", "R20", "tot20"]], on="fips", how="inner")
        races[(off, st)] = u
    return races

def make_panel(races, rng):
    rows = []
    for (off, st), u in races.items():
        u = u[(u.tot > 0) & (u.tot20 > 0)].reset_index(drop=True)
        for ps in pseudo_snapshots(u, rng):
            mk = ps["mask"]; rows.append(dict(off=off, state=st, order=ps["order"], f=ps["f"], s=ps["s"], Mf=ps["Mf"], _u=u, _mk=mk))
    return rows

def eval_panel(rows, A, B):
    out = []
    for r in rows:
        u, mk = r["_u"], r["_mk"]
        v = np.where(mk, u.tot.values, 0.0); mrg = np.where(mk, (u.D - u.R) / u.tot, 0.0).astype(float); pct = np.where(mk, 100.0, 0.0)
        V0 = u.tot20.values.astype(float); m0 = ((u.D20 - u.R20) / u.tot20).values
        f = forecast(v, mrg, pct, V0, m0, A, B)
        if f is None: out.append((np.nan, np.nan, np.nan)); continue
        out.append((f[0], f[1], (v * mrg).sum() / v.sum()))
    return np.array(out)

def nll(par, rows, idx):
    A, B = np.exp(par); o = eval_panel([rows[i] for i in idx], A, B); M = np.array([rows[i]["Mf"] for i in idx])
    ok = ~np.isnan(o[:, 0]); z = (M[ok] - o[ok, 0]) / o[ok, 1]
    return float((0.5 * z ** 2 + np.log(o[ok, 1])).mean())

def fit_AB(rows, idx, x0=(np.log(1e-3), np.log(1e-3))):
    r = minimize(nll, x0, args=(rows, idx), method="Nelder-Mead", options=dict(xatol=2e-2, fatol=1e-5, maxiter=60))
    return np.exp(r.x)

def count_only_tau(s, resid, edges=(0, .1, .2, .3, .4, .5, .6, .7, .8, .9, 1.0001)):
    xs, ts = [], []
    for lo, hi in zip(edges[:-1], edges[1:]):
        k = (s >= lo) & (s < hi)
        if k.sum() >= 10: xs.append(s[k].mean()); ts.append(max(np.sqrt(np.mean(resid[k] ** 2)), SD_FLOOR))
    ts = np.minimum.accumulate(ts); return lambda x: np.interp(x, xs, ts)

def ll_of(p, win_D):
    q = np.where(win_D, p, 1 - p); return -np.log(np.clip(q, 1e-3, 1 - 1e-3))

def validate(seed=20261215):
    rng = np.random.default_rng(seed)
    races = build_units_2024(); rows = make_panel(races, rng)
    st = np.array([r["state"] for r in rows]); off = np.array([r["off"] for r in rows]); states = np.unique(st)
    fit_idx = np.where(off != "P")[0]  # fit on Senate and Governor only; President is the held-out check of the same machinery
    # state-grouped 8-fold out-of-sample forecasts on every pseudo snapshot
    res = np.full((len(rows), 5), np.nan)  # M_hat, sd, m_counted, tau_count, ...
    params = {}
    fold = {s: s for s in states}
    gid = {s: j % 8 for j, s in enumerate(rng.permutation(states))}  # 8 folds of states
    ing = np.array([gid[x] for x in st])
    for fo in range(8):
        s = fo
        tr = [i for i in fit_idx if ing[i] != fo]; te = np.where(ing == fo)[0]
        A, B = fit_AB(rows, tr); params[s] = (A, B)
        o = eval_panel([rows[i] for i in te], A, B); res[te, 0:3] = o
        s_arr = np.array([rows[i]["s"] for i in tr]); m_arr = eval_panel([rows[i] for i in tr], A, B)[:, 2]; M_arr = np.array([rows[i]["Mf"] for i in tr])
        tau = count_only_tau(s_arr, M_arr - m_arr); res[te, 3] = tau(np.array([rows[i]["s"] for i in te]))
    A_all, B_all = fit_AB(rows, fit_idx)
    Mf = np.array([r["Mf"] for r in rows]); s = np.array([r["s"] for r in rows]); frac = np.array([r["f"] for r in rows])
    ordr = np.array([r["order"] for r in rows]); win = Mf > 0
    pI = norm.cdf(res[:, 0] / res[:, 1]); pC = norm.cdf(res[:, 2] / res[:, 3])
    df = pd.DataFrame(dict(office=off, state=st, order=ordr, f=frac, s=s, final_margin=Mf, M_hat=res[:, 0], sd=res[:, 1], m_counted=res[:, 2], tau_count=res[:, 3], p_informed=pI, p_count=pC, win_D=win))
    df["ll_informed"] = ll_of(df.p_informed.values, df.win_D.values); df["ll_count"] = ll_of(df.p_count.values, df.win_D.values)
    df["br_informed"] = (np.where(win, df.p_informed, 1 - df.p_informed) - 1) ** 2; df["br_count"] = (np.where(win, df.p_count, 1 - df.p_count) - 1) ** 2
    df["z"] = (df.final_margin - df.M_hat) / df.sd; df["z_count"] = (df.final_margin - df.m_counted) / df.tau_count
    df.to_csv(f"{INF}/validation_2024_pseudo.csv", index=False)
    # reliability: predicted P(D) bins, observed D-win frequency
    def rel(p):
        b = pd.cut(p, [0, .05, .2, .4, .6, .8, .95, 1.0], include_lowest=True)
        return df.assign(b=b, p=p).groupby("b", observed=True).agg(n=("p", "size"), mean_p=("p", "mean"), freq_D=("win_D", "mean"))
    ri, rc = rel(df.p_informed), rel(df.p_count)
    ri["model"] = "informed"; rc["model"] = "count_only"; pd.concat([ri, rc]).to_csv(f"{INF}/validation_2024_reliability.csv")
    sub = df[df.office != "P"]; subp = df[df.office == "P"]
    def summ(d, nm):
        return dict(sample=nm, snapshots=len(d), races=d.groupby(["office", "state"]).ngroups, ll_count=d.ll_count.mean(), ll_informed=d.ll_informed.mean(), br_count=d.br_count.mean(), br_informed=d.br_informed.mean(),
                    z_sd_informed=d.z.std(), z_sd_count=d.z_count.std(), cover90_informed=float((d.z.abs() < 1.645).mean()), cover90_count=float((d.z_count.abs() < 1.645).mean()))
    S = pd.DataFrame([summ(sub, "Senate+Governor 2024 (fit folds state-grouped 8-fold)"), summ(subp, "President 2024 (held out of the fit)")] +
                     [summ(sub[sub.order == o], f"Sen+Gov, order {o}") for o in sorted(set(ordr))])
    S.to_csv(f"{INF}/validation_2024_summary.csv", index=False)
    json.dump(dict(A=A_all, B=B_all, fit="Gaussian MLE of the 2024 final margin on pseudo snapshots, Senate and Governor races", n_snap_fit=int(len(fit_idx)),
                   A_range_loso=[min(a for a, b in params.values()), max(a for a, b in params.values())], B_range_loso=[min(b for a, b in params.values()), max(b for a, b in params.values())]), open(f"{INF}/params_2024.json", "w"), indent=1)
    print(S.round(4).to_string()); print(ri.round(3)); print(rc.round(3)); print("A,B", A_all, B_all)

def load_params():
    p = json.load(open(f"{INF}/params_2024.json")); return p["A"], p["B"]

if __name__ == "__main__":
    os.makedirs(INF, exist_ok=True); validate()
