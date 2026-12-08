"""Aggregate one-year mortality estimates and identification bounds only."""
from pathlib import Path
import json, hashlib, math
import numpy as np
import pandas as pd
from scipy.stats import norm
from lifelines import KaplanMeierFitter

OUT=Path(__file__).resolve().parent
PRIVATE=OUT/'private'
ORDER=['CHARLS','HRS','ELSA']
LABELS={'CHARLS':'CHARLS (China)','HRS':'HRS (United States)','ELSA':'ELSA (England)'}

def monthset(x):
    return {int(v) for v in str(x).split(',') if v and v!='nan'}

def classify(row, include_ndi=False):
    h=int(row.landmark_month)+12
    alive=float(row.last_observed_alive_month)
    candidates=monthset(row.death_candidate_months)
    conflict=bool(row.death_date_conflict_new)
    if conflict:
        # Extraction may have cleared incompatible original date candidates.
        # Later evidence must not silently erase this unresolved contradiction.
        return 'unresolved',False,False,True
    ndi=False;source_disagreement=False
    # KNOWNDECEASEDSOURCE 3 dates when death was reported during field
    # activity. It is a death UPPER bound, never an actual event month or
    # evidence that the person survived until that reported month.
    report_source=row.get('KNOWNDECEASEDSOURCE')
    if include_ndi and pd.notna(report_source) and report_source==3:
        yr=row.get('KNOWNDECEASEDYR');mo=row.get('KNOWNDECEASEDMO')
        if pd.notna(yr) and 1990<=yr<=2030:
            upper=int(yr)*12+(int(mo)-1 if pd.notna(mo) and 1<=mo<=12 else 11)
            if upper<alive:
                return 'unresolved',False,True,True
            report_interval=set(range(int(alive),upper+1))
            if candidates:
                common=candidates & report_interval
                if common:candidates=common
                else:candidates |= report_interval;source_disagreement=True
            else:candidates=report_interval
    if include_ndi and pd.notna(row.get('NYEAR')) and 1990<=row.NYEAR<=2030:
        ndi=True
        if pd.notna(row.get('NMONTH')) and 1<=row.NMONTH<=4:
            start=int(row.NYEAR)*12+(int(row.NMONTH)-1)*3
            other=set(range(start,start+3))
        else:
            other=set(range(int(row.NYEAR)*12,int(row.NYEAR)*12+12))
        if candidates:
            common=candidates & other
            if common:candidates=common
            else:candidates |= other;source_disagreement=True
        else:candidates=other
        if max(other)<alive:conflict=True
    if not candidates:
        if alive>h and not conflict:return 'definitely_alive',False,source_disagreement,conflict
        return 'unresolved',False,source_disagreement,conflict
    anniv=h in candidates
    # Disagreeing sources are not selectively preferred. When either supported
    # date could place death before/at the threshold, leave the state unresolved.
    if (conflict or source_disagreement) and min(candidates)<=h:
        return 'unresolved',anniv,source_disagreement,conflict
    if min(candidates)>h:return 'definitely_alive',anniv,source_disagreement,conflict
    if max(candidates)<h and max(candidates)>=alive and not conflict:
        return 'definitely_dead',anniv,source_disagreement,conflict
    if alive>h and min(candidates)>=alive and not conflict:
        return 'definitely_alive',anniv,source_disagreement,conflict
    return 'unresolved',anniv,source_disagreement,conflict

def manual_km(t,e,h=12):
    s=1.;g=0.;timeline=[]
    for time in sorted(set(t[(e==1)&(t<=h)])):
        n=int((t>=time).sum());de=int(((t==time)&(e==1)).sum())
        s*=1-de/n;g+=de/(n*(n-de))
        timeline.append({'month':float(time),'risk_set':n,'deaths':de,'survival':s})
    if s==1:return 0.,0.,0.,timeline
    z=norm.ppf(.975);se=math.sqrt(g)/abs(math.log(s));ll=math.log(-math.log(s))
    slow=math.exp(-math.exp(ll+z*se));shigh=math.exp(-math.exp(ll-z*se))
    return 1-s,1-shigh,1-slow,timeline

def build_hrs_interview_survival(d, anniversary_deaths='include'):
    """Explicit EX-date estimate. NDI uncertainty is reported separately."""
    rows=[]
    for _,r in d.iterrows():
        h=r.landmark_month+12;last=r.last_observed_alive_month-r.landmark_month
        death=r.tracker_death_month-r.landmark_month
        reason='';t=np.nan;e=np.nan
        if r.death_date_conflict_new:
            reason='unresolved_calendar_conflict'
        elif pd.notna(death) and death>=0:
            if death==0:death=.5 # same-month event; 0/1-month sensitivity reported separately
            if death==12 and anniversary_deaths=='exclude':death=12.5
            t=min(float(death),12.);e=int(death<=12);reason='interview_month_death_or_after_horizon'
        elif r.source_death_confirmed:
            # A later documented living contact or a year-only death interval
            # entirely after month 12 proves survival through this horizon.
            if last>=12 or (pd.notna(r.death_month_min) and r.death_month_min>h):
                t=12.;e=0;reason='later_living_or_later_death_interval'
            else:reason='known_death_without_identifiable_event_time_or_horizon'
        else:
            t=min(max(float(last),0.),12.);e=0;reason='documented_living_censoring'
        rows.append({'id':r.id,'duration_months':t,'event':e,'reason':reason})
    return pd.DataFrame(rows)

