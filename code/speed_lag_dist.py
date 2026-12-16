"""A9a: empirical delay between NYT's greatest_updated_at and the first civicAPI snapshot showing the same statewide count, per count event in 2026 races.
Event = NYT update whose statewide D+R fraction is above the previous update's. Fraction = D+R over the source's value at the end of civicAPI's snapshot window
(NYT: its last update at or before civicAPI's last snapshot), so both clocks are normalized to the same moment. Delay = first civicAPI snapshot with fraction >= NYT fraction - 0.005
minus NYT time, in minutes; positive means civicAPI shows it later. Primary events: rise >= 1 percentage point. Variants: any rise; raw totals (civic D+R >= 0.995 of NYT D+R).
Writes data/derived/lag_distribution.csv (events) and lag_distribution_summary.csv."""
import numpy as np, pandas as pd
from common import ROOT
import speed_common as sc
N = sc.nyt_votes(); S = sc.civic_state(); P = sc.panel(); races = set(P.race_id.unique())
mid = set(P[(P.p0 >= .1) & (P.p0 <= .9)].race_id.unique())
rows = []
for rid, n in N.groupby("race_id"):
    s = S[S.race_id == rid]
    if rid not in races or len(s) < 2: continue
    n = n.sort_values("t").reset_index(drop=True); n["DR"] = n.D + n.R
    t1 = s.t.iloc[-1]; t0 = s.t.iloc[0]; nn = n[n.t <= t1]
    if len(nn) < 2 or nn.DR.max() <= 0 or s.DR.max() <= 0: continue
    cn = np.maximum.accumulate(nn.DR.values.astype(float)); fn = cn / cn[-1]
    cc = np.maximum.accumulate(s.DR.values.astype(float)); fc = cc / cc[-1]; ts = s.t.values
    off = sc.office_of(rid)
    for i in range(1, len(nn)):
        step = fn[i] - fn[i - 1]
        if step <= 0 or nn.t.iloc[i] < t0: continue
        j = np.argmax(fc >= fn[i] - 0.005) if (fc >= fn[i] - 0.005).any() else None
        jr = np.argmax(cc >= 0.995 * cn[i]) if (cc >= 0.995 * cn[i]).any() else None
        T = nn.t.iloc[i]
        d = (s.t.iloc[j] - T).total_seconds() / 60 if j is not None else np.nan
        dr = (s.t.iloc[jr] - T).total_seconds() / 60 if jr is not None else np.nan
        rows.append(dict(race_id=rid, state=sc.state_of([rid])[rid], office=off, nyt_time=T, civic_time=s.t.iloc[j] if j is not None else pd.NaT, nyt_fraction=fn[i], step_pp=100 * step,
                         delay_min=d, sign=("civic_later" if d > 0 else "civic_earlier" if d < 0 else "equal") if d == d else "none", delay_raw_min=dr, in_panel91=rid in mid))
E = pd.DataFrame(rows); E.to_csv(f"{ROOT}/data/derived/lag_distribution.csv", index=False)
q = [.05, .25, .5, .75, .9, .95, .99]
def summ(name, d, col="delay_min"):
    v = d[col].dropna(); r = dict(sample=name, events=len(v), share_civic_later=(v > 0).mean(), share_civic_earlier=(v < 0).mean(), share_over_10=(v > 10).mean(), share_over_30=(v > 30).mean(), mean=v.mean())
    r.update({f"p{int(x * 100)}": v.quantile(x) for x in q}); return r
prim = E[E.step_pp >= 1]; out = [summ("primary (rise >= 1pp), all offices", prim)]
for o in ["H", "S", "G"]: out.append(summ(f"primary, office {o}", prim[prim.office == o]))
out.append(summ("primary, 91 priced races", prim[prim.in_panel91]))
out.append(summ("exploratory (not in A9a): primary events with NYT time before 2026-11-04 12:00 UTC", prim[prim.nyt_time < pd.Timestamp("2026-11-04 12:00", tz="UTC")]))
out.append(summ("variant: any rise", E)); out.append(summ("variant: raw totals (civic >= 0.995 NYT), rise >= 1pp", prim, "delay_raw_min"))
out.append(summ("primary, positive part only (civic later)", prim[prim.delay_min > 0]))
pos = prim.delay_min.clip(lower=0); out.append(summ("primary, floored at 0 (lag used in A9b)", pd.DataFrame(dict(delay_min=pos))))
O = pd.DataFrame(out); O.to_csv(f"{ROOT}/data/derived/lag_distribution_summary.csv", index=False); pd.set_option("display.width", 250); print(O.round(2).to_string(index=False))
print(E.groupby("sign").size(), len(E), prim.race_id.nunique())
