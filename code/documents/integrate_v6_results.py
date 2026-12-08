"""Build V6 text and tables from frozen science plus the declared additions.

--draft permits the frozen 200-replicate intervals solely for internal layout work.
Final assembly requires all 1,000 new checkpoints and independently checked additions.
"""
from document_common import *
import argparse, hashlib, subprocess, sys, datetime

parser=argparse.ArgumentParser()
parser.add_argument('--draft',action='store_true')
args=parser.parse_args()
V5=ROOT.parent/'v5_editorial_refinement'
MORT=ROOT/'02_analysis/one_year_mortality'
DES=ROOT/'02_analysis/design_inference'
BOOT=ROOT/'02_analysis/joint_bootstrap/full'
subprocess.run([sys.executable,'-X','utf8',str(ROOT/'08_reproducibility/prepare_v6_editorial.py')],check=True)
main=load_json(MAN/'manuscript_revised_content.json')
supp=load_json(V5/'06_manuscript/supplementary_content.json')
secs={s['heading']:s['paragraphs'] for s in main['sections']}
tables={t['label']:t for t in supp['tables']}
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
stamp=datetime.datetime.now(datetime.timezone.utc).isoformat()
km=rows(MORT/'HRS_one_year_KM_estimates.csv')
primary=select(km,analysis='primary_interview_months')
bounds=rows(MORT/'one_year_identification_bounds.csv')
pooled_bounds=select(bounds,source='All three primary cohorts')
rate=float(primary['mortality_percent']);lo=float(primary['lower95_percent']);hi=float(primary['upper95_percent'])
kmn=int(primary['km_included_n']);excluded=int(primary['unresolved_known_deaths_excluded_n'])
deaths=int(primary['deaths_by_12_months'])
one_year=f'In the United States subset with adequate date ascertainment (n={kmn:,}), one-year mortality was {rate:.2f}% (95% confidence interval [CI] {lo:.2f}–{hi:.2f}).'
main['abstract']['Results']=main['abstract']['Results'].replace('95% confidence interval [CI]','95% CI').replace(
    '1,977 had ADL difficulty and 643 had died.', '1,977 had ADL difficulty and 643 had died. '+one_year)
secs['Methods'][2]+=(
    ' Separately, for one-year mortality reporting, we used Kaplan–Meier estimation with Greenwood log-log intervals in HRS participants with adequate date ascertainment. Complete-cohort identification bounds accounted for unresolved timing in all three sources; these bounds are not confidence intervals. The Supplementary Methods detail date sources, exclusions and month-resolution sensitivities.')

design=rows(DES/'design_contrasts.csv')
dm=load_json(DES/'design_inference_manifest.json')
assert dm['all_converged'] and dm['unique_mean_model_fits']==500
def dr(source,outcome,contrast,endpoint,method):
    return select(design,source=source,outcome=outcome,contrast=contrast,endpoint=endpoint,variance_method=method)
def ci(r):return f"{100*float(r['rd_lower']):.2f} to {100*float(r['rd_upper']):.2f}"
def dc(source,outcome,contrast,endpoint,method):
    r=dr(source,outcome,contrast,endpoint,method)
    return f"{100*float(r['rd_estimate']):.2f} points (95% CI {100*float(r['rd_lower']):.2f}–{100*float(r['rd_upper']):.2f})"
secs['Methods'][7]+=(
    ' Additional covariance sensitivities kept the fitted mean models and examined household clustering in the pooled and source-specific analyses, HRS stratified sampling units, and CHARLS communities. ELSA supported household clustering only. These analyses used finite-cluster degrees of freedom after multiple imputation and retained the original empirical targets; they did not introduce national survey weights (Supplementary Methods).')
new_design_sentence=(
    'Allowing for household clustering left the pooled good-health comparison at '+dc('Pooled','overall',PRIORITY[2],'adverse','household_CR1')+
    '; in HRS, accounting for its stratified sampling units gave '+dc('HRS','overall',PRIORITY[2],'adverse','HRS_stratified_SECU')+
    '. With household clustering, the dressing comparison between isolated grip decline and isolated weight loss remained supported after both multiplicity corrections; the bathing comparison between the isolated-decline groups and the good-health dressing comparison no longer passed false-discovery control. Full component and task comparisons appear in Tables S14A–S14C. ')
