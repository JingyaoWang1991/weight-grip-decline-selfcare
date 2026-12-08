"""Read-only source/date audit for the frozen primary populations.

Individual linkage rows are confined to private/. Public outputs are aggregates
and source metadata. Run with the project .venv Python on Windows.
"""
from pathlib import Path
import os, json, hashlib, re, calendar

DLL_HANDLES = []
if os.name == 'nt':
    for p in ['D:/<local-db>/.pixi/envs/default/Library/bin',
              'D:/<local-db>/.pixi/envs/default']:
        if Path(p).exists():
            DLL_HANDLES.append(os.add_dll_directory(p))
import duckdb
import pandas as pd
import numpy as np

OUT = Path(__file__).resolve().parent
BASE = OUT.parents[2]
V3 = BASE/'v3_clinical_rebuild'
HUB = Path('D:/<local-db>')
PRIVATE = OUT/'private'
PRIVATE.mkdir(parents=True, exist_ok=True)
REG = {r['database_id']: r for r in json.loads((HUB/'registry/database_registry.json').read_text(encoding='utf-8'))['databases']}
QUERIES = []
AUDIT = {}

def query(cohort, sql):
    QUERIES.append({'cohort': cohort, 'sql': sql})
    with duckdb.connect(REG[cohort]['catalog'], read_only=True) as c:
        return c.execute(sql).df()

def columns(cohort, table):
    return query(cohort, f'DESCRIBE "{table}"').column_name.tolist()

def clean(x, lower, upper):
    a = pd.to_numeric(x, errors='coerce').astype(float)
    return a.where(a.between(lower, upper) & a.eq(a.round()))

def month_index(y, m):
    return clean(y, 1990, 2030)*12 + clean(m, 1, 12)-1

def normalize_id(x):
    return pd.to_numeric(x, errors='raise').astype('Int64').astype(str)

def json_safe(x):
    if isinstance(x,dict):return {str(k):json_safe(v) for k,v in x.items()}
    if isinstance(x,list):return [json_safe(v) for v in x]
    if isinstance(x,np.generic):return x.item()
    return x

def roster(cohort):
    path = V3/f'04_analytic_data/{cohort}_first.parquet'
    d = pd.read_parquet(path).copy()
    assert len(d) == d.id.nunique() == {'HRS':10764, 'CHARLS':5353, 'ELSA':3193}[cohort]
    d['id'] = d.id.astype(str)
    d['landmark_month'] = month_index(d.year1, d.month1)
    assert d.landmark_month.notna().all()
    d['last_observed_alive_month'] = d.landmark_month
    d['death_month_min'] = np.nan
    d['death_month_max'] = np.nan
    d['death_candidate_months'] = ''
    d['source_death_confirmed'] = d.death_known.eq(1)
    d['death_date_source'] = ''
    d['death_date_precision_new'] = 'unavailable'
    d['death_date_conflict_new'] = False
    AUDIT[cohort] = {'eligible_n':len(d), 'roster_path':str(path),
        'roster_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
        'covariate_completeness_restriction':False, 'source_reviews':[]}
    return d

def add_alive(d, source, idcol, yearcol, monthcol, valid=None, label=''):
    a = source.copy()
    if valid is not None:
        a = a.loc[valid].copy()
    a['alive_month'] = month_index(a[yearcol], a[monthcol])
    g = a.groupby(idcol).alive_month.max()
    new = d.id.map(g)
    prev = d.last_observed_alive_month.copy()
    d['last_observed_alive_month'] = pd.concat([prev,new],axis=1).max(axis=1)
    return {'label':label,'matched_valid_date_n':int(new.notna().sum()),
            'extended_last_alive_n':int(new.gt(prev).sum())}

def combine_death_dates(d, records):
    """Intersect compatible source month sets; conflicts are not resolved silently."""
    by_id = {}
    for r in records:
        by_id.setdefault(r['id'], []).append(r)
    for idx, row in d.iterrows():
        recs = by_id.get(row.id, [])
        if not recs:
            continue
        d.at[idx, 'source_death_confirmed'] = True
        sets = [set(r['months']) for r in recs if r['months']]
        if not sets:
            continue
        allmonths = set.intersection(*sets)
        d.at[idx,'death_date_source'] = '|'.join(sorted({r['source'] for r in recs}))
        if not allmonths:
            d.at[idx,'death_date_conflict_new'] = True
            d.at[idx,'death_date_precision_new'] = 'incompatible_sources'
            continue
        # A confirmed living record in the same month does not establish a conflict;
        # deaths earlier than a confirmed living month do.
        allowed = {m for m in allmonths if m >= row.last_observed_alive_month}
        if not allowed:
            d.at[idx,'death_date_conflict_new'] = True
            d.at[idx,'death_date_precision_new'] = 'before_confirmed_living_month'
            continue
        d.at[idx,'death_month_min'] = min(allowed)
        d.at[idx,'death_month_max'] = max(allowed)
        d.at[idx,'death_candidate_months'] = ','.join(str(int(m)) for m in sorted(allowed))
        d.at[idx,'death_date_precision_new'] = ('recorded_month' if any(r['recorded_month'] for r in recs)
            else 'single_month_constrained_by_living_record') if len(allowed)==1 else 'year_or_season_interval'
    return d

