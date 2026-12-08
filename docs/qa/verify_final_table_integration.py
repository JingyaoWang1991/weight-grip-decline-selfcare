"""Independent read-only verification of the integrated V6 display tables.

Does not import the manuscript integration builder or modify manuscript content.
"""
import hashlib
import itertools
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

B = Path(__file__).resolve().parents[1]
BASE = B.parent
Q = B / '05_quality'
inputs = [B/'06_manuscript/supplementary_content.json',
          B/'06_manuscript/manuscript_revised_content.json',
          BASE/'v5_editorial_refinement/06_manuscript/supplementary_content.json']
load = lambda p: json.loads(p.read_text(encoding='utf-8'))
supp = load(inputs[0])
main = load(inputs[1])
old = load(inputs[2])
tables = {t['label']: t for t in supp['tables']}
oldtables = {t['label']: t for t in old['tables']}

def csv(rel):
    p=B/rel
    inputs.append(p)
    return pd.read_csv(p)

design=csv('02_analysis/design_inference/design_contrasts.csv')
km=csv('02_analysis/one_year_mortality/HRS_one_year_KM_estimates.csv')
bounds=csv('02_analysis/one_year_mortality/one_year_identification_bounds.csv')
flow=csv('02_analysis/one_year_mortality/HRS_one_year_denominator_flow.csv')
riskset=csv('02_analysis/one_year_mortality/HRS_KM_event_risk_sets.csv')
boot=csv('02_analysis/joint_bootstrap/full/bootstrap_intervals.csv')
profiles=csv('02_analysis/joint_bootstrap/full/bootstrap_profile_sensitivity.csv')
change=csv('02_analysis/joint_bootstrap/interval_zero_crossing_changes.csv')
compare=csv('02_analysis/joint_bootstrap/B200_vs_B1000_intervals.csv')
mc=csv('02_analysis/joint_bootstrap/monte_carlo_quantile_audit.csv')
summarypath=B/'02_analysis/joint_bootstrap/full/summary.json'
inputs.append(summarypath)
summary=load(summarypath)
checks=[]
mismatches=[]
row_checks=[]
cells=0

def check(name, yes, detail=None):
    checks.append({'check': name, 'pass': bool(yes), 'detail': detail})
    if not yes:
        mismatches.append({'check':name,'detail':detail})

def one(df, **kwargs):
    z=df
    for k,v in kwargs.items(): z=z[z[k]==v]
    if len(z)!=1: raise AssertionError((kwargs,len(z)))
    return z.iloc[0]

sources={'Equal-cohort pooled':'Pooled','CHARLS (China)':'CHARLS',
         'HRS (United States)':'HRS','ELSA (England)':'ELSA'}
priorities={'P1':'P1_grip_vs_weight','P2':'P2_dual_vs_weight','P3':'P3_good_dual_vs_stable'}
outcomes={'Overall':'overall','Bathing':'bathing','Dressing':'dressing',
          'Eating':'eating','Bed transfer':'transferring','Getting in/out of bed':'transferring','Toileting':'toileting','Burden':'burden'}
endpoints={'ADL difficulty':'adl','Death':'death','Difficulty or death':'adverse',
           'Item difficulty':'adl','One difficulty':'one','≥2 difficulties':'multiple'}
extra={'CHARLS':'CHARLS_community_CR1','HRS':'HRS_stratified_SECU'}
ci=lambda r: f"{100*r['rd_lower']:.2f} to {100*r['rd_upper']:.2f}"
pv=lambda n: '<0.0001' if n<0.0001 else f'{n:.4f}'

def drow(src,out,pri,end,method):
    return one(design,source=src,outcome=out,contrast=priorities[pri],
               endpoint=end,target='good' if pri=='P3' else 'overall',variance_method=method)

for label in ['Table S14A','Table S14B','Table S14C']:
    observed=[]
    for idx,row in enumerate(tables[label]['rows'],1):
        if label=='Table S14A':
            src,pri,end=sources[row[0]],row[1],endpoints[row[2]]
            out='overall'; first=3
        elif label=='Table S14B':
            src='Pooled';pri=row[1];first=2
            if row[0] in ['One difficulty','≥2 difficulties']:out,end='burden',endpoints[row[0]]
            else:out,end=outcomes[row[0]],'adl'
        else:
            src,out,pri,end=sources[row[0]],outcomes[row[1]],row[2],'adl';first=3
        original=drow(src,out,pri,end,'person_original')
        hh=drow(src,out,pri,end,'household_CR1')
        expect=[f"{100*original['rd_estimate']:.2f}",ci(original),ci(hh)]
        if label=='Table S14B':
            expect += [pv(hh['BH15_q']),pv(hh['Holm15_p'])] if out!='burden' else ['Not in family']*2
        else:
            expect += [ci(drow(src,out,pri,end,extra[src])) if src in extra else 'Not available']
        ok=row[first:]==expect
        scope='additive_SRH' if label=='Table S14C' else 'full12cells'
        scopeok=original['model_scope']==scope and hh['model_scope']==scope
        check(f'{label} row {idx}',ok and scopeok, None if ok and scopeok else {'actual':row[first:],'expected':expect,'scope':original['model_scope']})
        cells+=len(expect)
        observed.append((src,out,pri,end))
        row_checks.append({'table':label,'row':idx,'source':src,'outcome':out,
                           'contrast':priorities[pri],'target':'good' if pri=='P3' else 'overall',
                           'endpoint':end,'scope':scope,'all_display_cells_match':ok and scopeok})
    if label=='Table S14A':
        expected=list(itertools.product(['Pooled','CHARLS','HRS','ELSA'],['overall'],priorities,['adl','death','adverse']))
    elif label=='Table S14C':
        expected=list(itertools.product(['CHARLS','HRS','ELSA'],['bathing','dressing','eating','transferring','toileting'],priorities,['adl']))
    else:
        expected=list(itertools.product(['Pooled'],['bathing','dressing','eating','transferring','toileting'],priorities,['adl']))
        expected+=list(itertools.product(['Pooled'],['burden'],priorities,['one','multiple']))
    check(label+' complete, unique and ordered key set',observed==expected and len(set(observed))==len(observed))