secs['Results'][-1]=secs['Results'][-1].replace('Detailed sensitivity estimates and diagnostics are provided in the Supplementary Material.',new_design_sentence+'Detailed sensitivity estimates and diagnostics are provided in the Supplementary Material.')
secs['Results'][5]=secs['Results'][5].replace(
    'Individual-task findings were less consistent and less precise within cohorts.',
    'Individual-task findings were less consistent and less precise within cohorts. The mortality difference between the isolated-decline groups was clearest in HRS and uncertain when HRS was omitted (difference −0.36 points; 95% CI −1.83 to 1.11).')
secs['Results'][0]+=(
    f' In the separate HRS one-year analysis, {kmn:,} of 10,764 participants contributed adequate date information ({deaths} deaths by month 12); {excluded} confirmed deaths had unresolved event timing or one-year survival status. Estimated mortality was {rate:.2f}% (95% CI {lo:.2f}–{hi:.2f}). The full three-cohort sample supported only identification bounds of {float(pooled_bounds["lower_identification_bound_percent"]):.2f}–{float(pooled_bounds["upper_identification_bound_percent"]):.2f}%, reflecting unresolved dates rather than sampling uncertainty (Tables S13A–S13B).')
secs['Discussion'][-2]+=(
    ' Incomplete or coarsened death dates also prevented a uniformly dated one-year mortality estimate for the full population. The HRS date-ascertained estimate and complete-sample bounds describe that uncertainty without changing the next-wave outcomes.')
for i,p in enumerate(secs['Discussion']):
    secs['Discussion'][i]=p.replace(
        'The small and inconsistent gains in supplementary prediction analyses do not establish an individual risk score.',
        'The small, inconsistent changes in predictive performance do not establish an individual risk score.')
main['submission_notes']={'cover_letter_reporting':[
    f'To address the journal’s one-year mortality reporting requirement, we audited death dates in all three primary cohorts. The abstract and Results report an HRS estimate from {kmn:,} participants with adequate date ascertainment ({rate:.2f}%; 95% CI {lo:.2f}–{hi:.2f}%). A uniform one-year estimate with a confidence interval for all 19,310 participants is not identifiable from the available CHARLS and ELSA dates. We therefore provide source-specific ascertainment, complete-cohort identification bounds and the remaining limitation in the Supporting Information. We ask the editors to consider this explicitly documented reporting arrangement.'
]}

def add_table(label,title,headers,data,notes,files):
    assert label not in tables
    t={'label':label,'title':title,'headers':headers,'rows':data,'notes':notes,'source_files':[str(p) for p in files]}
    supp['tables'].append(t);tables[label]=t
scenarios={'primary_interview_months':'Primary: deaths through month 12',
 'anniversary_month_deaths_after_horizon':'Anniversary-month deaths after horizon',
 'same_month_death_at_month_zero':'Same-month death assigned month 0',
 'same_month_death_at_month_one':'Same-month death assigned month 1'}
add_table('Table S13A','One-year mortality in the HRS (United States) date-ascertained sample',
 ['Timing convention','Included N','Deaths by month 12','Earlier censoring','Mortality, %','95% CI, %'],
 [[scenarios[r['analysis']],r['km_included_n'],r['deaths_by_12_months'],r['censored_before_12_months'],f"{float(r['mortality_percent']):.2f}",f"{float(r['lower95_percent']):.2f} to {float(r['upper95_percent']):.2f}"] for r in km],
 [f'The full eligible HRS denominator was 10,764. {excluded} confirmed deaths lacked sufficient interview-date information for the one-year analysis and were retained in the full-denominator bounds in Table S13B. Missing adjustment covariates did not exclude participants.',
  f'Kaplan–Meier mortality and Greenwood log-log confidence intervals are unweighted and assume non-informative censoring. Of the {primary["censored_before_12_months"]} earlier censoring records, {primary["zero_post_landmark_followup_n"]} had no post-landmark follow-up and were censored at zero rather than assumed alive through one year. The risk set immediately before month 12 contained {int(primary["at_risk_immediately_before_12_months"]):,} participants.',
  'The primary calendar-month convention includes month-12 deaths and assigns the single landmark-month death to 0.5 months. Assigning anniversary-month deaths after the horizon checks the unresolved within-month ordering. These estimates are not annualized next-wave risks or national mortality rates.'],
 [MORT/'HRS_one_year_KM_estimates.csv',MORT/'HRS_one_year_denominator_flow.csv',MORT/'HRS_KM_event_risk_sets.csv'])