def date_records(a, idcol, yearcol, monthcol=None, seasoncol=None, source=''):
    result=[]
    for _,r in a.iterrows():
        y = pd.to_numeric(r[yearcol], errors='coerce')
        months=[];recorded_month=False
        if pd.notna(y) and 1990 <= y <= 2030 and int(y)==y:
            m = pd.to_numeric(r.get(monthcol,np.nan), errors='coerce') if monthcol else np.nan
            if pd.notna(m) and 1 <= m <= 12 and int(m)==m:
                mo=[int(m)];recorded_month=True
            elif seasoncol and pd.notna(r.get(seasoncol)) and r[seasoncol] in [1,2,3,4]:
                # Calendar death year + meteorological season. Winter is disjoint
                # January/February/December in that calendar year, never assumed
                # to be a single season spanning two years.
                mo={1:[1,2,12],2:[3,4,5],3:[6,7,8],4:[9,10,11]}[int(r[seasoncol])]
            else:
                mo=list(range(1,13))
            months=[int(y)*12+m-1 for m in mo]
        # Some raw module files retain roster rows with every exit item missing.
        # Mere file membership must never create a confirmed death.
        if months:
            result.append({'id':str(r[idcol]),'months':months,'source':source,'recorded_month':recorded_month})
    return result

def extract_hrs():
    cohort='HRS';d=roster(cohort);t='hrs_2022_tracker_trk2022tr_r'
    cols=columns(cohort,t)
    aliveprefix=[x[:-5] for x in cols if re.fullmatch(r'[A-Z]ALIVE',x)]
    keep=['HHID','PN','EXDEATHYR','EXDEATHMO','EXDODSOURCE','LASTALIVEYR','LASTALIVEMO','LASTALIVESOURCE',
          'KNOWNDECEASEDYR','KNOWNDECEASEDMO','KNOWNDECEASEDSOURCE','NYEAR','NMONTH','NSCORE','VERSION']
    keep += [p+s for p in aliveprefix for s in ['ALIVE','IWYEAR','IWMONTH'] if p+s in cols]
    a=query(cohort,'SELECT '+','.join('"'+x+'"' for x in keep)+f' FROM {t}')
    a['id']=normalize_id(a.HHID.astype(str)+a.PN.astype(str))
    assert not a.id.duplicated().any()
    d=d.merge(a,on='id',how='left',validate='one_to_one',indicator=True)
    assert d['_merge'].eq('both').all();d=d.drop(columns='_merge')
    for p in aliveprefix:
        if all(p+s in a for s in ['ALIVE','IWYEAR','IWMONTH']):
            AUDIT[cohort]['source_reviews'].append(add_alive(d,a,'id',p+'IWYEAR',p+'IWMONTH',a[p+'ALIVE'].eq(1),t+':'+p+' confirmed alive'))
    AUDIT[cohort]['source_reviews'].append(add_alive(d,a,'id','LASTALIVEYR','LASTALIVEMO',a.LASTALIVESOURCE.isin([1,2,3]),t+':LASTALIVE excluding imputed source 4'))
    d['tracker_lastalive_imputed']=d.LASTALIVESOURCE.eq(4)
    d['tracker_lastalive_month_including_imputed']=month_index(d.LASTALIVEYR,d.LASTALIVEMO)
    d['tracker_death_month']=month_index(d.EXDEATHYR,d.EXDEATHMO)
    d['tracker_death_year']=clean(d.EXDEATHYR,1990,2030)
    # The status "known deceased" is usable even when its supplied date was
    # imputed or only an NDI year/quarter is released. Such a person must not be
    # reclassified as living censoring merely because EXDEATHMO is unavailable.
    d['source_death_confirmed']=(d.source_death_confirmed
        | d.KNOWNDECEASEDSOURCE.isin([1,2,3,4]) | clean(d.NYEAR,1990,2030).notna())
    # Only valid death-year records represent Tracker event reports.
    records=date_records(a.loc[clean(a.EXDEATHYR,1990,2030).notna()],'id','EXDEATHYR','EXDEATHMO',source=t)
    d=combine_death_dates(d,records)
    AUDIT[cohort]['tracker_lastalive_source_counts']=d.LASTALIVESOURCE.value_counts(dropna=False).to_dict()
    AUDIT[cohort]['tracker_release_values']=d.VERSION.value_counts(dropna=False).to_dict()
    AUDIT[cohort]['known_deceased_source_counts']=d.KNOWNDECEASEDSOURCE.value_counts(dropna=False).to_dict()
    ndi_low=clean(d.NYEAR,1990,2030)*12+(clean(d.NMONTH,1,4)-1)*3
    ndi_high=ndi_low+2
    ex_conflict=d.tracker_death_month.notna()&ndi_low.notna()&((d.tracker_death_month<ndi_low)|(d.tracker_death_month>ndi_high))
    AUDIT[cohort]['ndi_audit']={'valid_ndi_year_n':int(clean(d.NYEAR,1990,2030).notna().sum()),
        'valid_ndi_year_quarter_n':int(ndi_low.notna().sum()),
        'ndi_year_only_n':int((clean(d.NYEAR,1990,2030).notna()&ndi_low.isna()).sum()),
        'ndi_quarter_without_interview_death_year_n':int((ndi_low.notna()&d.tracker_death_year.isna()).sum()),
        'ndi_year_without_interview_death_year_n':int((clean(d.NYEAR,1990,2030).notna()&d.tracker_death_year.isna()).sum()),
        'ndi_quarter_disagrees_with_interview_month_n':int(ex_conflict.sum()),
        'ndi_precedes_confirmed_living_month_n':int(ndi_high.lt(d.last_observed_alive_month).sum()),
        'ndi_precedes_landmark_n':int(ndi_high.lt(d.landmark_month).sum()),
        'ndi_before_frozen_living_target_interview_n':int((ndi_high.lt(month_index(d.year2,d.month2))&d.state.isin([0,1])).sum()),
        'ndi_definitely_before_one_year_but_interview_month_after_n':int((ndi_high.lt(d.landmark_month+12)&d.tracker_death_month.gt(d.landmark_month+12)).sum()),
        'interpretation':'NMONTH is a calendar quarter (1-4), not a month. No NDI date replaces a frozen main-analysis outcome.'}
    AUDIT[cohort]['long_term_survival_usable_old_n']=int(d.mortality_followup_years.notna().sum())
    return d