km_names={'Primary: deaths through month 12':'primary_interview_months',
          'Anniversary-month deaths after horizon':'anniversary_month_deaths_after_horizon',
          'Same-month death assigned month 0':'same_month_death_at_month_zero',
          'Same-month death assigned month 1':'same_month_death_at_month_one'}
for i,row in enumerate(tables['Table S13A']['rows'],1):
    r=one(km,analysis=km_names[row[0]])
    ex=[str(int(r[k])) for k in ['km_included_n','deaths_by_12_months','censored_before_12_months']]
    ex += [f"{r['mortality_percent']:.2f}",f"{r['lower95_percent']:.2f} to {r['upper95_percent']:.2f}"]
    check(f'S13A row {i}',row[1:]==ex, None if row[1:]==ex else {'actual':row[1:],'expected':ex})
check('S13A four unique prespecified timing rows',len(tables['Table S13A']['rows'])==4 and len(km_names)==4)
check('S13A denominator/censor/risk-set notes',int(one(flow,reason='known_death_without_identifiable_event_time_or_horizon')['n'])==41 and int(one(riskset,month=12.)['risk_set'])==10530 and int(km.iloc[0]['zero_post_landmark_followup_n'])==39)
bm={'All available dates':'all_available_sources','Interview sources':'interview_sources_only',
    'Including NDI year/quarter':'including_NDI_year_or_quarter','All sources; sample counts':'sample_count_weighted_identification_bounds'}
for i,row in enumerate(tables['Table S13B']['rows'],1):
    r=one(bounds,source=row[0],analysis=bm[row[1]])
    ex=[str(int(r[k])) for k in ['eligible_n','definitely_dead_by_one_year_n','definitely_alive_at_one_year_n','unresolved_n']]
    ex += [f"{r['lower_identification_bound_percent']:.2f} to {r['upper_identification_bound_percent']:.2f}"]
    check(f'S13B row {i}',row[2:]==ex,None if row[2:]==ex else {'actual':row[2:],'expected':ex})
check('S13B all five distinct evidence/denominator rows',len(tables['Table S13B']['rows'])==len(bounds)==5)

for i,row in enumerate(tables['Table S9A']['rows'],1):
    r=one(boot,outcome=outcomes[row[0]],contrast=priorities[row[1]],endpoint=endpoints[row[2]],target='good' if row[1]=='P3' else 'overall')
    expected=[f"{100*r['lower_rd']:.2f} to {100*r['upper_rd']:.2f}",str(int(r['B']))]
    check(f'S9A final bootstrap row {i}',row[5:]==expected,None if row[5:]==expected else {'actual':row[5:],'expected':expected})
check('S9A first five columns unchanged from V5', [r[:5] for r in tables['Table S9A']['rows']]==[r[:5] for r in oldtables['Table S9A']['rows']])
for i,row in enumerate(tables['Table S9B']['rows'],1):
    r=one(profiles,contrast=priorities[row[0]])
    ex=[pv(r['p']),pv(r['Holm3_p']),str(int(r['B']))]
    check(f'S9B final bootstrap row {i}',row[3:]==ex,None if row[3:]==ex else {'actual':row[3:],'expected':ex})