evidence={'all_available_sources':'All available dates','interview_sources_only':'Interview sources','including_NDI_year_or_quarter':'Including NDI year/quarter','sample_count_weighted_identification_bounds':'All sources; sample counts'}
add_table('Table S13B','One-year mortality identification bounds in all eligible participants',
 ['Source','Date evidence','Eligible N','Definitely dead','Definitely alive','Unresolved','Bounds, %'],
 [[r['source'],evidence[r['analysis']],r['eligible_n'],r['definitely_dead_by_one_year_n'],r['definitely_alive_at_one_year_n'],r['unresolved_n'],f"{float(r['lower_identification_bound_percent']):.2f} to {float(r['upper_identification_bound_percent']):.2f}"] for r in bounds],
 ['Bounds are D/N to (D+U)/N, where D denotes definite death within one year and U unresolved one-year status. They describe missing dates, coarse date precision and unresolved source disagreements, not 95% confidence intervals. A lower bound of zero in CHARLS does not imply that no deaths occurred.',
  'All three sources use their complete eligible denominators. The combined row weights participants by sample counts and differs from the equal-cohort target of the main adjusted analyses. NDI denotes the National Death Index; public HRS NMONTH codes identify quarters, not months. The HRS all-source row also includes field-report upper bounds. An anniversary-month death remains unresolved because the within-month ordering is unavailable.'],
 [MORT/'one_year_identification_bounds.csv',MORT/'source_date_audit.json'])

method_name={'person_original':'Original person covariance','household_CR1':'Household covariance','HRS_stratified_SECU':'HRS strata/SECU','CHARLS_community_CR1':'CHARLS community'}
endpoint_label={'adl':'ADL difficulty','death':'Death','adverse':'Difficulty or death','one':'One difficulty','multiple':'≥2 difficulties'}
def extra(source,outcome,c,e):
    m={'CHARLS':'CHARLS_community_CR1','HRS':'HRS_stratified_SECU'}.get(source)
    return ci(dr(source,outcome,c,e,m)) if m else 'Not available'
design_notes=[
 'P1: grip decline alone versus weight loss alone. P2: combined decline versus weight loss alone. P3: combined decline versus stable weight/preserved grip within good self-rated health. RD, risk difference; pp, percentage points. All intervals are pointwise.',
 'Each row retains the original point estimate, fitted response weights, imputations and standardization target. Household covariance is available in all three cohorts and in the pooled model. The additional column uses HRS stratified sampling-error computation units (SECU) or CHARLS communities; ELSA has no usable sampling-unit field. There is no pooled original-survey-design estimate or national weighting.',
 'Cluster intervals combine 20 imputations with Barnard–Rubin degrees of freedom. The HRS complete-data degrees of freedom are 112 units minus 56 strata. Unstratified cluster covariance uses the CR1 finite-cluster correction. These checks condition on estimated weights and empirical targets.']
overall=[]
for source in ['Pooled','CHARLS','HRS','ELSA']:
    for c in PRIORITY:
        for e in ['adl','death','adverse']:
            r=dr(source,'overall',c,e,'person_original')
            overall.append(['Equal-cohort pooled' if source=='Pooled' else source_label(source),c[:2],endpoint_label[e],percent(r['rd_estimate']),ci(r),ci(dr(source,'overall',c,e,'household_CR1')),extra(source,'overall',c,e)])
