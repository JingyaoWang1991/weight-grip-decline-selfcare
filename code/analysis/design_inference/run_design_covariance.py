"""Conditional design/household covariance sensitivity; frozen mean models and MI.

No source database access. Read private audited identifiers; publish aggregate
results only. Every eligible person remains in the empirical target.
"""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
os.environ['MKL_NUM_THREADS']='1'
from pathlib import Path
import sys,json,hashlib,datetime,argparse,copy
import numpy as np
import pandas as pd
from scipy.stats import t,norm

OUT=Path(__file__).resolve().parent
PROJECT=OUT.parents[2]
OLD=PROJECT/'v3_clinical_rebuild'
EXT=OLD/'09_item_ADL_exploration'
V4=PROJECT/'v4_clinical_manuscript'
sys.path.insert(0,str(EXT));sys.path.insert(0,str(OLD/'06_results'))
from item_models import ITEMS,PRIORITY,fit_item,summarize_fit,multiplicity
from model_core import association_encoder,prepare_design

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def score_bread(fit,X,y,w):
    """Sum-likelihood Hessian/score, identical to the frozen mean model."""
    p=X.shape[1];q=fit.K-1;P=fit.predict(X);Y=np.eye(fit.K)[np.asarray(y,int)]
    H=np.zeros((p*q,p*q))
    for j in range(q):
        for k in range(q):
            H[j*p:(j+1)*p,k*p:(k+1)*p]=X.T@((w*P[:,j+1]*((j==k)-P[:,k+1]))[:,None]*X)
    H+=np.diag((fit.ridge*fit.pen).ravel(order='F'))
    bread=np.linalg.pinv(H,hermitian=True,rcond=1e-10)
    scores=np.hstack([X*(w*(Y[:,j+1]-P[:,j+1]))[:,None] for j in range(q)])
    return scores,bread

def cluster_meat(scores,groups,k):
    """CR1 with G/(G-1)*(n-1)/(n-k), k=score parameter-vector length.

    Original person covariance retains its legacy per-logit HC1 separately.
    """
    groups=pd.Series(groups)
    if groups.isna().any():raise ValueError('Unlinked cluster identifier')
    codes,levels=pd.factorize(groups,sort=True);G=len(levels);n=len(scores)
    if G<2 or n<=k:raise ValueError('Insufficient independent clusters/records')
    sums=np.zeros((G,scores.shape[1]));np.add.at(sums,codes,scores)
    factor=G/(G-1)*(n-1)/(n-k)
    return sums.T@sums*factor,{'cluster_count':G,'stratum_count':0,'complete_df':G-1,
                              'finite_factor':factor,'singleton_strata':0,'score_rows':n,
                              'finite_correction_parameter_count':k}

def stratified_psu_meat(scores,strata,psus):
    """Ultimate-cluster Taylor covariance, centered separately within strata."""
    d=pd.DataFrame({'stratum':np.asarray(strata),'psu':np.asarray(psus)})
    if d.isna().any().any():raise ValueError('Missing stratum/PSU identifiers')
    meat=np.zeros((scores.shape[1],scores.shape[1]));G=0;H=0;sizes=[]
    for _,ix in d.groupby('stratum',sort=True).indices.items():
        c,lev=pd.factorize(d.iloc[ix].psu,sort=True);m=len(lev)
        if m<2:raise ValueError('Singleton stratum: stratified covariance not identified')
        sums=np.zeros((m,scores.shape[1]));np.add.at(sums,c,scores[ix])
        centered=sums-sums.mean(axis=0)
        meat+=m/(m-1)*(centered.T@centered)
        G+=m;H+=1;sizes.append(m)
    return meat,{'cluster_count':G,'stratum_count':H,'complete_df':G-H,'finite_factor':None,
                 'singleton_strata':0,'score_rows':len(scores),'psus_per_stratum_min':min(sizes),
                 'psus_per_stratum_max':max(sizes)}

def covariance_variants(fit,X,y,w,identifiers,source):
    scores,bread=score_bread(fit,X,y,w);n,p=X.shape
    person=bread@(scores.T@scores)@bread*(n/(n-p))
    original_error=float(np.max(np.abs(person-fit.cov)))
    assert original_error<1e-9,original_error
    out={'person_original':(fit.cov.copy(),{'cluster_count':n,'stratum_count':0,'complete_df':np.inf,
        'finite_factor':n/(n-p),'singleton_strata':0,'score_rows':n})}
    k=scores.shape[1]
    meat,diag=cluster_meat(scores,identifiers.household_key,k)
    out['household_CR1']=(bread@meat@bread,diag)
    if source=='HRS':
        meat,diag=stratified_psu_meat(scores,identifiers.stratum_key,identifiers.psu_key)
        out['HRS_stratified_SECU']=(bread@meat@bread,diag)
    elif source=='CHARLS':
        meat,diag=cluster_meat(scores,identifiers.psu_key,k)
        out['CHARLS_community_CR1']=(bread@meat@bread,diag)
    for cov,diag in out.values():
        cov[:]=(cov+cov.T)/2
        if np.linalg.eigvalsh(cov).min() < -1e-7:raise ValueError('Covariance not positive semidefinite')
    return out,original_error

