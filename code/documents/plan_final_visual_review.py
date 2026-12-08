"""List final pages needing inspection; only exact full-page pixels carry forward."""
from document_common import *
from PIL import Image
import hashlib,datetime

sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
baseline=load_json(QA/'V6_REVIEWED_LAYOUT_BASELINE.json')
assert baseline['status']=='PASS_REVIEWED_BASELINE'
prior={d['file']:d for d in baseline['documents']}
documents=[]
for p in sorted(SUB.glob('*.docx')):
    folder=QA/('render_'+p.stem)
    assert (folder/'render_sha256.txt').read_text().strip()==sha(p)
    old_pixels={r['pixel_sha256']:r for r in prior[p.name]['page_records']}
    records=[];needs=[]
    for image in sorted(folder.glob('page-*.png'),key=lambda q:int(q.stem.split('-')[-1])):
        page=int(image.stem.split('-')[-1])
        with Image.open(image) as im:
            rgb=im.convert('RGB');pixels=hashlib.sha256(rgb.tobytes()).hexdigest()
        match=old_pixels.get(pixels)
        rec={'page':page,'image':str(image),'png_sha256':sha(image),'pixel_sha256':pixels,
             'review_basis':'exact full-page pixels match reviewed baseline' if match else 'pending direct visual review'}
        if match:rec['baseline_page']=match['page'];rec['baseline_docx_sha256']=prior[p.name]['docx_sha256']
        else:needs.append(page)
        records.append(rec)
    documents.append({'file':p.name,'docx_sha256':sha(p),'pages':len(records),'pages_needing_direct_review':needs,'page_records':records})
record={'status':'FINAL_REVIEW_PLAN','created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'baseline_sha256':sha(QA/'V6_REVIEWED_LAYOUT_BASELINE.json'),'documents':documents}
(QA/'V6_FINAL_VISUAL_REVIEW_PLAN.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
print(json.dumps({d['file']:d['pages_needing_direct_review'] for d in documents},indent=2))
