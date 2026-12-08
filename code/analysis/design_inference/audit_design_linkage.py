"""Read-only design linkage audit; no outcome estimation or outcome-based selection."""
import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'
from pathlib import Path
import json, hashlib, datetime
DLL_HANDLES = [os.add_dll_directory('D:/<local-db>/.pixi/envs/default/Library/bin'),
               os.add_dll_directory('D:/<local-db>/.pixi/envs/default')]
import duckdb
import pandas as pd
import numpy as np
import pyreadstat

OUT = Path(__file__).resolve().parent
PROJECT = OUT.parents[2]
BASE = PROJECT/'v4_clinical_manuscript/02_analysis/bootstrap_raw.parquet'
HUB = Path('D:/<local-db>')
PRIVATE = OUT/'private'
PRIVATE.mkdir(exist_ok=True)

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def labels_from_stata(cohort, table, columns):
    manifest = json.loads((HUB/f'databases/{cohort}/source_manifest.json').read_text(encoding='utf-8'))
    record = next(x for x in reversed(manifest['records']) if x['view'] == table)
    path = Path(manifest['source_root'])/record['source']
    _, metadata = pyreadstat.read_dta(str(path), metadataonly=True)
    return {'table': table, 'source': str(path), 'source_size': path.stat().st_size,
            'variables': {x: {'label': metadata.column_names_to_labels.get(x),
                              'values': metadata.variable_value_labels.get(x)} for x in columns}}

def normalize_number(series):
    return pd.to_numeric(series, errors='coerce').astype('Int64').astype('string')

