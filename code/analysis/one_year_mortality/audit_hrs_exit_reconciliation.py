"""Check raw exit-interview date fields against consolidated Tracker dates."""
from pathlib import Path
import json
import pandas as pd
from extract_one_year_sources import query, clean, month_index, normalize_id, OUT, PRIVATE

def main():
    d=pd.read_parquet(PRIVATE/'HRS_one_year_linkage.parquet')
    meta=query('HRS',"SELECT table_name,variable_name,variable_label FROM variable_dictionary WHERE table_name LIKE '%exit%a_r' AND regexp_matches(upper(variable_label),'DATE OF DEATH.*(MONTH|YEAR)')")
    raw=[];table_rows=[]
    for table,g in meta.groupby('table_name'):
        month=g.loc[g.variable_label.str.upper().str.contains('MONTH'),'variable_name'].iloc[0]
        year=g.loc[g.variable_label.str.upper().str.contains('YEAR'),'variable_name'].iloc[0]
        a=query('HRS',f'SELECT cast(HHID||PN as bigint)::varchar id,"{year}" raw_year,"{month}" raw_month FROM "{table}"')
        a=a.loc[a.id.isin(d.id)].copy();a['raw_death_month_index']=month_index(a.raw_year,a.raw_month)
        a['source_table']=table
        raw.append(a)
        table_rows.append({'table':table,'year_field':year,'month_field':month,'matched_primary_n':len(a),'valid_raw_year_n':int(clean(a.raw_year,1990,2030).notna().sum()),'valid_raw_month_n':int(a.raw_death_month_index.notna().sum())})
    a=pd.concat(raw,ignore_index=True).merge(d[['id','landmark_month','last_observed_alive_month','tracker_death_month','state','year2','month2']],on='id',how='left',validate='many_to_one')
    a['raw_tracker_disagree']=a.raw_death_month_index.notna()&a.tracker_death_month.notna()&a.raw_death_month_index.ne(a.tracker_death_month)
    a['raw_precedes_confirmed_living']=a.raw_death_month_index.lt(a.last_observed_alive_month)
    a['raw_precedes_frozen_living_target']=a.raw_death_month_index.lt(month_index(a.year2,a.month2))&a.state.isin([0,1])
    a.to_parquet(PRIVATE/'HRS_raw_exit_date_reconciliation.parquet',index=False)
    pd.DataFrame(table_rows).to_csv(OUT/'HRS_raw_exit_table_coverage.csv',index=False)
    additional=a.loc[a.raw_death_month_index.notna()&a.tracker_death_month.isna()]
    summary={'raw_exit_tables_reviewed':len(table_rows),'matched_primary_records':len(a),'unique_primary_people_matched':a.id.nunique(),
        'raw_tracker_month_disagreement_records':int(a.raw_tracker_disagree.sum()),
        'raw_tracker_month_disagreement_unique_people':int(a.loc[a.raw_tracker_disagree,'id'].nunique()),
        'raw_month_available_but_Tracker_EX_month_missing_n':int(additional.id.nunique()),
        'additional_raw_months_preceding_confirmed_living_n':int(additional.raw_precedes_confirmed_living.sum()),
        'usable_additional_raw_months_n':int((~additional.raw_precedes_confirmed_living).sum()),
        'raw_death_before_landmark_n':int(a.raw_death_month_index.lt(a.landmark_month).sum()),
        'raw_dates_preceding_frozen_living_target_n':int(a.raw_precedes_frozen_living_target.sum()),
        'raw_tracker_disagreement_with_raw_before_living_n':int((a.raw_tracker_disagree&a.raw_precedes_confirmed_living).sum()),
        'raw_tracker_disagreement_both_dates_after_one_year_n':int((a.raw_tracker_disagree&a.raw_death_month_index.gt(a.landmark_month+12)&a.tracker_death_month.gt(a.landmark_month+12)).sum()),
        'interpretation':'All 24 potentially additional raw dates contradict subsequent confirmed living evidence and are not usable replacements. Two raw/Tracker month differences both occur after the one-year horizon (one raw date also contradicts later living). Consolidated Tracker dates remain the prespecified interview source; individual discrepancies are retained privately. These raw date errors do not overturn confirmed main-study living interviews.'}
    (OUT/'HRS_raw_exit_reconciliation.json').write_text(json.dumps(summary,indent=2,default=int),encoding='utf-8')
    print(json.dumps(summary,default=int))

if __name__=='__main__':main()