add_table('Table S14A','Overall associations with household and available sampling-unit covariance',
 ['Source','Contrast','Component','RD, pp','Original 95% CI','Household 95% CI','Additional cluster 95% CI'],overall,design_notes,[DES/'design_contrasts.csv',DES/'design_linkage_counts.csv',DES/'outcome_cluster_support.csv'])
items=[]
for outcome in TASKS+['burden']:
    for c in PRIORITY:
        for e in (['one','multiple'] if outcome=='burden' else ['adl']):
            r=dr('Pooled',outcome,c,e,'person_original');h=dr('Pooled',outcome,c,e,'household_CR1')
            items.append([endpoint_label[e] if outcome=='burden' else TASK_LABELS[outcome],c[:2],percent(r['rd_estimate']),ci(r),ci(h),pvalue(h['BH15_q']) if outcome!='burden' else 'Not in family',pvalue(h['Holm15_p']) if outcome!='burden' else 'Not in family'])
add_table('Table S14B','Pooled activity and burden associations with household covariance',
 ['Activity / burden','Contrast','RD, pp','Original 95% CI','Household 95% CI','Household BH q','Household Holm P'],items,
 [design_notes[0],
  'Both columns use the same pooled mean model, 20 imputations, response weights and equal-cohort standardization target. Household covariance accounts for clustering within source-linked families and uses CR1 correction and Barnard–Rubin degrees of freedom. It conditions on fitted response weights and empirical targets. Source-specific sampling-unit checks are shown separately in Tables S14A and S14C.',
  'Multiplicity columns apply only to the fixed family of 15 item comparisons; burden remains secondary outside that family. These scalar cluster sensitivities do not replace the original joint cross-item profile test or constitute a survey-cluster profile test.'],[DES/'design_contrasts.csv'])
source_items=[]
for source in ['CHARLS','HRS','ELSA']:
    for outcome in TASKS:
        for c in PRIORITY:
            r=dr(source,outcome,c,'adl','person_original')
            source_items.append([source_label(source),TASK_LABELS[outcome],c[:2],percent(r['rd_estimate']),ci(r),ci(dr(source,outcome,c,'adl','household_CR1')),extra(source,outcome,c,'adl')])
add_table('Table S14C','Source-specific activity associations with cluster covariance',
 ['Source','Activity','Contrast','RD, pp','Original 95% CI','Household 95% CI','Additional cluster 95% CI'],source_items,
 design_notes+['Source-specific item mean models retain additive self-rated health to limit sparse-cell complexity. Pooled item models retain full objective-group/self-rated-health cells. Thus source rows are separate model estimates, not a decomposition of the pooled model. Complete risk ratios and adjusted P values are provided in the aggregate result file.'],[DES/'design_contrasts.csv'])

def paragraphs_from_report(path):
    text=Path(path).read_text(encoding='utf-8')
    return [p.strip() for p in re.split(r'\n\s*\n',text) if p.strip()][1:]
mort_methods=paragraphs_from_report(MORT/'ONE_YEAR_METHODS_EN.txt')
for i,p in enumerate(mort_methods):
    if 'Kaplan-Meier survival was' in p:
        remainder=p.split('An independent implementation',1)[1]
        mort_methods[i]='One-year mortality was estimated as one minus the Kaplan–Meier survival probability at 12 months. Pointwise 95% confidence intervals used Greenwood variance with a log-minus-log transformation. An independent implementation'+remainder+'{KaplanMeier1958}'
    if '2022 Tracker Final Version 1' in p:mort_methods[i]=p+'{HRSTracker2022Final2025}'