def pool_scalar(values,variances,df_complete=np.inf):
    """Rubin total variance, Barnard-Rubin finite-complete-data df sensitivity."""
    q=np.asarray(values,float);u=np.asarray(variances,float);m=len(q)
    estimate=float(q.mean());within=float(u.mean());between=float(q.var(ddof=1)) if m>1 else 0.
    total=within+(1+1/m)*between;se=float(np.sqrt(max(total,0)))
    lam=(1+1/m)*between/total if total>0 else 0.
    old_df=(m-1)/(lam*lam) if m>1 and lam>1e-15 else np.inf
    if np.isfinite(df_complete):
        observed_df=(df_complete+1)/(df_complete+3)*df_complete*(1-lam)
        df=1/(1/old_df+1/observed_df) if observed_df>0 else 0.
    else:df=old_df
    critical=t.ppf(.975,df);z=estimate/max(se,1e-15)
    return {'estimate':estimate,'se':se,'lower':float(estimate-critical*se),'upper':float(estimate+critical*se),
            'p':float(2*t.sf(abs(z),df)),'df':float(df),'df_rubin':float(old_df),
            'df_complete':float(df_complete),'within_variance':within,'between_variance':between,
            'total_variance':total,'lambda':float(lam),'m':m,'normal_reference_p':float(2*norm.sf(abs(z)))}

def validate_primitives():
    x=np.array([[1.,2.],[2.,-1.],[-1.,-2.],[-2.,1.]])
    m,diag=cluster_meat(x,['a','b','c','d'],1)
    assert np.allclose(m,x.T@x*4/3)
    m,_=cluster_meat(x,['a','b','c','d'],2)
    assert np.allclose(m,x.T@x*4/2)
    x=np.array([[1.],[1.],[-1.],[-1.]])
    m,_=cluster_meat(x,['a','a','b','b'],1);assert np.allclose(m,[[16.]])
    m,diag=stratified_psu_meat(np.array([[1.],[3.],[2.],[6.]]),['a','a','b','b'],['1','2','1','2'])
    assert np.allclose(m,[[20.]]) and diag['complete_df']==2
    try:stratified_psu_meat(x,['a']*4,['1']*4)
    except ValueError:pass
    else:raise AssertionError('Singleton not rejected')
    result=pool_scalar([1.]*20,[.04]*20,56)
    assert abs(result['df']-56*57/59)<1e-10 and abs(result['se']-.2)<1e-12
    from model_core import rubin
    values=np.linspace(.1,.2,20);vars=np.linspace(.002,.003,20)
    a=pool_scalar(values,vars);b=rubin(values,vars)
    for key in ['estimate','se','lower','upper','p','df']:assert np.isclose(a[key],b[key],rtol=1e-10,atol=1e-12)
    return {'unique_clusters_CR1_with_declared_parameter_count':True,'manual_household_meat':True,
        'manual_stratum_centered_meat':True,'singleton_rejected':True,'finite_df_formula':True,
        'infinite_complete_df_reproduces_original_Rubin':True}