check('S9B original three columns unchanged from V5',[r[:3] for r in tables['Table S9B']['rows']]==[r[:3] for r in oldtables['Table S9B']['rows']])
check('Final resampling complete',summary['B_requested']==summary['B_success']==1000 and summary['B_failed']==summary['fallback']==0 and summary['outcome_fits']==21000 and summary['imputations_per_bootstrap']==3)
check('69 intervals all based on 1000 resamples',len(boot)==69 and bool((boot['B']==1000).all()))
check('138 interval endpoint Monte Carlo diagnostics retained',len(mc)==138)
expected_crossings={('overall','P2_dual_vs_weight','adl'),('burden','P2_dual_vs_weight','adl'),('eating','P1_grip_vs_weight','adverse')}
crossing_rows=compare[((compare.lower_rd_B200>0)|(compare.upper_rd_B200<0)) & (compare.lower_rd_B1000<=0)&(compare.upper_rd_B1000>=0)]
check('Exactly three 200-to-1000 exclusions become zero-including',set(map(tuple,crossing_rows[['outcome','contrast','endpoint']].to_numpy()))==expected_crossings and len(crossing_rows)==3)
check('Crossing diagnostic preserves exactly those three rows',set(map(tuple,change[['outcome','contrast','endpoint']].to_numpy()))==expected_crossings and len(change)==3)
precision=' '.join(p for s in supp['sections'] if s['heading']=='Supplementary results. Full-procedure interval precision' for p in s['paragraphs'])
for out,contrast,end in expected_crossings:
    r=one(boot,outcome=out,contrast=contrast,endpoint=end)
    text=f"{100*r['lower_rd']:.2f} to {100*r['upper_rd']:.2f}".replace('-','−')
    check(f'Full-procedure results disclose {out}/{contrast}/{end}',text in precision,text)
mcr=one(mc,outcome='overall',contrast='P1_grip_vs_weight',endpoint='death',quantile=.975)
for fld in ['estimate','MC_lower','MC_upper','first500_quantile','last500_quantile']:
    text=f"{100*mcr[fld]:.3f}".replace('-','−')
    check('Mortality Monte Carlo text '+fld,text in precision,text)

preservation={}
check('All original 27 table labels retained',len(oldtables)==27 and set(oldtables).issubset(tables))
for label,t in oldtables.items():
    if label in ['Table S9A','Table S9B','Table S12']:continue
    fields=['title','headers','rows','notes']
    equal=all(t[k]==tables[label][k] for k in fields)
    preservation[label]={'same_title_headers_rows_notes':equal,'rows':len(t['rows'])}
    check(label+' V5 scientific display retained',equal)
o12=oldtables['Table S12']['rows'];n12=tables['Table S12']['rows']
check('Original 26 SAP checklist entries retained in order',[r[0] for r in o12]==[r[0] for r in n12[:26]] and len(o12)==26 and len(n12)==28)
changed12=[o[0] for o,n in zip(o12,n12) if o!=n]
check('Only uncertainty/design original checklist rows amended',set(changed12)=={'Whole-procedure uncertainty','Complex-survey-weighted primary cohorts'},changed12)

checks_notes={
 'S13A':'The HRS estimate is limited to date-ascertained participants; 41 unresolved known deaths stay in full-denominator bounds. Censoring and month-12 conventions are explicit.',
 'S13B':'Bounds explicitly differ from sampling CI and from equal-cohort adjusted targets. NDI quarter semantics, report-date upper bounds and anniversary uncertainty remain explicit.',
 'S14A':'Covariance-only checks preserve means, imputations, weights and targets. HRS stratified SECU and CHARLS communities are distinguished; no national-weighted or pooled full-design estimate is implied.',
 'S14B':'BH/Holm apply only to the 15 item comparisons, not burden. Scalar household covariance is not a new cross-item profile test.',
 'S14C':'Source item models retain additive self-rated health and are not interpreted as decomposition of pooled full-cell models.'}
report={'status':'PASS_FINAL_TABLE_INTEGRATION' if not mismatches else 'FAIL',
 'reviewed_utc':datetime.now(timezone.utc).isoformat(),
 'input_sha256':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in dict.fromkeys(inputs)},
 'independence':'Read final aggregate files directly with independent display-to-analysis mappings; did not import or call the manuscript builder.',
 'new_design_rows_checked':len(row_checks),'by_table':{'S14A':36,'S14B':21,'S14C':45},
 'display_numeric_or_availability_cells_checked':cells,'row_checks':row_checks,
 'one_year_rows_checked':{'S13A':4,'S13B':5},'final_bootstrap_rows_checked':{'S9A':30,'S9B':3},
 'old_table_count':len(oldtables),'new_table_count':len(tables),'old_table_preservation':preservation,
 'S12_amended_original_rows':changed12,'source_and_survey_scope_notes':checks_notes,
 'bootstrap_status':summary,'checks':checks,'mismatches':mismatches,
 'zero_crossing_changes_checked':[{'outcome':r['outcome'],'contrast':r['contrast'],'endpoint':r['endpoint'],'lower_pp':100*r['lower_rd_B1000'],'upper_pp':100*r['upper_rd_B1000']} for _,r in crossing_rows.iterrows()],
 'root_files_modified':False,'draft_evidence':'V6_TABLE_INTEGRATION_REVIEW_DRAFT_20261108.json'}
(Q/'V6_TABLE_INTEGRATION_REVIEW.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(report['status'], 'checks=',len(checks),'mismatches=',len(mismatches))
if mismatches:print(json.dumps(mismatches,ensure_ascii=False,indent=2))