supp['sections'].append({'heading':'Supplementary methods 11. One-year mortality and date ascertainment','paragraphs':mort_methods})
design_methods=(DES/'DESIGN_METHODS_EN.txt').read_text(encoding='utf-8').strip().replace('m_h/(m_h-1)','mₕ/(mₕ−1)').replace('G/(G-1)*(n-1)/(n-k)','G/(G−1) × (n−1)/(n−k)').replace('G-1','G−1').replace('G-H','G−H')+'{BarnardRubin1999SmallSample}'
supp['sections'].append({'heading':'Supplementary methods 12. Household and available sampling-unit covariance','paragraphs':[
 design_methods,
 'The primary equal-cohort model was checked with household covariance; original-design checks were conducted within the sources that supplied usable units. CHARLS community identifiers do not reproduce every level of its sampling design, and ELSA household identifiers do not substitute for unavailable survey clusters. Original person-covariance estimates were independently reproduced before comparisons. Full source-specific overall, all five activities and pooled burden comparisons were retained, including imprecise and null results (Tables S14A–S14C). No new design-based cross-item profile test was claimed.',
 'These sensitivity analyses were added after the V5 readiness review. They preserve the original analytical population, fitted model specifications, priority comparisons and evidence hierarchy. They address correlation within observed clusters but not selection into repeated physical testing, missing-not-at-random follow-up, or all uncertainty in nuisance estimation.']})
supp['sections'][9]['paragraphs'].append('The V6 review added date-ascertainment checks for one-year mortality, household/available sampling-unit covariance sensitivities, and an extension of the shared-person bootstrap to 1,000 resamples. The protocol amendment is dated 8 November 2026 and followed inspection of the existing results. No original clinical comparison, cohort, endpoint or null finding was removed.')
supp['sections'][9]['paragraphs'].append('Figures were generated in Python 3.12.14 using Matplotlib 3.11.2 (Agg backend). NumPy 2.5.4 and pandas 3.1.0 supported data handling; Pillow 13.0.0 was used for RGB TIFF export. Plotting code, aggregate figure data and the environment record accompany the reproducibility package.')
mort_results=paragraphs_from_report(MORT/'ONE_YEAR_RESULTS_EN.txt')
supp['sections'].append({'heading':'Supplementary results. Death-date source audit','paragraphs':[
    p for p in mort_results if p.startswith(('The HRS roster included','The raw HRS exit audit','The CHARLS 2020 exit'))]})
supp['references'].extend(load_json(ROOT/'03_references/v6_added_methods_references.json'))
supp['references'].append({'id':'HRSTracker2022Final2025','authors_short':'Health and Retirement Study','title':'2022 Tracker Final Version 1.0: data description and usage','year':2025,'source_url':'https://hrsdata.isr.umich.edu/sites/default/files/documentation/data-descriptions/1765228614/trk22_DataDescription_Final_V1.pdf','verified_on':'2026-11-08','formatted_vancouver':'Health and Retirement Study. 2022 Tracker Final Version 1.0: data description and usage. Ann Arbor: University of Michigan; December 2025. Available from: https://hrsdata.isr.umich.edu/sites/default/files/documentation/data-descriptions/1765228614/trk22_DataDescription_Final_V1.pdf. Accessed November 8, 2026.'})

boot_path=BOOT if (BOOT/'summary.json').exists() else AN/'joint_bootstrap/full'
bs=load_json(boot_path/'summary.json')
complete=bs['B_success']==1000 and bs['B_failed']==0
if not args.draft:assert complete,bs
b=bs['B_success'];boot=rows(boot_path/'bootstrap_intervals.csv');profile=rows(boot_path/'bootstrap_profile_sensitivity.csv')
row_map={'Overall':'overall','Bathing':'bathing','Dressing':'dressing','Eating':'eating','Bed transfer':'transferring','Toileting':'toileting','Burden':'burden'}
end_map={'ADL difficulty':'adl','Death':'death','Difficulty or death':'adverse','Item difficulty':'adl','One difficulty':'one','≥2 difficulties':'multiple'}
for row in tables['Table S9A']['rows']:
    r=select(boot,outcome=row_map[row[0]],contrast=next(c for c in PRIORITY if c.startswith(row[1])),endpoint=end_map[row[2]])
    row[5]=f"{100*float(r['lower_rd']):.2f} to {100*float(r['upper_rd']):.2f}";row[6]=str(b)
tables['Table S9A']['notes'][0]=tables['Table S9A']['notes'][0].replace('200 source-stratified',f'{b:,} source-stratified')
for row in tables['Table S9B']['rows']:
    r=select(profile,contrast=next(c for c in PRIORITY if c.startswith(row[0])))
    # Output field names are verified against the frozen bootstrap implementation.
    row[3]=pvalue(r['p']);row[4]=pvalue(r['Holm3_p']);row[5]=str(b)
