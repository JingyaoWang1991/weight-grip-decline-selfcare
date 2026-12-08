"""Render the actual assembled PDF and compare every page to its approved source.

Pixel identity supplements, and never replaces, the recorded visual inspection of
the final document/figure source pages. Final representative-page inspection is
recorded separately before assembly.status is promoted to PASS.
"""
from document_common import *
from PIL import Image,ImageOps,ImageDraw
from pypdf import PdfReader
import hashlib,subprocess,datetime

POPPLER=Path('C:/Users/pe/.cache/shared-runtimes/primary-runtime/dependencies/native/poppler/Library/bin/pdftoppm.exe')
folder=QA/'render_Supporting_Information';folder.mkdir(exist_ok=True)
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
assembly=load_json(QA/'supporting_pdf_assembly.json')
source_visual=load_json(QA/'V6_DOCUMENT_VISUAL_QA.json')
figure_visual=load_json(ROOT/'04_figures/qa/VISUAL_QA.json')
assert source_visual['status']=='PASS'
assert source_visual['reviewed_docx_hashes']['Supplementary_material.docx']==assembly['source_docx_sha256']
pdf=Path(assembly['file']);assert sha(pdf)==assembly['sha256']

def render(path,prefix):
    subprocess.run([str(POPPLER),'-r','100','-png',str(path),str(prefix)],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    files=sorted(prefix.parent.glob(prefix.name+'-*.png'),key=lambda p:int(p.stem.rsplit('-',1)[1]))
    assert len(files)==len(PdfReader(path).pages)
    return files

merged=render(pdf,folder/'assembled')
checks=[];offset=0
for i,segment in enumerate(assembly['segments']):
    source=Path(segment['file']);assert sha(source)==segment['sha256']
    if segment['kind']=='supplementary_figure':
        v=figure_visual['figures'][segment['figure']]
        assert v['status']=='PASS' and v['pdf_sha256']==sha(source)
    images=render(source,folder/f'source{i:02d}')
    for j,image in enumerate(images):
        with Image.open(image) as a, Image.open(merged[offset+j]) as b:
            a=a.convert('RGB');b=b.convert('RGB')
            assert a.size==b.size and a.tobytes()==b.tobytes(),(source,j+1,offset+j+1)
            ph=hashlib.sha256(b.tobytes()).hexdigest()
        checks.append({'output_page':offset+j+1,'source':str(source),'source_page':j+1,
                       'render_file':str(merged[offset+j]),'render_sha256':sha(merged[offset+j]),
                       'pixel_sha256':ph,'identical_to_approved_source':True})
    offset+=len(images)
assert offset==assembly['pages']==len(merged)
sample=[0,assembly['segments'][0]['pages']-1]+[s['output_page']-1 for s in assembly['segments'][1:]]
for start in range(0,len(sample),4):
    canvas=Image.new('RGB',(1800,2200),'#eeeeee');draw=ImageDraw.Draw(canvas)
    for k,idx in enumerate(sample[start:start+4]):
        with Image.open(merged[idx]) as im:thumb=ImageOps.contain(im.convert('RGB'),(880,1045))
        canvas.paste(thumb,((k%2)*900,(k//2)*1100+35))
        draw.text(((k%2)*900+8,(k//2)*1100+8),f'Assembled supporting PDF | page {idx+1}',fill='black')
    canvas.save(folder/f'assembled_review_{start//4+1}.png')
record={'status':'PASS_ALL_PAGES_PIXEL_IDENTICAL_TO_REVIEWED_SOURCES',
        'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'pdf_sha256':sha(pdf),'pages':len(checks),'renderer':str(POPPLER),'dpi':100,
        'checks':checks,'representative_pages_for_direct_review':[i+1 for i in sample]}
(QA/'supporting_pdf_pixel_verification.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
print(json.dumps({'status':record['status'],'pages':len(checks),'representative_pages':[i+1 for i in sample]}))
