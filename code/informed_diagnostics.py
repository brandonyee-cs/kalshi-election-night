"""2026 calibration diagnostics of the informed benchmark (descriptive only; nothing here feeds Table 2). Reads scoring_informed_civicapi/snapshots.csv."""
import numpy as np, pandas as pd
from common import ROOT
n = pd.read_csv(f"{ROOT}/data/derived/scoring_informed_civicapi/snapshots.csv"); x = n[n.inf_row].copy(); x["winD"] = x.win == "D"
rows = []
for k in ["bench", "inf", "inf_t26"]:
    p = x[f"p_{k}"]; b = pd.cut(p, [0, .05, .2, .4, .6, .8, .95, 1.0], include_lowest=True)
    r = x.assign(b=b, p=p).groupby("b", observed=True).agg(n=("p", "size"), mean_p=("p", "mean"), freq_D=("winD", "mean")).reset_index(); r["model"] = k; rows.append(r)
pd.concat(rows).to_csv(f"{ROOT}/data/derived/informed/reliability_2026_diagnostic.csv", index=False)
print(pd.concat(rows).round(3).to_string())
print("rows with informed forecast:", len(x), "of", len(n))
print(x[["ll_bench", "ll_inf", "ll_inf_t26", "ll_mkt", "br_bench", "br_inf", "br_inf_t26", "br_mkt"]].mean().round(4))
z = (x.last_margin - x.M_hat) / x.sd_hat; print("z sd primary", round(z.std(), 2), "90% coverage", round((z.abs() < 1.645).mean(), 3))
