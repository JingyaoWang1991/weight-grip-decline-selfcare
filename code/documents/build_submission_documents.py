"""Build editable journal files; run with the bundled document Python runtime."""
from document_common import *
import argparse
parser=argparse.ArgumentParser();parser.add_argument('--allow-pending',action='store_true');args=parser.parse_args()
library={r['id']:r for r in load_json(ROOT/'03_references/verified_reference_library.json')}
data=load_json(MAN/'manuscript_revised_content.json')
if not args.allow_pending:
    assert data.get('v6_status',{}).get('new_analyses_integrated'), 'V6 results have not been integrated'
legends=load_json(ROOT/'04_figures/figure_legends.json')
alltext=json.dumps(data,ensure_ascii=False)
if not args.allow_pending:assert 'BOOTSTRAP_RESULT_PENDING' not in alltext
used=[]
def cite(text,prefix=''):
    def batch(m):
        keys=re.findall(r'\{([A-Za-z][A-Za-z0-9_]+)\}',m.group())
        nums=[]
        for key in keys:
            if key not in library:raise KeyError(key)
            if key not in used:used.append(key)
            nums.append(prefix+str(used.index(key)+1))
        return '['+', '.join(nums)+']'
    result=re.sub(r'(?:\{[A-Za-z][A-Za-z0-9_]+\})+',batch,text)
    return re.sub(r'([.;])(\[[S\d, ]+\])',lambda m:'\u00a0'+m.group(2)+m.group(1),result)
def body_paragraph(doc,text):
    p=paragraph(doc,text)
    # Run-in labels in Methods/Results use real bold text, not Markdown markers.
    first=text.split('. ',1)
    if len(first)==2 and first[0] in runin:
        p.clear();set_font(p.add_run(first[0]+'. '),12,True);set_font(p.add_run(first[1]),12)
    return p
runin={'Design and participants','Measurements','Outcomes','Adjustment and missing information','Estimation and priority comparisons','Exploratory analyses','Robustness and supporting cohorts','Participants and follow-up','Different functional and mortality associations','Dressing showed the clearest difference','Combined decline despite good perceived health','Daily activities despite good perceived health','Findings across cohorts','Additional analyses'}

doc=document('Weight and grip decline in later life',double=True,line_numbers=True)
heading(doc,data['title'],0)
paragraph(doc,'Original Article',size=11)
heading(doc,'Abstract')
for name,text in data['abstract'].items():
    p=doc.add_paragraph();set_font(p.add_run(name+': '),12,True);set_font(p.add_run(text),12)
    p.paragraph_format.line_spacing=1.5
    p.paragraph_format.space_after=Pt(6)
kp=paragraph(doc,'Keywords: '+ '; '.join(data['keywords']),size=11)
kp.paragraph_format.line_spacing=1.15
plain=[data['title'],'Abstract']+[k+': '+v for k,v in data['abstract'].items()]
for section_index,section in enumerate(data['sections']):
    h=heading(doc,section['heading'])
    if section_index==0:h.paragraph_format.page_break_before=True
    plain.append(section['heading'])
    for p in section['paragraphs']:
        if args.allow_pending:p=p.replace('{BOOTSTRAP_RESULT_PENDING}','[FULL-PROCEDURE BOOTSTRAP: FINAL RESULTS PENDING]')
        p=cite(p);body_paragraph(doc,p);plain.append(p)
heading(doc,'Acknowledgements and declarations')
for section in data['declarations']:
    heading(doc,section['heading'],2)
    for p in section['paragraphs']:p=cite(p);paragraph(doc,p);plain.append(section['heading']+': '+p)
heading(doc,'References').paragraph_format.page_break_before=True;plain.append('References')
for i,key in enumerate(used,1):
    p=paragraph(doc,f'{i}. '+reference_text(library[key]),size=11)
    p.paragraph_format.line_spacing=1.15;p.paragraph_format.space_after=Pt(7)
    p.paragraph_format.left_indent=Inches(.28);p.paragraph_format.first_line_indent=Inches(-.28)
    plain.append(f'{i}. '+reference_text(library[key]))
