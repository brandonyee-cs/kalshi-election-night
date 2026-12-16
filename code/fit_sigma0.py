"""Fit sigma0 (sd of the final margin around the margin implied by the poll-close price) on 2024 only.
Model: final margin M ~ N(sigma0 * Phi^-1(p0), sigma0^2), p0 = Kalshi D-win price at poll close (midpoint when spread <= 0.06).
Inputs: Jacob's 2024 Kalshi candles (data/inputs/jacob_pilot) and NYT 2024 margins (data/inputs/shift_2020_24.csv). No 2026 outcome is read."""
import json, re, sys
import numpy as np, pandas as pd
from scipy.stats import norm
from scipy.optimize import minimize_scalar
sys.path.insert(0, "../data/inputs/jacob_pilot")
from en_common import close_et, ts_2024, NAME2CODE
code2slug = {v: k for k, v in NAME2CODE.items() if k.islower()}
K = json.load(open("../data/inputs/jacob_pilot/kalshi_2024.json"))
sh = pd.read_csv("../data/inputs/shift_2020_24.csv"); sh = sh[(sh.year == 2024) & (sh.office != "president")]
fin = sh.groupby("race_id").final_margin.first()
rows = []
for t, v in K.items():
    if not t.endswith("-D") or v["kind"] not in ("sen", "gov", "house"): continue
    ev = v["event"]
    m = re.match(r"^(?:SENATE|GOV|GOVPARTY|HOUSE)([A-Z]{2})(\d*)-24$", ev)
    if not m: continue
    st, dist = m.group(1), m.group(2)
    if st not in code2slug: continue
    off = {"sen": "senate", "gov": "governor", "house": "house"}[v["kind"]]
    rid = f"2024-{code2slug[st]}-{off}" + (f"-{dist}" if off == "house" and dist else "")
    if rid not in fin.index: continue
    close = ts_2024(close_et(st, int(dist) if dist else None)); p0 = None
    for ts, b, a, last, vol in v["rows"]:
        if ts > close: break
        if a - b <= 0.06: p0 = (a + b) / 2
    if p0 is None or not (0.02 <= p0 <= 0.98): continue
    rows.append((rid, off, p0, fin[rid], v["result"]))
D = pd.DataFrame(rows, columns=["race", "office", "p0", "M", "res"])
z = norm.ppf(D.p0.values); M = D.M.values
nll = lambda s: -(norm.logpdf(M, s * z, s)).sum()
r = minimize_scalar(nll, bounds=(0.01, 0.5), method="bounded"); s0 = r.x
rng = np.random.default_rng(1); bs = []
for _ in range(2000):
    i = rng.integers(0, len(D), len(D)); bs.append(minimize_scalar(lambda s: -(norm.logpdf(M[i], s * z[i], s)).sum(), bounds=(0.01, 0.5), method="bounded").x)
print(f"races {len(D)} (by office {D.office.value_counts().to_dict()}), sigma0 = {s0:.4f}, 95% bootstrap ({np.percentile(bs,2.5):.4f}, {np.percentile(bs,97.5):.4f})")
print("sign check: share of races where price>0.5 and final margin>0 or reverse:", float(((D.p0 > .5) == (D.M > 0)).mean().round(3)))
json.dump(dict(sigma0=s0, n=len(D), ci=[float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]), open("../data/inputs/sigma0_2024.json", "w"))
