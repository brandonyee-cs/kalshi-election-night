"""Assemble the pre-registered Table 1 (rows 1 to 7 in PREREG.md order) from the primary run and the 2026-tuned run (row 4); all-spreads run reported beside it."""
import pandas as pd
from common import ROOT
P = pd.read_csv(f"{ROOT}/data/derived/scoring_civicapi/table1.csv"); Tn = pd.read_csv(f"{ROOT}/data/derived/scoring_civicapi_tuned2026/table1.csv"); A = pd.read_csv(f"{ROOT}/data/derived/scoring_civicapi_allspreads/table1.csv")
T = pd.concat([P.iloc[[0, 1, 2]], Tn.iloc[[0]].assign(sample="Same, benchmark uncertainty tuned on 2026 outcomes"), P.iloc[[3, 4, 5, 6, 7]]]).reset_index(drop=True)
T.insert(0, "row", ["1", "2", "3", "4", "5", "6", "7", "extra", "fresh"]); T.to_csv(f"{ROOT}/data/derived/table1_civicapi.csv", index=False)
A.to_csv(f"{ROOT}/data/derived/table1_civicapi_allspreads.csv", index=False)
print(T.round(3).to_string())
