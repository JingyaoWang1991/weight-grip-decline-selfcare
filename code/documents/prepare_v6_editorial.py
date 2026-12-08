"""Apply limited editorial changes while retaining every V5 scientific comparison."""
from pathlib import Path
import json, hashlib

ROOT=Path(__file__).resolve().parents[1]
V5=ROOT.parent/'v5_editorial_refinement'
path=V5/'06_manuscript/manuscript_revised_content.json'
data=json.loads(path.read_text(encoding='utf-8'))

data['abstract']['Results']=data['abstract']['Results'].replace(
    'Grip decline with stable weight was associated with more ADL difficulty',
    'In secondary component analyses, grip decline with stable weight was associated with more ADL difficulty')
data['abstract']['Methods']=data['abstract']['Methods'].replace(
    'All were initially without difficulty in five basic activities of daily living (ADLs).',
    'All were free of difficulty in five basic activities of daily living (ADLs) at the second assessment.')

sections={s['heading']:s for s in data['sections']}
results=sections['Results']['paragraphs']
assert len(results)==7
good=results[3].replace(
    'The association within good health therefore does not show that combined decline is uniquely harmful in people who feel well.',
    'The within-good-health association does not establish a larger effect in people who feel well. Table 2 and Figure 2 show the overall comparisons and their components.')
function=results[1].replace('Compared with weight loss alone,', 'In secondary component analyses, compared with weight loss alone,', 1)
function=function.replace(' Table 2 and Figure 2 show these comparisons and their components.','')
burden='Daily activities despite good perceived health. '+results[4]
extra=results[6].replace(
    'added change histories produced only small, source-dependent improvements in prediction',
    'adding change histories to current measurements produced small and inconsistent changes in predictive performance across cohorts and weighting approaches')
sections['Results']['paragraphs']=[results[0],good,function,results[2],burden,results[5],extra]

# The existing clinical interpretation is retained. Make the incremental contribution explicit.
discussion=sections['Discussion']['paragraphs']
discussion[0]=( "Combined weight and grip decline was associated with greater subsequent risk of difficulty or death even among older adults reporting good health. This included a greater burden of multiple difficulties. In secondary component comparisons, grip decline alone was associated with more activity difficulty than weight loss alone, whereas weight loss alone was associated with higher mortality. Dressing showed the clearest functional difference. Combined decline was not consistently the group with the most functional difficulty. The findings support reading weight and grip histories together, alongside the patient's account of everyday function.")
discussion[1]=discussion[1].replace(
    'although its components differed.',
    'although its components differed. These probabilities reflect both function and survival to the assessment; difficulties occurring before death were not observed.')
discussion[2]=discussion[2].replace(
    'Dressing was the most secure finding for that comparison.',
    'Dressing showed the clearest difference after adjustment for multiple comparisons.')
discussion[5]=discussion[5].replace(
    'In practice, an unexpected fall in weight or grip could prompt confirmation of the measurement and a more specific conversation about appetite, illness, activity and self-care.',
    'These results give a concrete reason to review measured change alongside the patient\'s account of health. An unexpected fall in weight or grip could prompt confirmation of the measurement and a focused review of appetite, illness, activity and self-care.')
discussion[5]=discussion[5].replace(
    'Asking whether dressing takes longer or bathing has become difficult may make the functional review more concrete.',
    'A fall in grip with stable weight may prompt specific questions about dressing and bathing; weight loss warrants attention to appetite and underlying illness even when grip has been preserved. Combined decline remains a reason for review when the patient reports good health.')
discussion[6]=discussion[6].replace(
    'The limited improvement in supplementary prediction analyses also argues against using these findings as an individual risk score.',
    'The small and inconsistent gains in supplementary prediction analyses do not establish an individual risk score. The association findings provide a basis for focused questions about changes in self-care.')
discussion[-1]=discussion[-1].replace(
    'Changes in weight and grip can identify different functional and mortality concerns even when an older person feels well.',
    'Combined weight and grip decline was associated with greater risk of later difficulty or death even among older adults who reported good health. Weight loss alone and grip decline alone had different associations with the two components.')

data['v6_status']={'phase':'editorial_preparation','new_analyses_integrated':False,'scientific_scope_retained':True}
out=ROOT/'06_manuscript/manuscript_revised_content.json'
out.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
audit={'source_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
       'output_sha256':hashlib.sha256(out.read_bytes()).hexdigest(),
       'scientific_comparisons_removed':[],
       'changes':['Good-health overall findings precede component and exploratory task results, retaining numerical figure citation order.',
                  'Secondary component status made explicit without deleting effects or uncertainty.',
                  'Prediction wording acknowledges both small gains and deterioration across settings.',
                  'Clinical assessment relevance explained without claiming tested patient benefit.'],
       'pending':['one-year mortality audit/estimates','design and household covariance checks','1000-replicate bootstrap']}
(ROOT/'05_quality/editorial_preparation_audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
print('Prepared V6 clinical narrative; numerical updates pending.')