tables['Table S9B']['notes'][0]=tables['Table S9B']['notes'][0].replace('200-resample',f'{b:,}-resample')
for label in ['Table S9A','Table S9B']:
    tables[label]['source_files']=[str(boot_path/Path(p).name) if 'joint_bootstrap' in p else p for p in tables[label]['source_files']]
for row in tables['Table S12']['rows']:
    if row[0]=='Whole-procedure uncertainty':
        row[1]=f'Completed: {b:,}/{bs["B_requested"]:,} resamples; final summary verified' if complete else f'INTERNAL DRAFT: original {b} resamples; extension running'
        row[2]=row[2].replace('200 source-stratified',f'{b:,} source-stratified')
    if row[0]=='Complex-survey-weighted primary cohorts':row[2]+=' V6 separately checked household and available source sampling-unit covariance; this does not supply national sampling weights.'
tables['Table S12']['rows'] += [
 ['Household and available sampling-unit covariance','V6 addition completed','500 unchanged mean-model fits across 20 imputations; pooled/source household checks, HRS stratified units, CHARLS communities; ELSA household only. No survey-design profile test or national-weighted target claimed.'],
 ['One-year mortality reporting','V6 date audit and supplementary analysis completed','HRS date-ascertained Kaplan–Meier estimate plus all-source identification bounds; a complete three-source one-year estimate with 95% CI remains unidentified.']]
sm6=supp['sections'][5]['paragraphs']
sm6[0]=sm6[0].replace('The planned full run comprised 200','The V6 extension comprised '+f'{b:,}' if complete else 'The frozen analysis comprised 200').replace('4,200 planned fits',f'{bs["outcome_fits"]:,} planned fits')
sm6[1]=sm6[1].replace('With only 200 resamples and three imputations per resample, Monte Carlo variation is material.',f'The extension uses {b:,} resamples and three imputations per resample; Monte Carlo uncertainty is examined explicitly and remains relevant to borderline percentile limits.')
sm6[2]=f'The completed checkpoint summary records {b:,} successful resamples, {bs["B_failed"]} failed resamples, {bs["outcome_fits"]:,} outcome fits and {bs["fallback"]} stronger-penalty fallbacks. Original 20-imputation point estimates remain primary. Table S9 compares conditional and full-procedure uncertainty.'
secs['Methods'][6]=secs['Methods'][6].replace('(200 resamples; three imputations each)',f'({b:,} resamples; three imputations each)').replace('the smaller imputation count and limited resamples leave Monte Carlo uncertainty','the smaller imputation count and finite resampling leave Monte Carlo uncertainty')