def extract_charls():
    cohort='CHARLS';d=roster(cohort);t='wharm_hcharlsddatadta'
    keep=['ID','radyear','radmonth']+[f'r{w}{s}' for w in range(1,5) for s in ['iwy','iwm','iwstat']]
    a=query(cohort,'SELECT '+','.join('"'+x+'"' for x in keep)+f' FROM {t}');a['id']=a.ID.astype(str)
    assert not a.id.duplicated().any()
    for w in range(1,5):
        AUDIT[cohort]['source_reviews'].append(add_alive(d,a,'id',f'r{w}iwy',f'r{w}iwm',a[f'r{w}iwstat'].eq(1),f'{t}:wave{w} completed interview'))
    records=date_records(a.loc[clean(a.radyear,1990,2030).notna()],'id','radyear','radmonth',source=t)
    for t in ['w2013_exitinterviewdta','w2020_exitmoduledta']:
        cols=columns(cohort,t);fields=['ID','exb001_1','exb001_2']+(['exb001_3'] if 'exb001_3' in cols else [])
        e=query(cohort,'SELECT '+','.join('"'+x+'"' for x in fields)+f' FROM {t}');e['id']=e.ID.astype(str)
        assert not e.id.duplicated().any()
        records+=date_records(e,'id','exb001_1','exb001_2',source=t)
        sub=e.loc[e.id.isin(d.id)]
        AUDIT[cohort]['source_reviews'].append({'table':t,'raw_rows':len(e),'matched_eligible_rows':len(sub),
            'valid_death_year_n':int(clean(sub.exb001_1,1990,2030).notna().sum()),
            'valid_death_month_n':int(month_index(sub.exb001_1,sub.exb001_2).notna().sum()),
            'valid_death_day_n':int(clean(sub.exb001_3,1,31).notna().sum()) if 'exb001_3' in sub else 0,
            'death_year_counts':sub.exb001_1.value_counts().to_dict()})
    s=query(cohort,'SELECT cast(ID as varchar) id,died,iyear,imonth FROM w2020_sampleinfordta')
    h=query(cohort,'SELECT DISTINCT cast(ID as varchar) id FROM w2020_healthstatusandfunctioningdta')
    valid=s.died.eq(0)&s.id.isin(h.id)
    AUDIT[cohort]['source_reviews'].append(add_alive(d,s,'id','iyear','imonth',valid,'2020 dated sample record with died=0 and respondent health interview'))
    d=combine_death_dates(d,records)
    return d