def pool_records(records):
    df=pd.DataFrame(records);pooled=[]
    keys=['source','outcome','model_scope','variance_method','contrast','target','endpoint']
    for key,z in df.groupby(keys,sort=False):
        assert z.imputation.nunique()==20 and len(z)==20
        assert z.complete_df.nunique(dropna=False)==1
        rd=pool_scalar(z.rd,z.rd_variance,float(z.complete_df.iloc[0]))
        rr=pool_scalar(z.log_rr,z.log_rr_variance,float(z.complete_df.iloc[0]))
        row=dict(zip(keys,key))|{f'rd_{k}':v for k,v in rd.items()}
        row.update(risk_a=float(z.risk_a.mean()),risk_b=float(z.risk_b.mean()),
            rr=float(np.exp(rr['estimate'])),rr_lower=float(np.exp(rr['lower'])),rr_upper=float(np.exp(rr['upper'])),
            cluster_count=int(z.cluster_count.iloc[0]),stratum_count=int(z.stratum_count.iloc[0]),
            eligible_n=int(z.eligible_n.iloc[0]),observed_n=int(z.observed_n.iloc[0]))
        pooled.append(row)
    out=pd.DataFrame(pooled)
    for col in ['Holm3_p','BH15_q','Holm15_p']:out[col]=np.nan
    for _,z in out[out.outcome.eq('overall')&out.endpoint.eq('adverse')].groupby(['source','variance_method']):
        assert len(z)==3;out.loc[z.index,'Holm3_p']=multiplicity(z.rd_p,'Holm')
    for _,z in out[out.outcome.isin(ITEMS)&out.endpoint.eq('adl')].groupby(['source','variance_method']):
        assert len(z)==15;out.loc[z.index,'BH15_q']=multiplicity(z.rd_p,'BH');out.loc[z.index,'Holm15_p']=multiplicity(z.rd_p,'Holm')
    ref=out[out.variance_method.eq('person_original')].set_index(['source','outcome','contrast','endpoint'])
    out['se_ratio_vs_person']=[r.rd_se/ref.loc[(r.source,r.outcome,r.contrast,r.endpoint),'rd_se'] for r in out.itertuples()]
    return out