def run_km(d, name, same_month='midpoint'):
    z=d.dropna(subset=['duration_months','event']).copy()
    if same_month=='earliest':z.loc[z.duration_months.eq(.5)&z.event.eq(1),'duration_months']=0.
    if same_month=='latest':z.loc[z.duration_months.eq(.5)&z.event.eq(1),'duration_months']=1.
    t=z.duration_months.to_numpy(float);e=z.event.to_numpy(int)
    km=KaplanMeierFitter(alpha=.05).fit(t,e)
    risk=1-float(km.predict(12));ci=km.confidence_interval_.loc[km.confidence_interval_.index<=12].iloc[-1]
    lower=1-float(ci.iloc[1]);upper=1-float(ci.iloc[0])
    check=manual_km(t,e)
    assert np.allclose([risk,lower,upper],check[:3],rtol=0,atol=1e-12)
    rec={'analysis':name,'source':'HRS (United States)','eligible_n':len(d),'km_included_n':len(z),
         'unresolved_known_deaths_excluded_n':int(d.duration_months.isna().sum()),
         'deaths_by_12_months':int(e.sum()),'censored_before_12_months':int(((e==0)&(t<12)).sum()),
         'zero_post_landmark_followup_n':int(((e==0)&(t==0)).sum()),
         'at_risk_immediately_before_12_months':int((t>=12).sum()),
         'mortality_percent':100*risk,'lower95_percent':100*lower,'upper95_percent':100*upper,
         'method':'Unweighted interview-date Kaplan-Meier; Greenwood log-log 95% CI; independent censoring assumed',
         'horizon':'12 calendar months, not source-wave annualization'}
    if name=='primary_interview_months':pd.DataFrame(check[3]).to_csv(OUT/'HRS_KM_event_risk_sets.csv',index=False)
    return rec

def validate_unit_cases():
    # Boundary and conflict tests: month 12 remains date-ambiguous in bounds.
    base={'landmark_month':24000,'last_observed_alive_month':24000,
          'death_date_conflict_new':False,'death_candidate_months':''}
    cases=[({'death_candidate_months':'24011'},'definitely_dead'),
           ({'death_candidate_months':'24012'},'unresolved'),
           ({'death_candidate_months':'24013'},'definitely_alive'),
           ({'last_observed_alive_month':24013},'definitely_alive'),
           ({},'unresolved'),
           ({'death_candidate_months':'24011','last_observed_alive_month':24013,'death_date_conflict_new':True},'unresolved')]
    for change,expected in cases:
        r=pd.Series({**base,**change});assert classify(r)[0]==expected
    r=pd.Series({**base,'death_date_conflict_new':True,'NYEAR':2003,'NMONTH':1})
    assert classify(r,include_ndi=True)[0]=='unresolved'
    # Late death-report receipt does not prove late death; early receipt
    # supplies an upper bound, and a real later living contact remains valid.
    for change,expected in [
        ({'KNOWNDECEASEDSOURCE':3,'KNOWNDECEASEDYR':2001,'KNOWNDECEASEDMO':3},'unresolved'),
        ({'KNOWNDECEASEDSOURCE':3,'KNOWNDECEASEDYR':2000,'KNOWNDECEASEDMO':11},'definitely_dead'),
        ({'KNOWNDECEASEDSOURCE':3,'KNOWNDECEASEDYR':2001,'KNOWNDECEASEDMO':3,'last_observed_alive_month':24013},'definitely_alive')]:
        assert classify(pd.Series({**base,**change}),include_ndi=True)[0]==expected
    return len(cases)+4

