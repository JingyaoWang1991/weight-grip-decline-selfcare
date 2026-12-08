"""Initialize V6 presentation compliance from frozen V5; no analyses are run here."""
from pathlib import Path
import json,re
ROOT=Path(__file__).resolve().parent
V5=ROOT.parent.parent/'v5_editorial_refinement'/'04_figures'
s=(V5/'build_figures.py').read_text(encoding='utf-8')
def change(old,new):
    global s
    assert old in s,old
    s=s.replace(old,new)
change("ax.text(0,1.09,letter,", "ax.text(0,1.09,letter.lower(),")
change("fig.text(.035,.67,'B'", "fig.text(.035,.67,'b'")
change("'ABC'[j]", "'abc'[j]")
change("for ax,s,n in zip(axs,sources,names):", "for j,(ax,s,n) in enumerate(zip(axs,sources,names)):\n        ax.text(-.02,1.32,chr(97+j),transform=ax.transAxes,fontweight='bold',fontsize=11,va='bottom')")
change("for ax,s in zip(axs,sources):", "for j,(ax,s) in enumerate(zip(axs,sources)):\n        ax.text(-.02,1.19,chr(97+j),transform=ax.transAxes,fontweight='bold',fontsize=11,va='bottom')")
change("folder=NEW/'joint_bootstrap/full';check=folder/'summary.json'", "folder=VERSION/'02_analysis/joint_bootstrap/full';check=folder/'summary.json'")
change(".get('B_success')!=200", ".get('B_success')!=1000")
change("S7 withheld until all 200 bootstrap replicates complete", "S7 withheld until all 1000 bootstrap replicates complete")
change("b=read(folder/'bootstrap_intervals.csv');_,c=primary();overall=read(NEW/'main_contrasts.csv');rows=[]", "inputs[str(check)]=hashlib.sha256(check.read_bytes()).hexdigest()\n    b=read(folder/'bootstrap_intervals.csv');assert b.B.eq(1000).all();_,c=primary();overall=read(NEW/'main_contrasts.csv');rows=[]")
change("fn();print('Rendered',key,flush=True)","fn();print('Pending' if key=='S7' and not (ROOT/'publication/FigureS7_full_procedure_uncertainty.pdf').exists() else 'Rendered',key,flush=True)")
(ROOT/'build_figures.py').write_text(s,encoding='utf-8')
leg=(V5/'figure_legends_EN.txt').read_text(encoding='utf-8')
leg=re.sub(r'\(([A-E](?:[–, ]+[A-E])?)\)',lambda m:m.group(0).lower(),leg)
leg=leg.replace('panel D','panel d')
replacements={
'Standardized risks in CHARLS (China), HRS (United States) and ELSA (England).':'Standardized risks of difficulty in activities of daily living (ADLs) or death in CHARLS (China), HRS (United States) and ELSA (England).',
'Standardized estimates among good-health participants':'Standardized estimates of difficulty in activities of daily living (ADLs) or death among good-health participants',
'(a) Unadjusted task frequencies among observed survivors.':'(a) Unadjusted frequencies of difficulty in activities of daily living (ADLs) among observed survivors.',
'Jaccard similarity is the number with both difficulties':'For difficulties in activities of daily living (ADLs), Jaccard similarity is the number with both difficulties',
'200 source-stratified participant resamples':'1,000 source-stratified participant resamples',
'ADL/death components for grip versus weight':'components of difficulty in activities of daily living (ADLs) and death for grip versus weight',
'Held-out calibration for ADL difficulty or death':'Held-out calibration for difficulty in activities of daily living (ADLs) or death',
'Standardized risks in CHARLS (China), HRS (United States) and ELSA (England), for changes':'Standardized risks of difficulty in activities of daily living (ADLs) or death in CHARLS (China), HRS (United States) and ELSA (England), for changes'
}
for old,new in replacements.items():
    assert old in leg,old
    leg=leg.replace(old,new)
leg=leg.replace('Dual decline versus stable weight/preserved grip, with pointwise 95% confidence intervals. CHARLS','Dual decline versus stable weight/preserved grip, with pointwise 95% confidence intervals. Panels (a–e) follow the displayed cohort order. CHARLS')
leg=leg.replace('Complete observed survivors numbered 4,622 in CHARLS','Panels (a–c) follow cohort order. Complete observed survivors numbered 4,622 in CHARLS')
leg=leg.replace('Risk differences and pointwise 95% confidence intervals in CHARLS','Risk differences in percentage points and pointwise 95% confidence intervals in CHARLS')
leg=leg.replace('Dual decline versus stable weight/preserved grip, with pointwise 95% confidence intervals. Panels','Risk differences (RD; percentage points) for dual decline versus stable weight/preserved grip, with pointwise 95% confidence intervals. Panels')
leg=leg.replace('Primary whiskers are pointwise 95% confidence intervals;','Risk differences are in percentage points. Primary whiskers are pointwise 95% confidence intervals;')
leg=leg.replace('The final four rows use good-health participants.','Risk differences are in percentage points; the final four rows use good-health participants.')
leg=leg.replace('(d, e) Paired differences with 95% bootstrap intervals; higher AUC and lower Brier score favour M3.','(d, e) Paired differences in area under the receiver operating characteristic curve (AUC) and Brier score, with 95% bootstrap intervals; higher AUC and lower Brier score favour M3.')
(ROOT/'figure_legends_EN.txt').write_text(leg,encoding='utf-8')
style=json.loads((ROOT/'style.json').read_text(encoding='utf-8'))
style['note']=style['note'].replace('V5 editorial palette','V5 palette retained in V6')
style['panel_letter_case']='lowercase'
(ROOT/'style.json').write_text(json.dumps(style,indent=2,ensure_ascii=False),encoding='utf-8')
(ROOT/'V6_FIGURE_STATUS.json').write_text(json.dumps(dict(status='IN_PROGRESS',main_figures=4,supplementary_figures=9,pending=['Figure S7: 1000 completed bootstrap resamples'],analysis_recomputed_by_figure_script=False),indent=2),encoding='utf-8')
print('Initialized V6 compliance changes; S7 requires final B=1000 data')