def main():
    base = pd.read_parquet(BASE, columns=['cohort','id','person_key'])
    assert len(base) == 19310 and base.person_key.is_unique
    records, provenance, queries, diagnostics = [], {}, {}, []
    for cohort in ['CHARLS','HRS','ELSA']:
        path = HUB/f'databases/{cohort}'/('charls_view.duckdb' if cohort == 'CHARLS' else f'{cohort}.duckdb')
        connection = duckdb.connect(str(path), read_only=True)
        if cohort == 'HRS':
            sql = 'select cast(cast(HHID||PN as bigint) as varchar) as id, HHID as household, STRATUM as stratum, SECU as psu from hrs_2022_tracker_trk2022tr_r'
            raw = connection.execute(sql).df()
            provenance[cohort] = {'database':str(path),'read_only':True,'table':'hrs_2022_tracker_trk2022tr_r',
                'labels': connection.execute("select * from variable_dictionary where table_name='hrs_2022_tracker_trk2022tr_r' and variable_name in ('HHID','PN','STRATUM','SECU')").df().to_dict('records'),
                'official_source':'https://hrs.isr.umich.edu/sites/default/files/new-user-guide/HRS-New-User-Guide-May-2025.pdf',
                'interpretation':'STRATUM and SECU are the public variance strata and two-per-stratum sampling-error computation units; HHID is the original household identifier. No survey weights introduced.'}
            raw['stratum'] = raw.stratum.where(raw.stratum.ne(99))
            raw['psu'] = raw.psu.where(raw.psu.isin([1,2]))
        elif cohort == 'ELSA':
            sql = 'select cast(idauniq as varchar) as id, hh4hhid as household, r4strat as stratum, r4clust as psu from harmonized__h_elsa_g3'
            raw = connection.execute(sql).df()
            original = connection.execute('select cast(idauniq as varchar) as id, idahhw4 from wave_standard__wave_4_elsa_data_v3').df()
            assert original.id.is_unique
            raw = raw.merge(original, on='id', how='left', validate='one_to_one')
            for col in ['household','stratum','psu']:
                raw[col] = pd.to_numeric(raw[col], errors='coerce').where(pd.to_numeric(raw[col], errors='coerce').gt(0))
            provenance[cohort] = {'database':str(path),'read_only':True,
                'harmonized':labels_from_stata(cohort,'harmonized__h_elsa_g3',['idauniq','hh4hhid','r4clust','r4strat']),
                'raw_household':labels_from_stata(cohort,'wave_standard__wave_4_elsa_data_v3',['idauniq','idahhw4']),
                'interpretation':'Wave4 household serial number is cross-checked against original core idahhw4; r4clust and r4strat label HSE clustering/stratification, whose completeness and actual variation are audited.'}
        else:
            sql = 'select cast(cast(ID as bigint) as varchar) as id, householdID as household, communityID as psu from wharm_hcharlsddatadta'
            raw = connection.execute(sql).df()
            raw['stratum'] = pd.NA
            provenance[cohort] = {'database':str(path),'read_only':True,'table':'wharm_hcharlsddatadta',
                'labels':connection.execute("select * from variable_labels where table_name='wharm_hcharlsddatadta' and column_name in ('ID','householdID','communityID')").df().to_dict('records'),
                'interpretation':'Original household and community identifiers; community covariance is an unstratified geographic cluster sensitivity, not a claim of recovered national sampling strata.'}
        queries[cohort] = sql
        assert raw.id.is_unique and raw.id.notna().all()
        raw['id'] = normalize_number(raw.id)
        for col in ['household','stratum','psu']:
            raw[col] = normalize_number(raw[col])
        src = base[base.cohort.eq(cohort)].copy()
        src['id'] = normalize_number(src.id)
        merged = src.merge(raw, on='id', how='left', validate='one_to_one', indicator=True)
        assert merged['_merge'].eq('both').all(), cohort
        merged['household_key'] = cohort+'|HH|'+merged.household
        # Missing strata are not silently substituted to support stratified inference.
        merged['psu_key'] = cohort+'|PSU|'+merged.stratum.fillna('UNSTRATIFIED')+'|'+merged.psu
        merged['stratum_key'] = cohort+'|STRAT|'+merged.stratum
        diag = {'cohort':cohort,'eligible_n':len(merged),'linked_n':int(merged['_merge'].eq('both').sum()),
                'household_missing_n':int(merged.household.isna().sum()),
                'households':int(merged.household.nunique()),'household_max_size':int(merged.groupby('household').size().max()),
                'households_with_multiple_eligible_people':int(merged.groupby('household').size().gt(1).sum()),
                'stratum_missing_n':int(merged.stratum.isna().sum()),'strata':int(merged.stratum.nunique()),
                'psu_missing_n':int(merged.psu.isna().sum()),'nested_psus':int(merged.psu_key.nunique()),
                'households_spanning_multiple_psus':int(merged.groupby('household').psu_key.nunique().gt(1).sum())}
        if cohort == 'ELSA':
            diag['raw_household_missing_n'] = int(merged.idahhw4.isna().sum())
            diag['harmonized_raw_household_mismatch_n'] = int(merged.household.ne(normalize_number(merged.idahhw4)).fillna(True).sum())
            assert diag['raw_household_missing_n'] == diag['harmonized_raw_household_mismatch_n'] == 0
        if diag['stratum_missing_n'] == diag['psu_missing_n'] == 0:
            counts = merged.groupby('stratum').psu.nunique()
            diag['psus_per_stratum_min'] = int(counts.min())
            diag['psus_per_stratum_max'] = int(counts.max())
            diag['singleton_strata'] = int(counts.eq(1).sum())
            diag['complete_eligible_design_df'] = int(counts.sum()-len(counts))
        diag['candidate_strata_unique']=diag['strata']
        diag['stratified_covariance_applicable']=cohort=='HRS'
        if cohort!='HRS':diag['strata']=0
        if cohort=='ELSA':
            diag['unused_candidate_strata_note']='Raw r4strat labels have2526unique values, but r4clust is missing; these are not asserted as2526usable design strata and are not used for covariance.'
        diagnostics.append(diag)
        records.append(merged[['person_key','cohort','id','household','stratum','psu','household_key','stratum_key','psu_key']])
        connection.close()
    links = pd.concat(records,ignore_index=True)
    assert links.person_key.is_unique and len(links)==19310
    links.to_parquet(PRIVATE/'primary_design_links.parquet',index=False)
    (OUT/'design_linkage_audit.json').write_text(json.dumps({'time_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'plan':'01_protocol/V6_STATISTICAL_STRENGTHENING_PLAN_EN.txt','base_sha256':sha(BASE),'private_link_sha256':sha(PRIVATE/'primary_design_links.parquet'),
        'source_provenance':provenance,'SQL':queries,'diagnostics':diagnostics,'no_outcome_estimates_examined':True},indent=2,ensure_ascii=False),encoding='utf-8')
    pd.DataFrame(diagnostics).to_csv(OUT/'design_linkage_counts.csv',index=False)
    print(json.dumps(diagnostics,indent=2))

if __name__=='__main__':
    main()