assert len(used)<=40
heading(doc,'Figure legends').paragraph_format.page_break_before=True
for fig in legends:
    if str(fig['number']).startswith('S'):continue
    p=doc.add_paragraph();set_font(p.add_run('Fig. '+str(fig['number'])),12,True);set_font(p.add_run(' '+fig['title'].rstrip('.')),12)
    p.paragraph_format.keep_with_next=True
    text=fig['legend'].rstrip('.');lp=paragraph(doc,text);lp.paragraph_format.line_spacing=1.15;lp.paragraph_format.keep_together=True;plain.append('Fig. '+str(fig['number'])+' '+fig['title']+'\n'+text)
save(doc,SUB/'Manuscript.docx')
(MAN/'Manuscript_EN.txt').write_text('\n\n'.join(plain),encoding='utf-8')
words=lambda x:len(re.findall(r"\S+",x))
audit={'title_words':words(data['title']),'title_characters':len(data['title']),'abstract_words_excluding_headings':words(' '.join(data['abstract'].values())), 'main_words':words(' '.join(p for s in data['sections'] for p in s['paragraphs'])), 'main_references':len(used),'main_figures':4,'main_tables':3,'main_display_total':7,'citation_order':used,'author_fields_intentionally_pending':True,'scientific_placeholder_present':'BOOTSTRAP_RESULT_PENDING' in alltext,'language_editing_statement_in_manuscript':True}
assert audit['title_words']<=15 and audit['title_characters']<=120 and audit['abstract_words_excluding_headings']<=400 and audit['main_words']<=4500
(QA/'manuscript_format_and_citation_audit.json').write_text(json.dumps(audit,indent=2),encoding='utf-8')

# A separate title page holds facts that the authors have explicitly chosen to fill later.
doc=document('P06 | Title page and declarations')
heading(doc,'Title page',0);paragraph(doc,data['title'],bold=True)
for label,text in [
 ('Article type','Original Article'),('Running title','Weight and grip decline in later life'),
 ('Authors and order','Jingyao Wang1,2*, Beien Zhang2,3*, Minghui Tang1,2*, Qin Wang5*, Junchen Zheng4, Xin Liu1,2, Siqi Zheng1,2, DongHua Yang6, Zhesheng Chen7, Jie Li1,2#. *These authors contributed equally to this work. #Corresponding author.'),
 ('Affiliations',"1Department of Breast Center, Cancer Hospital of Shantou University Medical College, Shantou, Guangdong 515031, China; 2Guangdong Engineering Research Center of AI-Powered Precision Cancer Diagnostics and Therapeutics (Proposed)/Guangdong Engineering Technology Research Center of AI-Powered Precision Cancer Diagnostics and Therapeutics, Cancer Hospital of Shantou University Medical College, Shantou, Guangdong 515031, China; 3Department of Science and Education, Cancer Hospital of Shantou University Medical College, Shantou, Guangdong 515031, China; 4School of Nursing, Jinan University, Guangzhou 510632, China; 5Department of Oral Surgery, Stomatological Hospital, Southern Medical University, Guangzhou 510280, China; 6New York College of Traditional Chinese Medicine, Mineola, NY 11501, USA; 7Department of Pharmaceutical Sciences, College of Pharmacy and Health Sciences, St John's University, Queens, NY 11439, USA."),
 ('Corresponding author','Jie Li, Cancer Hospital of Shantou University Medical College, 7 Raoping Road, Shantou, Guangdong 515031, China (affiliations 1 and 2). Email: jieli1@stu.edu.cn. Telephone: 0754-88555844. Fax: none. Jie Li is the single corresponding author entered in the submission system, as the journal permits only one corresponding author.'),
 ('ORCID identifiers','ORCID iDs are entered in the submission system for the corresponding and senior authors.'),
 ('Word counts',f"Abstract {audit['abstract_words_excluding_headings']}; main text {audit['main_words']} (excluding abstract, references, displays and declarations)"),
 ('Display items','4 main figures and 3 main tables; supplementary figures and tables supplied separately'),
 ('References',str(len(used))+' in main manuscript'),
 ('Keywords','; '.join(data['keywords']))]:
    heading(doc,label,2);paragraph(doc,text)
