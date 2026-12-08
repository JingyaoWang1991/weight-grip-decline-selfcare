"""Reproduce the source-field search and metadata evidence; no individual data."""
from pathlib import Path
import json, re, hashlib
import pandas as pd
from extract_one_year_sources import query, OUT, HUB, REG, json_safe

def main():
    definitions=[]
    t='hrs_2022_tracker_trk2022tr_r'
    a=query('HRS',f"SELECT * FROM variable_dictionary WHERE table_name='{t}' AND (variable_name LIKE '%DEATH%' OR variable_name LIKE '%LASTALIVE%' OR variable_name LIKE '%KNOWNDECEASED%' OR variable_name IN ('NYEAR','NMONTH','NSCORE','EXDODSOURCE','VERSION'))")
    a.to_json(OUT/'HRS_Tracker_death_labels.json',orient='records',indent=2)
    definitions+=a.to_dict('records')
    a=query('CHARLS',"SELECT * FROM variable_labels WHERE regexp_matches(lower(var_label),'death|died|deceased|死亡|去世') OR regexp_matches(lower(column_name),'death|dyear|dmonth')")
    a.to_csv(OUT/'CHARLS_mortality_variable_search.csv',index=False,encoding='utf-8-sig')
    for t in ['w2020_exitmoduledta','w2020_sampleinfordta']:
        fields="'exb001_1','exb001_2','exb001_3','died','iyear','imonth'"
        definitions+=query('CHARLS',f"SELECT * FROM variable_labels WHERE table_name='{t}' AND column_name IN ({fields})").to_dict('records')
        definitions+=query('CHARLS',f"SELECT * FROM code_labels WHERE table_name='{t}' AND column_name IN ({fields})").to_dict('records')
    m=json.loads((HUB/'databases/ELSA/source_manifest.json').read_text(encoding='utf-8'))
    found=[];failures=[]
    for r in m['records']:
        p=Path(m['source_root'])/r['source']
        try:
            with pd.io.stata.StataReader(p,convert_categoricals=False) as sr:
                labels=sr.variable_labels()
                for name,label in labels.items():
                    if re.search(r'death|died|deceased|mortality',name+' '+str(label),re.I):
                        found.append({'table':r['view'],'column':name,'label':label,'source':str(p)})
                if r['view'] in ['wave_standard__h_elsa_eol_a2','wave_standard__elsa_endoflife_w6archive']:
                    vals=sr.value_labels()
                    for var in ['raxseason','raxyear','raxtiwy','raxtiwm','DVEiDateS','EiDateY','EIDatLaMM','EIDatLaYY']:
                        if var in labels:definitions.append({'cohort':'ELSA','table':r['view'],'variable':var,'label':labels[var],'value_labels':vals.get(var),'source':str(p)})
        except Exception as exc:failures.append({'table':r['view'],'error':repr(exc)})
    assert not failures,failures
    (OUT/'ELSA_mortality_variable_search.json').write_text(json.dumps(json_safe(found),ensure_ascii=False,indent=2),encoding='utf-8')
    (OUT/'source_variable_definitions.json').write_text(json.dumps(json_safe(definitions),ensure_ascii=False,indent=2,default=str),encoding='utf-8')
    summary={'ELSA_source_files_metadata_reviewed':len(m['records']),'ELSA_metadata_failures':failures,
       'HRS_release':'2022 Tracker Final Version 1, December 2025 (local VERSION=1)',
       'HRS_official_matching_release_documentation':'https://hrsdata.isr.umich.edu/sites/default/files/documentation/data-descriptions/1765228614/trk22_DataDescription_Final_V1.pdf',
       'CHARLS_official_2020_codebook':'https://charls.charlsdata.com/Public/ashelf/public/uploads/document/2020-charls-wave5/application/CHARLS_2020_Codebook.pdf',
       'ELSA_official_linkage_context':'https://www.elsa-project.ac.uk/linking-your-data',
       'critical_rules':['HRS NMONTH codes 1-4 denote calendar quarters. A missing quarter with a valid death year supplies year-only interval evidence.',
         'KNOWNDECEASEDSOURCE 3 is a field-activity report; source 4 date is imputed. Both can confirm death but neither supplies an exact death month here.',
         'LASTALIVESOURCE 1 respondent core, 2 spouse/partner report alive, 3 field-activity report alive, 4 imputed. Source 4 is excluded; none occurs in the selected HRS cohort.',
         'ELSA death season 1 winter Dec-Feb, 2 spring Mar-May, 3 summer Jun-Aug, 4 autumn Sep-Nov; winter is treated as the disjoint calendar-year set Jan/Feb/Dec.',
         'ELSA EOL interview year/month are not death year/month. Parent/spouse/child death dates are not substituted for respondent death.'],
       'data_access':'Local lawfully accessible sources only; no new restricted mortality linkage acquired.'}
    (OUT/'source_documentation.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'metadata_files_reviewed':len(m['records']),'failures':len(failures),'definition_records':len(definitions)}))

if __name__=='__main__':main()