if complete:
    mc=rows(BOOT.parent/'monte_carlo_quantile_audit.csv')
    def bootstrap_ci(outcome,contrast,endpoint):
        r=select(boot,outcome=outcome,contrast=contrast,endpoint=endpoint)
        return f"{100*float(r['lower_rd']):.2f} to {100*float(r['upper_rd']):.2f}".replace('-','−')
    death_tail=select(mc,outcome='overall',contrast=PRIORITY[0],endpoint='death',quantile='0.975')
    for outcome,c,e in [('overall',PRIORITY[2],'adverse'),('overall',PRIORITY[0],'adl'),('dressing',PRIORITY[0],'adl')]:
        assert float(select(boot,outcome=outcome,contrast=c,endpoint=e)['lower_rd'])>0
    new_boot_sentence=(
        'Full-procedure resampling supported the good-health comparison and the ADL and dressing differences between the isolated-decline groups (Figure S7). '
        'The mortality difference between the isolated-decline groups also remained below zero, with a 95% interval of '+bootstrap_ci('overall',PRIORITY[0],'death')+
        ' points; its upper limit was close to no difference. Some secondary component intervals included no difference (Table S9). Adding')
    old_boot_sentence='The full-procedure uncertainty analysis gave similar principal results (Figure S7), while adding'
    assert old_boot_sentence in secs['Results'][-1]
    additional=secs['Results'][-1].replace(old_boot_sentence,new_boot_sentence)
    pred_at=additional.index('Adding change histories')
    cluster_at=additional.index('Allowing for household clustering')
    secs['Results'][-1:]=[additional[:pred_at].strip(),additional[cluster_at:].strip(),additional[pred_at:cluster_at].strip()]
    sm6.append(
        'The V6 extension to 1,000 resamples was fixed in the dated strengthening plan before the additional runs. The first 200 checkpoints were reused after code, input and seed checks and exact reproduction of one earlier resample. The remaining procedure and three-imputation setting were unchanged. We assessed finite-resample uncertainty in both percentile limits using 95% binomial order-statistic Monte Carlo bands and compared the first and last 500 resamples. These bands quantify simulation error in an interval endpoint, not an additional confidence interval for the clinical effect. All 69 contrasts and 138 endpoint diagnostics were retained. This within-source person resampling is separate from the conditional household and sampling-unit covariance checks.')
    supp['sections'].append({'heading':'Supplementary results. Full-procedure interval precision','paragraphs':[
        'All 1,000 resamples completed successfully, with 21,000 outcome fits and no stronger-penalty fallback. The 95% percentile interval was '+bootstrap_ci('overall',PRIORITY[2],'adverse')+' percentage points for combined decline versus stable weight/preserved grip within good health. For isolated grip decline versus isolated weight loss, intervals were '+bootstrap_ci('overall',PRIORITY[0],'adl')+' for ADL difficulty, '+bootstrap_ci('dressing',PRIORITY[0],'adl')+' for dressing difficulty, and '+bootstrap_ci('overall',PRIORITY[0],'death')+' for death. All original 20-imputation estimates and conditional intervals remain unchanged.',
        re.sub(r'(?<!\w)-(?=\d)','−',f"For the mortality comparison, the upper percentile limit was {100*float(death_tail['estimate']):.3f} percentage points, with a finite-resample Monte Carlo band of {100*float(death_tail['MC_lower']):.3f} to {100*float(death_tail['MC_upper']):.3f}. The upper limits from the first and last 500 resamples were {100*float(death_tail['first500_quantile']):.3f} and {100*float(death_tail['last500_quantile']):.3f}, respectively. These values remained below zero but close to it. The mortality component remains secondary, and the source-omission analysis still limits a universal interpretation."),
        'Three of the 69 percentile intervals changed from excluding zero with 200 resamples to including it with 1,000: the overall ADL component for combined decline versus isolated weight loss ('+bootstrap_ci('overall',PRIORITY[1],'adl')+' percentage points), the corresponding derived any-difficulty contrast in the burden model ('+bootstrap_ci('burden',PRIORITY[1],'adl')+'), and the eating-difficulty-or-death contrast for isolated grip decline versus isolated weight loss ('+bootstrap_ci('eating',PRIORITY[0],'adverse')+'). The three priority composite comparisons and the isolated-grip versus isolated-weight ADL and dressing findings retained their previous interpretation. Complete comparisons and Monte Carlo diagnostics are retained in the aggregate reproducibility files.'
    ]})
main['v6_status']={'phase':'integrated_draft' if args.draft else 'integrated_final','new_analyses_integrated':not args.draft and complete,'scientific_scope_retained':True,'integrated_utc':stamp,'bootstrap_resamples':b}
supp['build_status'].update({'generated_utc':stamp,'ready_for_final_assembly':not args.draft and complete,'pending':['final bootstrap / numerical review'] if args.draft else [],'bootstrap':bs,'table_count':len(supp['tables']),'table_rows':{t['label']:len(t['rows']) for t in supp['tables']},'main_manuscript_untouched':False})
for t in supp['tables']:
    for p in t['source_files']:
        if Path(p).is_file():supp['source_hashes'][str(p)]=sha(p)
(MAN/'manuscript_revised_content.json').write_text(json.dumps(main,ensure_ascii=False,indent=2),encoding='utf-8')
(MAN/'supplementary_content.json').write_text(json.dumps(supp,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'mode':'draft' if args.draft else 'final','bootstrap':b,'tables':len(supp['tables']),'one_year_n':kmn},indent=2))
