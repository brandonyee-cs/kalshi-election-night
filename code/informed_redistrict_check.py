"""Amendment A10.3 data cross-check: for every House race with a 2024 file, compare the 2024 district's county set and votes with civicAPI's 2026 region set. Writes data/derived/informed/redistrict_check.csv."""
import pandas as pd, numpy as np
ROOT='.'
rm=pd.read_csv(f'{ROOT}/data/derived/scoring_informed_civicapi/race_match.csv'); rm=rm[rm.office=='H']
PR=pd.read_parquet(f'{ROOT}/data/derived/informed/nyt24_county.parquet'); CS=pd.read_parquet(f'{ROOT}/data/derived/county_series.parquet')
last=CS.sort_values('t').groupby(['race_id','county']).tail(1)
out=[]
for _,r in rm.iterrows():
    d=PR[(PR.office=='H')&(PR.postal==r.state)&(PR.district==str(int(r.district)) if str(r.district).replace('.0','').isdigit() else '1')]
    if d.empty: out.append(dict(race_id=r.race_id,state=r.state,district=r.district,has2024=False)); continue
    c=last[last.race_id==r.race_id].copy(); c['v']=c.D+c.R+c.O
    town=(d.level=='township').any() and c.fips.isna().all()
    if town: out.append(dict(race_id=r.race_id,state=r.state,district=r.district,has2024=True,note='town mode')); continue
    f24=set(d.fips.dropna()); f26=set(c.fips.dropna()); sh=f24&f26
    v24=d.tot.sum(); v24s=d[d.fips.isin(sh)].tot.sum(); v26=c.v.sum(); v26s=c[c.fips.isin(sh)].v.sum()
    done=c[(c.pct_reporting>=99)&c.fips.isin(sh)].merge(d[['fips','tot']],on='fips'); 
    rr=(done.v/done.tot) if len(done) else pd.Series(dtype=float)
    out.append(dict(race_id=r.race_id,state=r.state,district=r.district,has2024=True,n24=len(f24),n26=len(f26),shared=len(sh),jaccard=len(sh)/max(len(f24|f26),1),v24_share_in_shared=v24s/v24,v26_share_in_shared=v26s/max(v26,1),turnout_ratio_total=v26s/v24s if v24s else np.nan,ratio_done_min=rr.min() if len(rr) else np.nan,ratio_done_max=rr.max() if len(rr) else np.nan,ok=r.ok,why=r.why))
o=pd.DataFrame(out); o.to_csv(f'{ROOT}/data/derived/informed/redistrict_check.csv',index=False)
o['mismatch']=(o.jaccard<0.95)|(o.v24_share_in_shared<0.95)|(o.v26_share_in_shared<0.95)
g=o[o.has2024==True].groupby('state').agg(n=('race_id','size'),mism=('mismatch','sum'),jmin=('jaccard','min'),v24min=('v24_share_in_shared','min'),v26min=('v26_share_in_shared','min'),ratio_med=('turnout_ratio_total','median'),ok=('ok','sum'))
print(g.round(2).to_string())
