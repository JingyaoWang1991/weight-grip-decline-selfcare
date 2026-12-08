"""Shared-person whole-procedure bootstrap of overall, five tasks and ADL burden."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1';os.environ['MKL_NUM_THREADS']='1'
from pathlib import Path
import sys,json,time,argparse,hashlib,datetime,traceback
from concurrent.futures import ProcessPoolExecutor,as_completed
import numpy as np
import pandas as pd
from scipy.stats import chi2
ROOT=Path(__file__).resolve().parents[1];OLD=ROOT.parent/'v3_clinical_rebuild';EXT=OLD/'09_item_ADL_exploration';OUT=ROOT/'02_analysis'
sys.path.insert(0,str(EXT));sys.path.insert(0,str(OLD/'06_results'))
from item_models import ITEMS,PRIORITY,item_pmm,multiplicity
from model_core import Multinomial,association_encoder,prepare_design,response_weights,target_weights
from bootstrap_primary_pipeline import condition_number
BASE=None
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def initialize(p):
    global BASE
    BASE=pd.read_parquet(p);assert BASE.person_key.is_unique
def fit_point(d,encoder,K,weight_cache):
    X=encoder.transform(prepare_design(d));ok=d.state.notna().to_numpy()
    resp=d.copy()
    if K==4:resp['state']=np.where(d.state.eq(3),2,np.where(d.state.notna(),0,np.nan))
    key=hashlib.sha256(np.column_stack((resp.state.notna(),resp.state.eq(2))).tobytes()).hexdigest()
    if key not in weight_cache:weight_cache[key]=response_weights(resp)
    w,reports=weight_cache[key]
    fit=Multinomial(1e-6).fit(X[ok],d.loc[ok,'state'].astype(int),weights=w[ok],K=K,covariance=False)
    cond=condition_number(fit,X[ok],w[ok]);fallback=False
    if not fit.converged or np.max(np.abs(fit.coef))>20 or cond>1e14:
        fit=Multinomial(.5).fit(X[ok],d.loc[ok,'state'].astype(int),weights=w[ok],K=K,covariance=False);cond=condition_number(fit,X[ok],w[ok]);fallback=True
    if not fit.converged or not np.isfinite(fit.coef).all() or cond>1e14:raise RuntimeError('Non-estimable bootstrap model after declared fallback')
    return fit,dict(observed=int(ok.sum()),converged=fit.converged,fallback=fallback,condition=cond,max_gradient=fit.max_gradient,response_models=len(reports))
def point_contrasts(d,fit,enc,outcome):
    needed=list(dict.fromkeys(enc.numeric+list(enc.categorical)+['cohort','education','group','srh_good1']))
    d=d[[c for c in needed if c in d]].copy();cache={};rows=[]
    endpoints={'adverse':tuple(range(1,fit.K)),'death':(fit.K-1,)}
    endpoints.update({'one':(1,),'multiple':(2,),'adl':(1,2)} if outcome=='burden' else {'adl':(1,)})
    for name,target,g1,g0 in PRIORITY:
        dd=d if target=='overall' else d[d.srh_good1.eq(1)]
        tw=target_weights(dd)
        for group in [g1,g0]:
            key=(target,group)
            if key not in cache:
                cf=dd.copy();cf['group']=group;P=fit.predict(enc.transform(prepare_design(cf)));cache[key]=np.average(P,axis=0,weights=tw)
        a=cache[target,g1];b=cache[target,g0]
        for ep,states in endpoints.items():
            ra=float(a[list(states)].sum());rb=float(b[list(states)].sum())
            rows.append(dict(outcome=outcome,contrast=name,target=target,endpoint=ep,risk_a=ra,risk_b=rb,rd=ra-rb,log_rr=float(np.log(ra/rb))))
    return rows
def replicate(task):
    number,sample_seed,mi_seed=task;t=time.perf_counter()
    try:
        rng=np.random.default_rng(sample_seed);idx=[]
        for _,ix in BASE.groupby('cohort',sort=True).indices.items():idx.extend(rng.choice(ix,len(ix),replace=True))
        d=BASE.iloc[idx].reset_index(drop=True).copy()
        # Three corrected PMM draws per resample; primary analysis continues to use20.
        ds,mdiag=item_pmm(d,m=3,burn=5,thin=2,seed=mi_seed)
        encoder=association_encoder(ds[0]);rows=[];diags=[]
        for m,base in enumerate(ds,1):
            weights={}
            for outcome in ['overall']+ITEMS+['burden']:
                z=base.copy();z['state']=base.overall_state_strict if outcome=='overall' else base['burden_state' if outcome=='burden' else 'state_'+outcome]
                fit,diag=fit_point(z,encoder,4 if outcome=='burden' else 3,weights)
                rows.extend([dict(imputation=m,**a) for a in point_contrasts(z,fit,encoder,outcome)])
                diags.append(dict(outcome=outcome,imputation=m,**diag))
        q=pd.DataFrame(rows);pooled=q.groupby(['outcome','contrast','target','endpoint'],sort=False)[['risk_a','risk_b','rd','log_rr']].mean().reset_index()
        pooled['rr']=np.exp(pooled.log_rr)
        return dict(replicate=number,success=True,sampling_seed=sample_seed,imputation_seed=mi_seed,elapsed_seconds=time.perf_counter()-t,contrasts=pooled.to_dict('records'),fits=diags,imputation_diagnostics=mdiag)
    except Exception as exc:return dict(replicate=number,success=False,error=str(exc),traceback=traceback.format_exc(),elapsed_seconds=time.perf_counter()-t)
def summarize(folder,pilot):
    records=[json.loads(p.read_text()) for p in sorted(folder.glob('replicate_*.json'))];good=[r for r in records if r['success']]
    rows=pd.DataFrame([dict(replicate=r['replicate'],**z) for r in good for z in r['contrasts']]);rows.to_csv(folder/'replicate_contrasts.csv',index=False)
    summary=[]
    for key,z in rows.groupby(['outcome','contrast','target','endpoint']):
        summary.append(dict(zip(['outcome','contrast','target','endpoint'],key))|dict(B=len(z),mean_rd=z.rd.mean(),sd_rd=z.rd.std(),lower_rd=z.rd.quantile(.025) if not pilot else None,upper_rd=z.rd.quantile(.975) if not pilot else None,mean_log_rr=z.log_rr.mean(),lower_rr=np.exp(z.log_rr.quantile(.025)) if not pilot else None,upper_rr=np.exp(z.log_rr.quantile(.975)) if not pilot else None))
    pd.DataFrame(summary).to_csv(folder/'bootstrap_intervals.csv',index=False)
    if not pilot and len(good)>=50:
        original=pd.read_csv(EXT/'04_results/primary_contrasts.csv');prof=[];detail={};C=np.column_stack((np.eye(4),-np.ones(4)))
        for label,_,_,_ in PRIORITY:
            z=rows[rows.outcome.isin(ITEMS)&rows.contrast.eq(label)&rows.endpoint.eq('adl')].pivot(index='replicate',columns='outcome',values='rd').loc[:,ITEMS]
            V=np.cov(z.to_numpy(),rowvar=False,ddof=1)
            theta=original[original.contrast.eq(label)&original.endpoint.eq('item_difficulty')].set_index('item').loc[ITEMS,'rd_estimate'].to_numpy()
            est=C@theta;vc=C@V@C.T;rank=np.linalg.matrix_rank(vc);stat=float(est@np.linalg.pinv(vc,hermitian=True)@est)
            prof.append(dict(contrast=label,B=len(z),df=rank,chi_square=stat,p=float(chi2.sf(stat,rank)),method='Original MI20 RD vector; full-procedure bootstrap covariance; approximate Wald chi-square sensitivity'))
            detail[label]=dict(items=ITEMS,covariance=V.tolist(),estimate=theta.tolist())
        prof=pd.DataFrame(prof);prof['Holm3_p']=multiplicity(prof.p,'Holm');prof.to_csv(folder/'bootstrap_profile_sensitivity.csv',index=False)
        (folder/'bootstrap_profile_covariance.json').write_text(json.dumps(detail,indent=2),encoding='utf-8')
    record=dict(B_requested=len(records),B_success=len(good),B_failed=len(records)-len(good),outcome_fits=sum(len(r.get('fits',[])) for r in good),fallback=sum(z['fallback'] for r in good for z in r.get('fits',[])),median_seconds=np.median([r['elapsed_seconds'] for r in records]),pilot=pilot,imputations_per_bootstrap=3)
    (folder/'summary.json').write_text(json.dumps(record,indent=2),encoding='utf-8');print(record,flush=True)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--replicates',type=int,default=200);ap.add_argument('--workers',type=int,default=2);ap.add_argument('--pilot',action='store_true');a=ap.parse_args()
    folder=OUT/'joint_bootstrap'/('pilot' if a.pilot else 'full');folder.mkdir(parents=True,exist_ok=True)
    input=OUT/'bootstrap_raw.parquet';started=datetime.datetime.now(datetime.timezone.utc).isoformat();tic=time.perf_counter()
    seeds=np.random.SeedSequence(2026110781).spawn(a.replicates);tasks=[]
    for i,ss in enumerate(seeds,1):
        x=ss.generate_state(2);tasks.append((i,int(x[0]),int(x[1])))
    pd.DataFrame(tasks,columns=['replicate','sampling_seed','imputation_seed']).to_csv(folder/'seeds.csv',index=False)
    pending=[t for t in tasks if not (folder/f'replicate_{t[0]:04d}.json').exists()]
    with ProcessPoolExecutor(max_workers=a.workers,initializer=initialize,initargs=(str(input),)) as executor:
        for future in as_completed([executor.submit(replicate,t) for t in pending]):
            r=future.result();(folder/f'replicate_{r["replicate"]:04d}.json').write_text(json.dumps(r,indent=2),encoding='utf-8')
            print('bootstrap',r['replicate'],r['success'],round(r['elapsed_seconds'],1),flush=True)
    summarize(folder,a.pilot)
    (folder/'run_manifest.json').write_text(json.dumps(dict(started_utc=started,finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),wall_seconds=time.perf_counter()-tic,input_sha256=sha(input),script_sha256=sha(__file__),helper_sha256=sha(EXT/'item_models.py'),B_requested=a.replicates,workers=a.workers),indent=2),encoding='utf-8')
if __name__=='__main__':main()