doc.add_page_break();heading(doc,'Author completion checklist')
for text in [
 'Complete author order, affiliations, correspondence and CRediT roles.',
 'Complete the source-specific original ethics/consent wording and the applicable institutional determination for this secondary analysis.',
 'Complete funding and competing-interest declarations for every author; confirm funder roles.',
 'Confirm cohort data-use acknowledgements, permissions and disclosure requirements.',
 'Insert the data-access and code/aggregate-result repository statement or DOI.',
 'Review the full analysis and manuscript, including the statement on generative artificial intelligence use; confirm accuracy and human accountability.',
 'Confirm that all authors approve the final version and that the work is not simultaneously submitted elsewhere; disclose related manuscripts and any preprint.',
 'Choose corresponding-author submission-system responses, licence and any open-access funding arrangements. No submission or licence acceptance has been performed.']:
    paragraph(doc,'☐ '+text,size=11)
note(doc,'These factual fields are intentionally left for the authors to complete before submission.')
save(doc,SUB/'Title_page_and_declarations.docx')

doc=document('P06 | Cover letter draft')
heading(doc,'Cover letter',0)
note(doc,'Author-completion draft. Replace bracketed fields and complete the confirmations below before sending.')
paragraph(doc,'[DATE]')
paragraph(doc,'Dear Editors of the Journal of Cachexia, Sarcopenia and Muscle,')
paragraph(doc,'Please consider our Original Article, “'+data['title']+'”, for publication in the Journal of Cachexia, Sarcopenia and Muscle.')
paragraph(doc,'An older patient may report good health despite losing weight or becoming weaker. Our study examines what these changes mean for subsequent self-care and survival in 19,310 adults aged 60 years or older from China, the United States and England. In secondary component comparisons, grip decline alone was associated with more daily-activity difficulty than weight loss alone, whereas weight loss alone was associated with higher mortality. The combined outcome did not clearly distinguish the two groups.')
paragraph(doc,'Among participants reporting good health, the adjusted risk of daily-activity difficulty or death was 14.72% with combined weight and grip decline and 8.79% with stable weight and preserved grip. Exploratory analyses identified dressing as the clearest functional distinction between grip decline alone and weight loss alone. We also examined bathing, eating, bed transfer and toileting, and whether difficulties occurred singly or together.')
paragraph(doc,'The findings address a common clinical uncertainty: how much reassurance a favourable health report provides when objective measurements have deteriorated. They connect repeated weight and grip measurements with activities that older adults value. Supporting analyses in European and Korean cohorts describe how the findings extend to different populations and definitions of functional impairment. This focus on muscle function, weight change and daily independence is directly relevant to the journal’s clinical readership.')
for p in data.get('submission_notes',{}).get('cover_letter_reporting',[]):
    paragraph(doc,p)
paragraph(doc,'The submission contains four main figures, three main tables and separate supplementary methods and results. Generative artificial intelligence tools were used only for language checking and English polishing of the manuscript, as stated in the manuscript disclosure. The authors’ ethics, funding, competing-interest and contribution statements will be completed before submission.')
paragraph(doc,'Sincerely,\nQin Wang, Department of Oral Surgery, Stomatological Hospital, Southern Medical University, South Jiangnan Road 366, Guangzhou 510280, China. Email: wangqin115@126.com.')
heading(doc,'Confirm before submission',2)
note(doc,'Confirm the following before submission: all authors approve the final version; the work is not under consideration elsewhere; no related manuscript or preprint is undisclosed; the ethics determination stated in the manuscript applies; funding and competing-interest statements are complete; equal-contribution is declared in the title page.')
save(doc,SUB/'Cover_letter.docx')