def point_check(frame):
    sources=pd.read_csv(V4/'02_analysis/sources_contrasts.csv')
    main=pd.read_csv(V4/'02_analysis/main_contrasts.csv')
    source_items=pd.read_csv(EXT/'04_results/sources_contrasts.csv')
    main_items=pd.read_csv(EXT/'04_results/primary_contrasts.csv')
    checks=[]
    for r in frame[frame.variance_method.eq('person_original')].itertuples():
        source='primary' if r.source=='Pooled' else r.source
        if r.outcome=='overall':
            f=main if r.source=='Pooled' else sources
            z=f[f.analysis.eq(source)&f.contrast.eq(r.contrast)&f.endpoint.eq(r.endpoint)]
        else:
            f=main_items if r.source=='Pooled' else source_items
            ep={'adl':'any_difficulty' if r.outcome=='burden' else 'item_difficulty'}.get(r.endpoint,r.endpoint)
            z=f[f.analysis.eq(source)&f.item.eq(r.outcome)&f.contrast.eq(r.contrast)&f.endpoint.eq(ep)]
        assert len(z)==1,(r.source,r.outcome,r.contrast,r.endpoint)
        z=z.iloc[0]
        checks.append({'source':r.source,'outcome':r.outcome,'contrast':r.contrast,'endpoint':r.endpoint,
            'point_error':abs(r.rd_estimate-z.rd_estimate),'se_error':abs(r.rd_se-z.rd_se),
            'lower_error':abs(r.rd_lower-z.rd_lower),'upper_error':abs(r.rd_upper-z.rd_upper)})
    checks=pd.DataFrame(checks)
    checks.to_csv(OUT/'original_result_reproduction.csv',index=False)
    assert checks[['point_error','se_error','lower_error','upper_error']].max().max()<1e-7,checks.max(numeric_only=True)
    return checks.max(numeric_only=True).to_dict()

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--scope',choices=['all','sources','pooled'],default='all');ap.add_argument('--validate-only',action='store_true');args=ap.parse_args()
    tests=validate_primitives();(OUT/'covariance_primitive_validation.json').write_text(json.dumps(tests,indent=2),encoding='utf-8')
    if args.validate_only:print(tests);return
    inputs=sorted((EXT/'03_data/imputed').glob('primary_items_mi_*.parquet'));assert len(inputs)==20
    links=pd.read_parquet(OUT/'private/primary_design_links.parquet').set_index('person_key');assert len(links)==19310
    signature={'script_sha256':sha(__file__),'link_sha256':sha(OUT/'private/primary_design_links.parquet'),
               'item_models_sha256':sha(EXT/'item_models.py'),'model_core_sha256':sha(OLD/'06_results/model_core.py')}
    scopes=['CHARLS','HRS','ELSA','Pooled'] if args.scope=='all' else (['Pooled'] if args.scope=='pooled' else ['CHARLS','HRS','ELSA'])
    records=[];diagnostics=[];encoders={};start=datetime.datetime.now(datetime.timezone.utc).isoformat()
    checkpoint=OUT/'private/imputation_checkpoints';checkpoint.mkdir(exist_ok=True)
    for source in scopes:
        # Reuse the first-imputation encoder even when resuming later checkpoints.
        encoder_base=pd.read_parquet(inputs[0])
        if source!='Pooled':encoder_base=encoder_base[encoder_base.cohort.eq(source)]
        encoder_base=encoder_base.reset_index(drop=True)
        for interaction in [False,True]:
            encoders[(source,interaction)]=association_encoder(encoder_base,interaction=interaction)
        for mi,path in enumerate(inputs,1):
            save=checkpoint/f'{source}_mi{mi:02d}.json'
            checkpoint_signature=signature|{'input_sha256':sha(path)}
            if save.exists():
                existing=json.loads(save.read_text())
                assert existing.get('execution_signature')==checkpoint_signature, 'Checkpoint provenance mismatch; refuse to mix implementations'
                records.extend(existing['contrasts']);diagnostics.extend(existing['diagnostics']);continue
            d0=pd.read_parquet(path)
            if source!='Pooled':d0=d0[d0.cohort.eq(source)]
            d0=d0.reset_index(drop=True);ids=links.loc[d0.person_key].reset_index(drop=True)
            assert ids.person_key.tolist()==d0.person_key.tolist() if 'person_key' in ids else len(ids)==len(d0)
            outcomes=['overall']+ITEMS+(['burden'] if source=='Pooled' else [])
            local=[];localdiag=[]
            for outcome in outcomes:
                interaction=(source=='Pooled' or outcome=='overall')
                key=(source,interaction)
                if key not in encoders:encoders[key]=association_encoder(d0,interaction=interaction)
                enc=encoders[key];d=d0.copy()
                d['state']=d.overall_state_strict if outcome=='overall' else d['burden_state' if outcome=='burden' else 'state_'+outcome]
                fit,_,X,w,ok,response,diag=fit_item(d,enc,interaction=interaction,burden=outcome=='burden')
                variants,error=covariance_variants(fit,X[ok],d.loc[ok,'state'].astype(int),w[ok],ids.loc[ok].reset_index(drop=True),source)
                coef_before=fit.coef.copy()
                for method,(cov,design) in variants.items():
                    fit.cov=cov
                    _,con,_=summarize_fit(d,fit,enc,burden=outcome=='burden',details=False)
                    for r in con:
                        if not r['contrast'].startswith('P'):continue
                        ep={'item_difficulty':'adl','any_difficulty':'adl'}.get(r['endpoint'],r['endpoint'])
                        if ep not in ['adl','death','adverse','one','multiple']:continue
                        r['endpoint']=ep
                        local.append({'source':source,'outcome':outcome,'model_scope':'full12cells' if interaction else 'additive_SRH',
                            'variance_method':method,'imputation':mi,'eligible_n':len(d),'observed_n':int(ok.sum()),
                            **design,**r})
                    localdiag.append({'source':source,'outcome':outcome,'imputation':mi,'variance_method':method,
                        **diag,**design,'person_covariance_reconstruction_max_error':error})
                assert np.array_equal(coef_before,fit.coef)
            save.write_text(json.dumps({'execution_signature':checkpoint_signature,'contrasts':local,'diagnostics':localdiag},indent=2),encoding='utf-8')
            records.extend(local);diagnostics.extend(localdiag)
            print(source,mi,'models',len(outcomes),'covariance_branches',len(localdiag),'complete',flush=True)
    # Files for subscopes remain separate to support parallel review without clobbering.
    suffix='' if args.scope=='all' else '_'+args.scope
    pooled=pool_records(records);pooled.to_csv(OUT/f'design_contrasts{suffix}.csv',index=False)
    pd.DataFrame(records).to_parquet(OUT/f'private/design_imputation_contrasts{suffix}.parquet',index=False)
    (OUT/f'design_model_diagnostics{suffix}.json').write_text(json.dumps(diagnostics,indent=2),encoding='utf-8')
    point_errors=point_check(pooled)
    manifest={'started_utc':start,'finished_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'scope':args.scope,'unique_mean_model_fits':len({(r['source'],r['outcome'],r['imputation']) for r in diagnostics}),
        'variance_branches':len(diagnostics),'all_converged':all(r['converged'] for r in diagnostics),
        'fallback_mean_models':len({(r['source'],r['outcome'],r['imputation']) for r in diagnostics if r['fallback']}),
        'original_result_max_errors':point_errors,'inputs':{str(f):sha(f) for f in inputs},
        'links_sha256':sha(OUT/'private/primary_design_links.parquet'),'script_sha256':sha(__file__),
        'item_models_sha256':sha(EXT/'item_models.py'),'model_core_sha256':sha(OLD/'06_results/model_core.py'),
        'conditional_scope':'Fitted observation weights and eligible empirical standardization targets held fixed; no national sampling weights; complements rather than replaces whole-procedure person bootstrap.'}
    (OUT/f'design_inference_manifest{suffix}.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in manifest.items() if k not in ['inputs']},indent=2),flush=True)

if __name__=='__main__':main()
