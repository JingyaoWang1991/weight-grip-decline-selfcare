from pathlib import Path
import re,json,datetime
ROOT=Path(__file__).resolve().parent
p=ROOT/'figure_legends_EN.txt';text=p.read_text(encoding='utf-8')
text=re.sub(r'(?<=[A-Za-z])(?=\d)|(?<=\d)(?=[A-Za-z])',' ',text)
text=re.sub(r'Figure\s*S\s*(\d+)',r'Figure S\1',text)
text=re.sub(r'(?<=[a-zA-Z])\(([A-E](?:,[A-E])?)\)',r' (\1)',text)
text=re.sub(r'\(([A-E](?:,[A-E])?)\)(?=[a-zA-Z])',r'(\1) ',text)
text=re.sub(r'M ([0-3])\b',r'M\1',text)
text=re.sub(r'%(?=[A-Za-z])','% ',text)
text=text.replace('favourM','favour M').replace('panelDrefer','panel D refer')
text=text.replace('(A,B)','(A, B)').replace('(D,E)','(D, E)')
text=text.replace('4,622,9,125 and 2,888,respectively','4,622, 9,125 and 2,888, respectively')
p.write_text(text,encoding='utf-8')
mapping={'1':'Figure1_design_and_populations','2':'Figure2_overall_risk_profiles','3':'Figure3_task_specific_profiles','4':'Figure4_good_health_functional_burden','S1':'FigureS1_observed_tasks_and_ascertainment','S2':'FigureS2_joint_SRH_task_risks','S3':'FigureS3_all_priority_task_intervals','S4':'FigureS4_sources_good_health_support','S5':'FigureS5_task_cooccurrence','S6':'FigureS6_sensitivity_stability','S7':'FigureS7_full_procedure_uncertainty','S8':'FigureS8_strict_prediction_validation','S9':'FigureS9_continuous_change_profiles'}
records=[]
for section in re.split(r'\n\n(?=Figure )',text.strip()):
    header,body=section.split('\n',1);m=re.match(r'Figure (S?\d+)\. (.*)',header);assert m,header
    number,title=m.groups();stem=mapping[number]
    paths={ext:str(ROOT/'publication'/f'{stem}.{ext}') for ext in ['pdf','svg','tiff']};paths['preview']=str(ROOT/'preview'/f'{stem}.png')
    records.append(dict(number=number,label='Figure '+number,title=title,legend=body.strip(),files=paths,status='complete' if all(Path(p).exists() for p in paths.values()) else 'awaiting analysis output'))
(ROOT/'figure_legends.json').write_text(json.dumps(records,indent=2,ensure_ascii=False),encoding='utf-8')
(ROOT/'qa/figure_inventory.json').write_text(json.dumps(dict(updated_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),main_figures=4,records=records),indent=2,ensure_ascii=False),encoding='utf-8')
print('Inventory',len(records),'complete',sum(x['status']=='complete' for x in records))
