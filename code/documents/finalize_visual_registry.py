"""Release a visual registry only when every final page has bound review evidence."""
from document_common import *
from PIL import Image
import hashlib,datetime

sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
plan=load_json(QA/'V6_FINAL_VISUAL_REVIEW_PLAN.json')
baseline=load_json(QA/'V6_REVIEWED_LAYOUT_BASELINE.json')
assert plan['baseline_sha256']==sha(QA/'V6_REVIEWED_LAYOUT_BASELINE.json')
direct={};review_files=[]
supp_baseline=next(d for d in baseline['documents'] if d['file']=='Supplementary_material.docx')
full_size={}
for name in ['V6_SUPP_FULLSIZE_EARLY_VISUAL_QA.json','V6_SUPP_FULLSIZE_MIDDLE_VISUAL_QA.json']:
    p=QA/name;data=load_json(p)
    assert data['status'] in ['PASS','PASS_FULLSIZE_EARLY_PAGES'] and data['docx_sha256']==supp_baseline['docx_sha256']
    for r in data['page_reviews']:
        assert r['status']=='PASS' and r['directly_viewed']
        old=next(x for x in supp_baseline['page_records'] if x['page']==r['page'])
        assert old['file_sha256']==r['png_sha256']
        full_size[r['page']]=r
    review_files.append({'file':name,'sha256':sha(p),'purpose':'Full-size direct review supplements early contact-sheet baseline'})
assert set(full_size)==set(range(1,46))
for name in ['V6_FINAL_MAIN_VISUAL_REVIEW.json','V6_FINAL_SUPP_EARLY_VISUAL_REVIEW.json',
             'V6_FINAL_SUPP_MIDDLE_VISUAL_REVIEW.json','V6_FINAL_SUPP_VISUAL_REVIEW.json']:
    p=QA/name;data=load_json(p);review_files.append({'file':name,'sha256':sha(p)})
    for d in data['documents']:
        assert sha(SUB/d['file'])==d['docx_sha256']
        for r in d['page_reviews']:
            assert r['status']=='PASS'
            direct[(d['file'],r['page'])]=(r,name)
documents=[];reviewed={};direct_count=0;reuse_count=0
for d in plan['documents']:
    source=SUB/d['file'];assert sha(source)==d['docx_sha256']
    folder=QA/('render_'+source.stem)
    assert (folder/'render_sha256.txt').read_text().strip()==sha(source)
    assert len(list(folder.glob('page-*.png')))==d['pages']
    pages=[]
    for r in d['page_records']:
        png=Path(r['image']);assert sha(png)==r['png_sha256']
        with Image.open(png) as im:pixel_hash=hashlib.sha256(im.convert('RGB').tobytes()).hexdigest()
        assert pixel_hash==r['pixel_sha256']
        if r['page'] in d['pages_needing_direct_review']:
            review,file=direct[(d['file'],r['page'])]
            assert review['png_sha256']==r['png_sha256']
            basis='Direct final-page inspection: '+file;direct_count+=1
        else:
            assert r['review_basis']=='exact full-page pixels match reviewed baseline'
            bd=next(x for x in baseline['documents'] if x['file']==d['file'])
            old=next(x for x in bd['page_records'] if x['page']==r['baseline_page'])
            assert old['pixel_sha256']==pixel_hash
            basis='Exact full-page pixel identity: V6_REVIEWED_LAYOUT_BASELINE.json';reuse_count+=1
        pages.append({'page':r['page'],'png_sha256':r['png_sha256'],'pixel_sha256':pixel_hash,'status':'PASS','review_basis':basis})
    reviewed[d['file']]=sha(source)
    documents.append({'file':d['file'],'docx_sha256':sha(source),'pages':pages,'all_pages_covered':True})
assert len(reviewed)==8
record={'status':'PASS','created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'reviewed_docx_hashes':reviewed,'documents':documents,'direct_final_page_reviews':direct_count,
        'pixel_identical_previously_reviewed_pages':reuse_count,'review_sources':review_files,
        'review_plan_sha256':sha(QA/'V6_FINAL_VISUAL_REVIEW_PLAN.json'),
        'scope':'Layout inspection with explicit pixel provenance; numerical evidence is checked separately.'}
(QA/'V6_DOCUMENT_VISUAL_QA.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
print(json.dumps({'status':record['status'],'documents':len(reviewed),'directly_reviewed':direct_count,'unchanged_reviewed_pages':reuse_count}))
