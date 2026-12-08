"""End-to-end numerical and release-scope gates, independent of the text builder."""
from document_common import *
import hashlib,datetime

V5=ROOT.parent/'v5_editorial_refinement'
BOOT=ROOT/'02_analysis/joint_bootstrap'
DES=ROOT/'02_analysis/design_inference'
MORT=ROOT/'02_analysis/one_year_mortality'
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
main=load_json(MAN/'manuscript_revised_content.json')
supp=load_json(MAN/'supplementary_content.json')
old=load_json(V5/'06_manuscript/supplementary_content.json')
assert main['v6_status']['new_analyses_integrated'] and supp['build_status']['ready_for_final_assembly']
tables={t['label']:t for t in supp['tables']};previous={t['label']:t for t in old['tables']}
assert set(previous).issubset(tables) and len(tables)==32
for label,t in previous.items():
    if label not in ['Table S9A','Table S9B','Table S12']:assert tables[label]['rows']==t['rows'],label
for label in ['Table S9A','Table S9B']:
    assert len(tables[label]['rows'])==len(previous[label]['rows']),label
for new,prior in zip(tables['Table S9A']['rows'],previous['Table S9A']['rows']):assert new[:5]==prior[:5]
for new,prior in zip(tables['Table S9B']['rows'],previous['Table S9B']['rows']):assert new[:3]==prior[:3]
for p in SUB.glob('Table_*.docx'):assert sha(p)==sha(V5/'07_submission'/p.name)

b=load_json(BOOT/'full/summary.json')
assert b['B_requested']==b['B_success']==1000 and b['B_failed']==0 and b['outcome_fits']==21000
assert load_json(BOOT/'BOOTSTRAP_1000_VALIDATION.json')['status']=='PASS'
intervals=rows(BOOT/'full/bootstrap_intervals.csv');assert len(intervals)==69
points={};all_fit_count=0
for i in range(1,1001):
    r=load_json(BOOT/'full'/f'replicate_{i:04d}.json')
    assert r['success'] and r['replicate']==i and len(r['contrasts'])==69 and len(r['fits'])==21
    assert all(f['converged'] and math.isfinite(float(f['condition'])) and float(f['condition'])<=1e14 for f in r['fits'])
    all_fit_count+=len(r['fits'])
    seen=set()
    for row in r['contrasts']:
        key=tuple(row[k] for k in ['outcome','contrast','target','endpoint']);assert key not in seen;seen.add(key)
        assert math.isfinite(float(row['rd'])) and abs(float(row['rd'])-(float(row['risk_a'])-float(row['risk_b'])))<1e-12
        points.setdefault(key,[]).append(float(row['rd']))
assert all_fit_count==21000
def percentile(v,q):
    a=sorted(v);x=(len(a)-1)*q;i=math.floor(x);j=math.ceil(x)
    return a[i]+(a[j]-a[i])*(x-i)
max_quantile_error=0
for r in intervals:
    key=tuple(r[k] for k in ['outcome','contrast','target','endpoint']);v=points[key]
    assert len(v)==int(r['B'])==1000
    for q,col in [(.025,'lower_rd'),(.975,'upper_rd')]:
        err=abs(percentile(v,q)-float(r[col]));assert err<1e-12;max_quantile_error=max(max_quantile_error,err)
outcome_map={'Overall':'overall','Bathing':'bathing','Dressing':'dressing','Eating':'eating','Bed transfer':'transferring','Toileting':'toileting','Burden':'burden'}
endpoint_map={'ADL difficulty':'adl','Death':'death','Difficulty or death':'adverse','Item difficulty':'adl','One difficulty':'one','≥2 difficulties':'multiple'}
for row in tables['Table S9A']['rows']:
    r=select(intervals,outcome=outcome_map[row[0]],contrast=next(p for p in PRIORITY if p.startswith(row[1])),endpoint=endpoint_map[row[2]])
    assert row[5]==f"{100*float(r['lower_rd']):.2f} to {100*float(r['upper_rd']):.2f}" and int(row[6].replace(',',''))==1000
profiles=rows(BOOT/'full/bootstrap_profile_sensitivity.csv')
for row in tables['Table S9B']['rows']:
    r=select(profiles,contrast=next(p for p in PRIORITY if p.startswith(row[0])))
    assert row[3]==pvalue(r['p']) and row[4]==pvalue(r['Holm3_p']) and int(row[5])==1000