strobe=[
('1','Title and abstract','Title; structured Abstract','Design, source populations and adjusted absolute outcomes stated; title prioritizes the clinical question.'),
('2','Background/rationale','Introduction, paragraphs 1–3','Weight/grip discordance, perceived health and prior related work.'),
('3','Objectives','Introduction, paragraph 4','Original overall comparisons distinguished from post-result item extensions.'),
('4','Study design','Methods: Design and participants','First eligible longitudinal landmark; one record per person.'),
('5','Setting','Methods: Design and participants; Supplementary Methods','Source-specific years, measurements, timing and ascertainment.'),
('6','Participants','Methods: Design and participants; Fig. 1; Supplementary flow tables','Eligibility and follow-up rules; all eligible participants retained despite missing future outcomes; no matching.'),
('7','Variables','Methods: Measurements, Outcomes, Adjustment','Exposure definitions, five tasks, burden, mortality and covariates.'),
('8','Data sources/measurement','Methods; Supplementary harmonization tables','Source definitions and non-equivalence of support endpoints.'),
('9','Bias','Methods: missing information/robustness; Discussion limitations','Selection, measurement error, missingness assumptions, residual confounding and exploratory analyses.'),
('10','Study size','Methods: eligibility; Results: Participants; Fig. 1','All eligible available cohort participants; no prospective power-based sampling claim.'),
('11','Quantitative variables','Methods: Measurements; Supplementary sensitivity analyses','Operational change thresholds, age and earlier measurements; continuous sensitivity curves.'),
('12a','Statistical methods','Methods: Adjustment, Estimation and Exploratory analyses','Full models, adjustment, standardization and uncertainty estimation.'),
('12b','Subgroups/interactions','Methods: Estimation; Results: Combined decline despite good perceived health','Within-good-health target and formal overall interaction explicitly separated.'),
('12c','Missing data','Methods: Adjustment and missing information; Supplement','Covariate imputation, response weighting, unknown outcomes and sensitivity assumptions.'),
('12d','Loss to follow-up','Methods: Outcomes and weighting; Fig. 1; Tables 1/Supplement','Unknown outcomes retained in target; observation denominators and weights.'),
('12e','Sensitivity analyses','Methods: Robustness; Results final subsection; Supplement','Timing, thresholds, complete cases, unweighted models, missingness, original-design/household covariance and extended bootstrap.'),
('13','Participant numbers','Results: Participants; Fig. 1; Table 1; Supplement','Eligibility, known and unknown outcome states by source; first-eligible selection documented.'),
('14','Descriptive data','Table 1; Supplementary missingness and 12-cell tables','Age, sex, clinical covariates, measurement intervals, groups and missingness.'),
('15','Outcome data','Results; Fig. 1; Supplementary task frequencies','Known overall states, individual task observations and death counts.'),
('16','Main results','Results; Tables 2–3; Figs. 2–4','Adjusted absolute risks, differences and intervals; percentage-point units and multiplicity families.'),
('17','Other analyses','Supplementary Methods/results and figures','Supporting sources, sensitivity analyses, prediction and separately interpreted auxiliary designs.'),
('18','Key results','Discussion, first two paragraphs','Clinically distinct functional and mortality associations and good-health findings.'),
('19','Limitations','Discussion, limitations and cross-cohort paragraphs','Direction/extent of uncertainty discussed where estimable; no causal claim.'),
('20','Interpretation','Discussion','Exploratory item findings, negative interaction test and modest prediction gains retained.'),
('21','Generalisability','Discussion, cross-cohort paragraph','Equal-source target and differences in difficulty/dependence and documented-survivor selection.'),
('22','Funding','Manuscript: Funding; Title page/declarations','Author completion required; no funding statement invented.')]
doc=document('P06 | STROBE checklist',landscape=True)
heading(doc,'STROBE cohort reporting checklist',0)
note(doc,'Locations use stable section headings and display labels. This checklist records reporting locations; it is not a certification of study quality. Author-supplied declarations remain to be completed.')
table(doc,['Item','Reporting topic','Location in submission','Comment'],strobe,widths=[.45,1.4,3.0,4.1],size=10)
save(doc,SUB/'STROBE_checklist.docx')
print(json.dumps(audit,ensure_ascii=False,indent=2))
