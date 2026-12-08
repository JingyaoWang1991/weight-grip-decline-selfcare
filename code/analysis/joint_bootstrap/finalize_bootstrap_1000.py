"""Validate completed 1,000-resample extension and write aggregate handoff."""
from pathlib import Path
import json,hashlib,datetime
import numpy as np
import pandas as pd
from scipy.stats import binom
OUT=Path(__file__).resolve().parent
PROJECT=OUT.parents[2]
OLD=PROJECT/'v4_clinical_manuscript/02_analysis'
FULL=OUT/'full'

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def main():
    summary=json.loads((FULL/'summary.json').read_text());run=json.loads((FULL/'run_manifest.json').read_text())
    assert summary['B_requested']==summary['B_success']==run['B_requested']==1000
    assert summary['B_failed']==0 and summary['outcome_fits']==21000
    assert run['input_sha256']==sha(OUT.parent/'bootstrap_raw.parquet')
    assert run['script_sha256']==sha(OUT.parent/'bootstrap_strict_joint.py')
    checkpoints=sorted(FULL.glob('replicate_*.json'));assert len(checkpoints)==1000
    seeds=pd.read_csv(FULL/'seeds.csv').set_index('replicate')
    record_checks=[]
    for path in checkpoints:
        r=json.loads(path.read_text());i=r['replicate'];assert r['success']
        assert r['sampling_seed']==int(seeds.loc[i,'sampling_seed']) and r['imputation_seed']==int(seeds.loc[i,'imputation_seed'])
        assert len(r['fits'])==21 and len(r['contrasts'])==69
        if i<=200:assert sha(path)==sha(OLD/'joint_bootstrap/full'/path.name)
        record_checks.append({'replicate':i,'fit_count':len(r['fits']),'fallback_count':sum(x['fallback'] for x in r['fits']),
                              'checkpoint_sha256':sha(path)})
    a=pd.read_csv(FULL/'replicate_contrasts.csv');assert len(a)==69000
    assert a.groupby('replicate').size().eq(69).all() and a[['rd','risk_a','risk_b','log_rr']].notna().all().all()
    keys=['outcome','contrast','target','endpoint']
    assert not a.duplicated(['replicate']+keys).any()
    b=pd.read_csv(FULL/'bootstrap_intervals.csv');assert len(b)==69 and b.B.eq(1000).all()
    old_b=pd.read_csv(OLD/'joint_bootstrap/full/bootstrap_intervals.csv')
    expected_keys=set(old_b[keys].itertuples(index=False,name=None))
    assert len(expected_keys)==69
    assert all(set(z[keys].itertuples(index=False,name=None))==expected_keys for _,z in a.groupby('replicate'))
    comparison=old_b.merge(b,on=keys,validate='one_to_one',suffixes=('_B200','_B1000'))
    comparison['CI_width_ratio_B1000_B200']=(comparison.upper_rd_B1000-comparison.lower_rd_B1000)/(comparison.upper_rd_B200-comparison.lower_rd_B200)
    comparison.to_csv(OUT/'B200_vs_B1000_intervals.csv',index=False)
    changed=comparison[(comparison.lower_rd_B200*comparison.upper_rd_B200>0)!=(comparison.lower_rd_B1000*comparison.upper_rd_B1000>0)]
    changed.to_csv(OUT/'interval_zero_crossing_changes.csv',index=False)
    principal=comparison[comparison.outcome.eq('overall')&comparison.endpoint.eq('adverse')]
    assert len(principal)==3
    assert ((principal.lower_rd_B200*principal.upper_rd_B200>0)==(principal.lower_rd_B1000*principal.upper_rd_B1000>0)).all()
    old_table=pd.read_csv(OLD/'FULL_PROCEDURE_VS_CONDITIONAL_INTERVALS.csv')
    drop=list(set(b.columns)-set(keys))+['conditional_CI_excludes_zero','bootstrap_CI_excludes_zero','bootstrap_to_conditional_interval_width']
    table=old_table.drop(columns=drop,errors='ignore').merge(b,on=keys,validate='one_to_one')
    assert len(table)==len(old_table)
    retained=[c for c in old_table.columns if c not in keys and c not in drop]
    pd.testing.assert_frame_equal(old_table.set_index(keys)[retained].sort_index(),
                                  table.set_index(keys)[retained].sort_index(),check_exact=True)
    table['conditional_CI_excludes_zero']=table.rd_lower*table.rd_upper>0
    table['bootstrap_CI_excludes_zero']=table.lower_rd*table.upper_rd>0
    table['bootstrap_to_conditional_interval_width']=(table.upper_rd-table.lower_rd)/(table.rd_upper-table.rd_lower)
    table.to_csv(OUT/'FULL_PROCEDURE_VS_CONDITIONAL_INTERVALS.csv',index=False)
    mc=[]
    for key,z in a.groupby(keys):
        z=z.sort_values('replicate');v=np.sort(z.rd.to_numpy());n=len(v)
        for q in [.025,.975]:
            lo=int(binom.ppf(.025,n,q));hi=int(binom.ppf(.975,n,q))+1
            left=v[max(0,lo-1)] if lo>0 else -np.inf
            right=v[min(n-1,hi-1)] if hi<=n else np.inf
            mc.append(dict(zip(keys,key))|{'B':n,'quantile':q,'estimate':float(np.quantile(v,q)),
                 'MC_order_lower_rank':lo,'MC_order_upper_rank':hi,'MC_lower':float(left),'MC_upper':float(right),
                 'first500_quantile':float(np.quantile(z.rd.iloc[:500],q)),
                 'last500_quantile':float(np.quantile(z.rd.iloc[500:],q)),
                 'MC_band_spans_zero':bool(left<=0<=right),
                 'interpretation':'Finite-B uncertainty for a bootstrap quantile; not another scientific effect CI'})
    pd.DataFrame(mc).to_csv(OUT/'monte_carlo_quantile_audit.csv',index=False)
    validation={'finished_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'status':'PASS',
        'B_success':1000,'outcome_fits':21000,'all_1000_seed_pairs_verified':True,
        'first200_checkpoints_byte_identical':True,'all69_contrasts_present_in_every_sample':True,
        'all_replicates_have_identical_69_unique_keys':True,
        'all_original_nonbootstrap_columns_exactly_preserved':True,
        'all20MI_canonical_point_estimates_preserved':True,'fallback_fits':summary['fallback'],
        'finalizer_sha256':sha(__file__),
        'old_run_manifest_sha256':sha(OLD/'joint_bootstrap/full/run_manifest.json'),
        'new_run_manifest_sha256':sha(FULL/'run_manifest.json'),
        'checkpoint_checks':record_checks}
    (OUT/'BOOTSTRAP_1000_VALIDATION.json').write_text(json.dumps(validation,indent=2),encoding='utf-8')
    methods=("The supplementary full-procedure bootstrap was extended from 200 to 1,000 within-source person resamples, as specified in the dated strengthening plan. The first 200 checkpoints were reused only after verifying identical code, raw inputs, PMM implementation and seeds, and exactly reproducing one old resample. The additional resamples repeated the original procedure without changing the three-imputation setting, observation-weight models, seven joint outcome models or contrasts. All original 20-imputation point estimates and conditional intervals remain unchanged. Percentile intervals and covariance-based item-profile sensitivity use all 1,000 resamples; 200-versus-1,000 comparisons and binomial order-statistic Monte Carlo bands assess the stability of interval limits. These bands quantify simulation error in a percentile, not uncertainty in the scientific effect beyond the bootstrap interval. Person resampling remains separate from the conditional design/household covariance sensitivity.")
    (OUT/'BOOTSTRAP_METHODS_EN.txt').write_text(methods+'\n',encoding='utf-8')
    lines=[f"The complete run retained {summary['B_success']} successful resamples, {summary['B_failed']} failures, {summary['outcome_fits']} outcome-model fits and {summary['fallback']} predeclared penalty fallbacks."]
    focus=[('overall','P1_grip_vs_weight','adl'),('overall','P1_grip_vs_weight','death'),
           ('overall','P2_dual_vs_weight','adverse'),('overall','P3_good_dual_vs_stable','adverse'),
           ('dressing','P1_grip_vs_weight','adl'),('burden','P1_grip_vs_weight','multiple')]
    for outcome,contrast,endpoint in focus:
        r=table[table.outcome.eq(outcome)&table.contrast.eq(contrast)&table.endpoint.eq(endpoint)]
        if len(r):
            r=r.iloc[0];lines.append(f"{outcome}; {contrast}; {endpoint}: canonical RD {100*r.rd_estimate:.2f} percentage points, conditional 95% CI {100*r.rd_lower:.2f} to {100*r.rd_upper:.2f}; full-procedure 1,000-resample percentile CI {100*r.lower_rd:.2f} to {100*r.upper_rd:.2f}.")
    m=pd.DataFrame(mc);death=m[m.outcome.eq('overall')&m.contrast.eq('P1_grip_vs_weight')&m.endpoint.eq('death')&m['quantile'].eq(.975)].iloc[0]
    lines.append(f"The P1 death upper percentile was {100*death.estimate:.3f} percentage points; its finite-B Monte Carlo order-statistic band was {100*death.MC_lower:.3f} to {100*death.MC_upper:.3f}. This is a precision diagnostic, not a second effect interval.")
    lines.append(f"Across all 69 contrast-endpoint combinations, {len(changed)} component/exploratory percentile intervals changed their inclusion of zero between 200 and 1,000 resamples; the three prioritized overall composite contrasts did not change their inclusion of zero. These are pointwise sensitivity intervals.")
    for _,r in changed.iterrows():
        lines.append(f"Changed zero inclusion: {r.outcome}; {r.contrast}; {r.endpoint}; 200-resample CI {100*r.lower_rd_B200:.3f} to {100*r.upper_rd_B200:.3f} percentage points; 1,000-resample CI {100*r.lower_rd_B1000:.3f} to {100*r.upper_rd_B1000:.3f}.")
    (OUT/'BOOTSTRAP_RESULTS_FACTS_EN.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    names=['full/summary.json','full/run_manifest.json','full/seeds.csv','full/replicate_contrasts.csv',
           'full/bootstrap_intervals.csv','full/bootstrap_profile_sensitivity.csv','full/bootstrap_profile_covariance.json',
           'B200_vs_B1000_intervals.csv','interval_zero_crossing_changes.csv','FULL_PROCEDURE_VS_CONDITIONAL_INTERVALS.csv','monte_carlo_quantile_audit.csv',
           'BOOTSTRAP_1000_VALIDATION.json','BOOTSTRAP_METHODS_EN.txt','BOOTSTRAP_RESULTS_FACTS_EN.txt',
           'prelaunch_checks.json','reuse_manifest.json','worker_scaling_audit.json','reproduction_dependency_manifest.json','finalize_bootstrap_1000.py']
    allow={'scope':'Aggregate resample contrasts, diagnostics and code only; raw parquet excluded',
           'files':[{'path':name,'sha256':sha(OUT/name)} for name in names]}
    (OUT/'release_allowlist.json').write_text(json.dumps(allow,indent=2),encoding='utf-8')
    print('\n'.join(lines))

if __name__=='__main__':main()
