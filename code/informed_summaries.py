"""Amendment A16: labelled calibration summary and parameter summary for the informed benchmark, read from files the run wrote (nothing typed).
Reads data/derived/scoring_informed_civicapi/{calibration_informed_rows.csv, loso_countonly_params.json, loso_params.json, loso_params_x.json, loso_params_matched.json}.
Writes data/derived/summaries/{informed_calibration_summary.csv, informed_calibration_refit.csv, informed_params_summary.csv}."""
import json, numpy as np, pandas as pd
from common import ROOT
S = f"{ROOT}/data/derived/scoring_informed_civicapi"; O = f"{ROOT}/data/derived/summaries"
c = pd.read_csv(f"{S}/calibration_informed_rows.csv")
def fit(v):
    if "redrawn_excluded" in v or "_x_" in v: return "LOSO after redrawn-state exclusion"
    if "restricted_target" in v: return "LOSO restricted target (before exclusion)"
    if "in_sample" in v: return "in-sample 2026 refit"
    if v.startswith("primary_2024_fit") or v.endswith("informed_primary"): return "2024 fit"
    if "loso" in v and "count_only" not in v: return "LOSO before redrawn-state exclusion"
    return "comparator on the same rows"
c.insert(0, "fit", c.variant.map(fit)); c.to_csv(f"{O}/informed_calibration_summary.csv", index=False)
c[c.fit == "LOSO after redrawn-state exclusion"].to_csv(f"{O}/informed_calibration_refit.csv", index=False)
rows = []
cp = json.load(open(f"{S}/loso_countonly_params.json")); sg = np.array([v["sigma0"] for v in cp.values()]); kk = np.array([v["k"] for v in cp.values()])
rows.append(dict(item="count-only LOSO (sigma0, k) per held-out state", states=len(cp), sigma0_min=sg.min(), sigma0_max=sg.max(), states_at_sigma0_grid_floor_0_02=int(np.isclose(sg, 0.02).sum()), k_values=";".join(f"{x}:{int((kk == x).sum())}" for x in sorted(set(kk)))))
for nm, f in [("margin likelihood, all informed rows (loso_params.json)", "loso_params.json"), ("margin likelihood, redrawn House excluded (loso_params_x.json)", "loso_params_x.json"), ("matched: race log loss, priced informed_ok races (loso_params_matched.json)", "loso_params_matched.json")]:
    p = json.load(open(f"{S}/{f}")); A = np.array([v["A"] for v in p.values()]); B = np.array([v["B"] for v in p.values()])
    rows.append(dict(item=f"county-aware (A, B) {nm}", states=len(p), A_median=np.median(A), A_min=A.min(), A_max=A.max(), B_median=np.median(B), states_with_B_below_1e_6=int((B < 1e-6).sum())))
pd.DataFrame(rows).to_csv(f"{O}/informed_params_summary.csv", index=False)
print(pd.read_csv(f"{O}/informed_params_summary.csv").to_string()); print(pd.read_csv(f"{O}/informed_calibration_refit.csv").round(4).to_string())
