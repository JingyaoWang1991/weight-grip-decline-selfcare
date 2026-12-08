"""Release gates for preserved scientific scope and completed V6 additions."""
from document_common import *
import hashlib,datetime
from pypdf import PdfReader

V5=ROOT.parent/'v5_editorial_refinement'
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
main=load_json(MAN/'manuscript_revised_content.json')
old=load_json(V5/'06_manuscript/manuscript_revised_content.json')
assert main['v6_status']['new_analyses_integrated']
assert main['v6_status']['scientific_scope_retained']
assert main['title']==old['title']
citations=lambda obj:set(re.findall(r'\{([A-Za-z][A-Za-z0-9_]+)\}',json.dumps(obj['sections']+obj['declarations'])))
assert citations(old).issubset(citations(main)), 'A V5 main reference was dropped'
audit=load_json(QA/'manuscript_format_and_citation_audit.json')
assert audit['abstract_words_excluding_headings']<=400 and audit['main_words']<=4500
assert audit['main_references']<=40 and audit['main_display_total']==7
assert not audit['scientific_placeholder_present']
for p in SUB.glob('Table_*.docx'):
    assert sha(p)==sha(V5/'07_submission'/p.name),'Main table values or format changed'

supp=load_json(MAN/'supplementary_content.json')
previous=load_json(V5/'06_manuscript/supplementary_content.json')
tables={t['label']:t for t in supp['tables']}
assert len(tables)==len(supp['tables'])
for t in previous['tables']:
    assert t['label'] in tables,'Original supplementary table omitted'
    if t['label'] not in ['Table S9A','Table S9B','Table S12']:
        assert tables[t['label']]['rows']==t['rows'],t['label']
assert len(tables)>len(previous['tables']),'New sensitivity/mortality tables not integrated'

bootstrap=load_json(ROOT/'02_analysis/joint_bootstrap/full/summary.json')
integration=load_json(QA/'V6_NUMERICAL_INTEGRATION_QA.json')
assert integration['status']=='PASS'
assert integration['bootstrap_successful_replicates']==1000
assert integration['bootstrap_failed_replicates']==0
assert integration['all_original_primary_estimates_retained']
assert integration['design_analysis_validated'] and integration['mortality_analysis_validated']
assert integration['no_individual_data_in_release']

fig=ROOT/'04_figures'
for ext in ['pdf','svg','tiff']:
    assert len(list((fig/'publication').glob('*.'+ext)))==13
fq=load_json(fig/'qa/FINAL_FIGURE_QA.json')
assert fq['status']=='PASS_COMPLETE_SET'
assert fq['n_figures']==13 and not fq['pending_figures']
figure_visual=load_json(fig/'qa/VISUAL_QA.json')
assert len(figure_visual['figures'])==13
for f in fq['figures']:
    p=fig/'publication'/(f['figure']+'.pdf')
    assert sha(p)==f['sha256'], 'Stale figure technical QA: '+f['figure']
    number=re.match(r'Figure(S?\d+)_',f['figure']).group(1)
    v=figure_visual['figures'][number]
    assert v['status']=='PASS' and v['pdf_sha256']==sha(p), 'Stale figure visual QA: '+f['figure']
legends=load_json(fig/'figure_legends.json')
assert len(legends)==13 and all(f['status']=='complete' for f in legends)

mechanical=load_json(QA/'document_mechanical_QA.json')
visual=load_json(QA/'V6_DOCUMENT_VISUAL_QA.json')
assert len(mechanical)==8 and visual['status']=='PASS'
for d in mechanical:
    assert sha(SUB/d['file'])==d['sha256']==visual['reviewed_docx_hashes'][d['file']]
    assert not d['outside_page_words']
    assert not d['sparse_pages_to_review'],d['file']
assembly=load_json(QA/'supporting_pdf_assembly.json')
assert sha(SUB/'Supporting_Information.pdf')==assembly['sha256']
assert assembly['status']=='PASS'
assert assembly['source_docx_sha256']==sha(SUB/'Supplementary_material.docx')
for segment in assembly['segments']:
    assert sha(segment['file'])==segment['sha256'], 'Stale supporting PDF segment: '+segment['file']
assert len(PdfReader(SUB/'Supporting_Information.pdf').pages)==assembly['pages']
assert len([s for s in assembly['segments'] if s['kind']=='supplementary_figure'])==9
result=dict(status='PASS',created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
            version='V6',scope_retained=True,primary_point_estimates_unchanged=True,
            main_format=audit,supplementary_tables=len(tables),figures=13,
            documents=[{k:d[k] for k in ['file','pages','sha256']} for d in mechanical],
            complete_supporting_pdf=assembly['sha256'],
            numerical_integration_sha256=sha(QA/'V6_NUMERICAL_INTEGRATION_QA.json'),
            author_fields_intentionally_pending=True,journal_submission_performed=False,
            residual_reporting_limitations=integration.get('residual_reporting_limitations',[]))
(QA/'FINAL_V6_QA.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:result[k] for k in ['status','version','scope_retained','supplementary_tables','figures']},indent=2))
