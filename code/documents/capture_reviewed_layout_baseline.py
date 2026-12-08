"""Bind already reviewed draft pages to pixels before the final numerical refresh.

This does not perform visual inspection. It reconciles the named human/agent
inspection records and refuses to carry forward an unreviewed page.
"""
from document_common import *
from PIL import Image
import hashlib,datetime

sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
output=QA/'V6_REVIEWED_LAYOUT_BASELINE.json'
assert not output.exists(), 'Keep the reviewed baseline frozen'
early=load_json(QA/'V6_DRAFT_SUPP_EARLY_VISUAL_QA.json')
revised=load_json(QA/'V6_DRAFT_SUPP_REVISED_VISUAL_QA.json')
late=load_json(QA/'V6_DRAFT_SUPP_LATE_VISUAL_QA.json')
main_review=load_json(ROOT/'04_figures/qa/V6_DRAFT_MAIN_VISUAL_QA_v2.json')
table_review=load_json(QA/'V6_MAIN_TABLES_VISUAL_QA.json')
early_pages={p['page']:p for p in early['pages']}
late_pages={p['page']:p for p in late['page_records']}
revised_hashes={p['page']:p['sha256'] for p in revised['baseline_all_page_sha256']}
direct=set(revised['directly_opened_pages'])
reused=set(revised['reused_byte_identical_pages'])
assert revised['all_three_previous_findings_resolved'] and not revised['remaining_findings']
assert main_review['status']=='PASS_DRAFT_LAYOUT'
documents=[]
for docx in sorted(SUB.glob('*.docx')):
    folder=QA/('render_'+docx.stem)
    assert (folder/'render_sha256.txt').read_text().strip()==sha(docx)
    imgs=sorted(folder.glob('page-*.png'),key=lambda p:int(p.stem.split('-')[-1]))
    records=[]
    for p in imgs:
        page=int(p.stem.split('-')[-1]);file_hash=sha(p)
        if docx.stem=='Supplementary_material':
            assert sha(docx)==revised['docx_sha256']
            assert file_hash==revised_hashes[page]
            if page in direct:
                basis='V6_DRAFT_SUPP_REVISED_VISUAL_QA.json: direct inspection'
            elif page in reused:
                assert file_hash==late_pages[page]['sha256']
                basis='V6_DRAFT_SUPP_LATE_VISUAL_QA.json: exact file identity, page accepted'
            else:
                assert page in early_pages and early_pages[page]['visually_reviewed']
                assert file_hash==early_pages[page]['png_sha256']
                basis='V6_DRAFT_SUPP_EARLY_VISUAL_QA.json: exact file identity'
        elif docx.stem.startswith('Table_'):
            rec=next(r for r in table_review['records'] if r['file']==docx.name)
            assert rec['directly_viewed'] and rec['status']=='PASS'
            assert sha(docx)==rec['docx_sha256'] and file_hash==rec['png_sha256']
            basis='V6_MAIN_TABLES_VISUAL_QA.json: direct inspection'
        else:
            review=main_review['documents'][docx.stem]
            assert review['all_pages_covered'] and sha(docx)==review['docx_sha256']
            rec=next(r for r in review['page_reviews'] if r['page']==page)
            assert rec['result']=='PASS' and file_hash==rec['file_sha256']
            basis='04_figures/qa/V6_DRAFT_MAIN_VISUAL_QA_v2.json: '+rec['review_basis']
        with Image.open(p) as im:
            rgb=im.convert('RGB');pixel_hash=hashlib.sha256(rgb.tobytes()).hexdigest();size=list(rgb.size)
        records.append({'page':page,'file_sha256':file_hash,'pixel_sha256':pixel_hash,'size_px':size,'accepted_review_provenance':basis})
    documents.append({'file':docx.name,'docx_sha256':sha(docx),'pages':len(records),'page_records':records})
record={'status':'PASS_REVIEWED_BASELINE','created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'scope':'Reviewed internal layout, prior to final 1000-resample updates; not a release approval',
        'all_pages_have_review_provenance':True,'documents':documents}
output.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'status':record['status'],'documents':len(documents),'pages':sum(d['pages'] for d in documents)}))