design_review=load_json(ROOT/'04_figures/qa/INDEPENDENT_DESIGN_CODE_REVIEW.json')
assert design_review['status']=='PASS_FINAL_CODE_SYNTHETIC_AND_AGGREGATE_RESULTS'
dm=load_json(DES/'design_inference_manifest.json')
assert dm['unique_mean_model_fits']==500 and dm['all_converged'] and dm['original_result_max_errors']['point_error']==0
assert sha(DES/'run_design_covariance.py')==dm['script_sha256']
table_review=load_json(QA/'V6_TABLE_INTEGRATION_REVIEW.json')
assert str(table_review['status']).startswith('PASS')
for path,expected in table_review['input_sha256'].items():
    assert sha(path)==expected, 'Stale independent table/narrative review: '+path
assert len(tables['Table S14A']['rows'])==36 and len(tables['Table S14B']['rows'])==21 and len(tables['Table S14C']['rows'])==45

assert load_json(MORT/'VALIDATION.json')['status']=='PASS'
mort_review=load_json(ROOT/'04_figures/qa/INDEPENDENT_MORTALITY_CODE_REVIEW.json')
assert mort_review['status']=='PASS_FINAL_CODE_AND_AGGREGATE_RESULTS'
km=rows(MORT/'HRS_one_year_KM_estimates.csv');p=select(km,analysis='primary_interview_months')
assert len(tables['Table S13A']['rows'])==len(km)
assert int(p['eligible_n'])==10764 and int(p['km_included_n'])+int(p['unresolved_known_deaths_excluded_n'])==10764
for row,r in zip(tables['Table S13A']['rows'],km):
    assert row[1:4]==[r['km_included_n'],r['deaths_by_12_months'],r['censored_before_12_months']]
    assert row[4]==f"{float(r['mortality_percent']):.2f}" and row[5]==f"{float(r['lower95_percent']):.2f} to {float(r['upper95_percent']):.2f}"
bound=rows(MORT/'one_year_identification_bounds.csv')
assert len(tables['Table S13B']['rows'])==len(bound)
for row,r in zip(tables['Table S13B']['rows'],bound):
    n=int(r['eligible_n']);dead=int(r['definitely_dead_by_one_year_n']);alive=int(r['definitely_alive_at_one_year_n']);unknown=int(r['unresolved_n'])
    assert dead+alive+unknown==n
    assert row[2:6]==[str(n),str(dead),str(alive),str(unknown)]
    assert row[6]==f'{100*dead/n:.2f} to {100*(dead+unknown)/n:.2f}'

plan=load_json(QA/'release_file_plan.json')
assert plan['status']=='ALLOWLIST_VALIDATED' and plan['individual_records_included'] is False and plan['frozen_nested_archives_scanned']
for records in plan['packages'].values():
    for r in records:
        assert 'private' not in [x.lower() for x in Path(r['archive_path']).parts]
        # Final QA files may be refreshed after this preparatory plan; data/code files must match.
        if '05_quality' not in Path(r['source']).parts:assert sha(r['source'])==r['sha256'],r['source']

result={
 'status':'PASS','created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
 'bootstrap_successful_replicates':1000,'bootstrap_failed_replicates':0,'bootstrap_outcome_fits':21000,
 'independent_percentile_max_absolute_error':max_quantile_error,
 'all_original_primary_estimates_retained':True,'original_supplementary_tables_retained':len(previous),
 'new_supplementary_tables':5,'design_analysis_validated':True,'mortality_analysis_validated':True,
 'no_individual_data_in_release':True,'release_scope_evidence':'release_file_plan.json; explicit new-analysis allowlists and recursive predecessor archive scan',
 'primary_risk_target_unchanged':'Equal cohort empirical mixture; no national representativeness claim',
 'residual_reporting_limitations':[
   'A uniform one-year mortality point estimate with a 95% CI for all 19,310 participants is not identifiable from the available CHARLS/ELSA dates. The manuscript supplies a date-ascertained HRS estimate and full-denominator identification bounds, with a cover-letter explanation. No editorial waiver has been obtained.',
   'Author, ethics, funding, conflicts and other author-supplied factual declarations remain intentionally incomplete by user instruction.'
 ],
 'evidence_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [MAN/'manuscript_revised_content.json',MAN/'supplementary_content.json',BOOT/'BOOTSTRAP_1000_VALIDATION.json',DES/'design_inference_manifest.json',MORT/'VALIDATION.json',QA/'V6_TABLE_INTEGRATION_REVIEW.json']}
}
(QA/'V6_NUMERICAL_INTEGRATION_QA.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:result[k] for k in ['status','bootstrap_successful_replicates','independent_percentile_max_absolute_error','new_supplementary_tables']},indent=2))