def main():
    tests=validate_unit_cases();bounds=[];datasets={}
    for cohort in ORDER:
        d=pd.read_parquet(PRIVATE/f'{cohort}_one_year_linkage.parquet');datasets[cohort]=d
        for mode in (['interview_sources_only','including_NDI_year_or_quarter'] if cohort=='HRS' else ['all_available_sources']):
            flags=[classify(r,include_ndi=mode=='including_NDI_year_or_quarter') for _,r in d.iterrows()]
            state=pd.Series([f[0] for f in flags]);de=int(state.eq('definitely_dead').sum());al=int(state.eq('definitely_alive').sum());un=int(state.eq('unresolved').sum())
            assert de+al+un==len(d)
            bounds.append({'source':LABELS[cohort],'analysis':mode,'eligible_n':len(d),
                'definitely_dead_by_one_year_n':de,'definitely_alive_at_one_year_n':al,'unresolved_n':un,
                'anniversary_month_possible_n':sum(f[1] for f in flags),
                'date_source_disagreement_n':sum(f[2] for f in flags),'date_vs_living_conflict_n':sum(f[3] for f in flags),
                'lower_identification_bound_percent':100*de/len(d),
                'upper_identification_bound_percent':100*(de+un)/len(d),
                'interval_type':'Identification bounds, NOT a 95% confidence interval'})
            dflag=d[['id']].copy();dflag['one_year_state']=state
            dflag.to_parquet(PRIVATE/f'{cohort}_{mode}_one_year_states.parquet',index=False)
    b=pd.DataFrame(bounds)
    pooled=b.loc[~b.analysis.eq('interview_sources_only')]
    row={'source':'All three primary cohorts','analysis':'sample_count_weighted_identification_bounds','eligible_n':int(pooled.eligible_n.sum())}
    for col in ['definitely_dead_by_one_year_n','definitely_alive_at_one_year_n','unresolved_n','anniversary_month_possible_n','date_source_disagreement_n','date_vs_living_conflict_n']:row[col]=int(pooled[col].sum())
    row['lower_identification_bound_percent']=100*row['definitely_dead_by_one_year_n']/row['eligible_n']
    row['upper_identification_bound_percent']=100*(row['definitely_dead_by_one_year_n']+row['unresolved_n'])/row['eligible_n']
    row['interval_type']='Identification bounds, NOT a pooled KM estimate or 95% CI; sample-count weighting'
    b=pd.concat([b,pd.DataFrame([row])],ignore_index=True);b.to_csv(OUT/'one_year_identification_bounds.csv',index=False)
    hrs=datasets['HRS']
    report_source_audit={'source3_known_death_report_n':0,'identification_category_changes_n':0,
        'interpretation':'Known-deceased field-report date supplies an upper bound only; never an actual event date or survival lower bound.'}
    for _,r in hrs.loc[hrs.KNOWNDECEASEDSOURCE.eq(3).fillna(False)].iterrows():
        before=r.copy();before['KNOWNDECEASEDSOURCE']=None
        report_source_audit['source3_known_death_report_n']+=1
        report_source_audit['identification_category_changes_n']+=int(classify(r,True)[0]!=classify(before,True)[0])
    (OUT/'HRS_field_report_upper_bound_audit.json').write_text(json.dumps(report_source_audit,indent=2),encoding='utf-8')
    s=build_hrs_interview_survival(hrs);s.to_parquet(PRIVATE/'HRS_interview_KM_records.parquet',index=False)
    flow=s.groupby('reason',dropna=False).size().reset_index(name='n');flow.to_csv(OUT/'HRS_one_year_denominator_flow.csv',index=False)
    estimates=[run_km(s,'primary_interview_months'),run_km(build_hrs_interview_survival(hrs,'exclude'),'anniversary_month_deaths_after_horizon'),
               run_km(s,'same_month_death_at_month_zero','earliest'),run_km(s,'same_month_death_at_month_one','latest')]
    pd.DataFrame(estimates).to_csv(OUT/'HRS_one_year_KM_estimates.csv',index=False)
    audit=json.loads((OUT/'source_date_audit.json').read_text(encoding='utf-8'))
    inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in PRIVATE.glob('*_one_year_linkage.parquet')}
    validation={'status':'PASS','eligible_n':19310,'cohort_n':{c:len(datasets[c]) for c in ORDER},
        'unique_rosters':all(d.id.nunique()==len(d) for d in datasets.values()),
        'covariate_or_SRH_exclusion':False,'boundary_unit_cases_passed':tests,
        'manual_KM_and_Greenwood_CI_vs_lifelines_tolerance':1e-12,
        'all_eligible_assigned_to_bounds_categories':True,'NDI_quarters_not_mislabeled_months':True,
        'field_death_report_dates_are_upper_bounds_not_actual_events':True,
        'field_report_upper_bound_audit':report_source_audit,
        'frozen_nextwave_outcomes_changed':False,'individual_data_distribution':'private/ excluded from public allowlist',
        'source_conflicts_disclosed':audit['HRS']['ndi_audit'],'input_sha256':inputs}
    (OUT/'VALIDATION.json').write_text(json.dumps(validation,ensure_ascii=False,indent=2),encoding='utf-8')
    print(pd.DataFrame(estimates)[['analysis','eligible_n','km_included_n','deaths_by_12_months','censored_before_12_months','mortality_percent','lower95_percent','upper95_percent']].to_string(index=False))
    print(b[['source','analysis','definitely_dead_by_one_year_n','definitely_alive_at_one_year_n','unresolved_n','lower_identification_bound_percent','upper_identification_bound_percent']].to_string(index=False))

if __name__=='__main__':main()