def extract_elsa():
    cohort='ELSA';d=roster(cohort);t='harmonized__h_elsa_g3';cols=columns(cohort,t)
    keep=['idauniq','radyear']+[f'r{w}{s}' for w in range(1,10) for s in ['iwindy','iwindm','iwstat'] if f'r{w}{s}' in cols]
    a=query(cohort,'SELECT '+','.join('"'+x+'"' for x in keep)+f' FROM {t}');a['id']=normalize_id(a.idauniq)
    for w in range(1,10):
        if all(f'r{w}{s}' in a for s in ['iwindy','iwindm','iwstat']):
            AUDIT[cohort]['source_reviews'].append(add_alive(d,a,'id',f'r{w}iwindy',f'r{w}iwindm',a[f'r{w}iwstat'].eq(1),f'{t}:wave{w} completed interview'))
    records=date_records(a.loc[clean(a.radyear,1990,2030).notna()],'id','radyear',source=t)
    t='wave_standard__h_elsa_eol_a2'
    e=query(cohort,f'SELECT idauniq,raxyear,raxseason,raxt,raxtiwy,raxtiwm FROM {t}');e['id']=normalize_id(e.idauniq)
    assert not e.id.duplicated().any()
    records+=date_records(e,'id','raxyear',seasoncol='raxseason',source=t)
    AUDIT[cohort]['source_reviews'].append({'table':t,'matched_eligible_rows':int(e.id.isin(d.id).sum()),'precision':'death year plus season; EOL interview date is not death date'})
    for wave,t in [(2,'wave_standard__elsa_eol_w2_archive_v1'),(3,'wave_standard__elsa_eol_w3_archive_v1'),(4,'wave_standard__elsa_eol_w4_archive_v1'),(6,'wave_standard__elsa_endoflife_w6archive')]:
        cols=columns(cohort,t);wanted=[x for x in ['idauniq','EiDateY','DVEiDateS','EIDatLaMM','EIDatLaYY'] if x in cols]
        if 'idauniq' not in wanted or 'EiDateY' not in wanted:continue
        e=query(cohort,'SELECT '+','.join('"'+x+'"' for x in wanted)+f' FROM {t}');e['id']=normalize_id(e.idauniq)
        assert not e.id.duplicated().any()
        records+=date_records(e,'id','EiDateY',seasoncol='DVEiDateS' if 'DVEiDateS' in e else None,source=t)
        AUDIT[cohort]['source_reviews'].append({'table':t,'matched_eligible_rows':int(e.id.isin(d.id).sum()),'precision':'year/season, not month'})
        if 'EIDatLaYY' in e and 'EIDatLaMM' in e:
            AUDIT[cohort]['source_reviews'].append(add_alive(d,e,'id','EIDatLaYY','EIDatLaMM',label=t+':deceased last ELSA interview'))
    d=combine_death_dates(d,records)
    return d

def main():
    for cohort,func in [('HRS',extract_hrs),('CHARLS',extract_charls),('ELSA',extract_elsa)]:
        d=func()
        AUDIT[cohort].update({'dated_or_interval_death_n':int(d.death_month_min.notna().sum()),
            'death_date_precision_counts':d.death_date_precision_new.value_counts().to_dict(),
            'new_death_calendar_conflicts':int(d.death_date_conflict_new.sum()),
            'confirmed_death_missing_usable_date_n':int((d.source_death_confirmed&d.death_month_min.isna()).sum()),
            'last_alive_beyond_12_months_n':int(d.last_observed_alive_month.gt(d.landmark_month+12).sum())})
        d.to_parquet(PRIVATE/f'{cohort}_one_year_linkage.parquet',index=False)
        print(json.dumps(json_safe({'cohort':cohort,**{k:v for k,v in AUDIT[cohort].items() if k not in ['source_reviews','roster_path','roster_sha256']}}),default=str),flush=True)
    (OUT/'source_date_audit.json').write_text(json.dumps(json_safe(AUDIT),ensure_ascii=False,indent=2,default=str),encoding='utf-8')
    (OUT/'source_queries.json').write_text(json.dumps(QUERIES,ensure_ascii=False,indent=2),encoding='utf-8')
    (PRIVATE/'DO_NOT_DISTRIBUTE.txt').write_text('Participant identifiers and individual date/linkage records. Exclude this directory from all publication/reproducibility archives.\n',encoding='utf-8')

if __name__=='__main__':main()
