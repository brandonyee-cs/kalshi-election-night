"""Coverage report only (no scoring, no price-vs-outcome comparison): snapshots and candles per race."""
import json, pandas as pd, numpy as np
from common import ROOT
from kalshi_prices import load_market, race_markets
S = pd.read_parquet(f"{ROOT}/data/derived/state_series.parquet"); rm = race_markets()
civ = json.load(open(f"{ROOT}/data/derived/civicapi_congress_gov_races.json"))
n = S.groupby("race_id").size()
rows = []
for rid, r in civ.items():
    rid = int(rid); m = rm.get(rid)
    mk = load_market(m["tD"]) if m else None
    rows.append(dict(race_id=rid, office=r["type"], state=r["province"], snaps=int(n.get(rid, 0)), has_market=m is not None,
                     winner=None if not m else ("D" if m["resD"] == "yes" else "R" if m["resR"] == "yes" else "other"),
                     candle_rows=0 if mk is None else len(mk)))
D = pd.DataFrame(rows); D.to_csv(f"{ROOT}/data/derived/coverage.csv", index=False)
print("races", len(D), "| with snapshots", (D.snaps > 0).sum(), "| snapshots median", int(D.snaps.median()), "min", D.snaps.min())
print("with Kalshi D/R market", D.has_market.sum(), "| with candles", (D.candle_rows > 0).sum(), "| scoreable (D or R winner, candles, >=2 snaps)", ((D.candle_rows > 0) & D.winner.isin(["D", "R"]) & (D.snaps >= 2)).sum())
print(D[D.has_market].winner.value_counts().to_dict()); print("candle rows per market median", int(D[D.candle_rows > 0].candle_rows.median()))
print("no snapshots:", D[D.snaps == 0].race_id.tolist()[:20])
