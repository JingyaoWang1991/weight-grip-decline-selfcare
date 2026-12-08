"""Mechanical proof checks plus page contact sheets for complete visual review."""
from document_common import *
from pypdf import PdfReader
from PIL import Image,ImageOps,ImageDraw
import hashlib,pdfplumber
records=[]
for source in sorted(SUB.glob('*.docx')):
    folder=QA/('render_'+source.stem);pdf=folder/(source.stem+'.pdf')
    assert pdf.exists(),pdf
    assert (folder/'render_sha256.txt').read_text()==hashlib.sha256(source.read_bytes()).hexdigest(),f'Stale render: {source}'
    reader=PdfReader(pdf);texts=[p.extract_text() for p in reader.pages]
    sparse=[i+1 for i,t in enumerate(texts) if len(t.split())<35]
    outside=[]
    with pdfplumber.open(pdf) as pp:
        for i,page in enumerate(pp.pages,1):
            for word in page.extract_words():
                if word['x0']<0 or word['top']<0 or word['x1']>page.width+.5 or word['bottom']>page.height+.5:outside.append((i,word['text']))
    assert not outside,(source,outside)
    assert not any(s in '\n'.join(texts) for s in ['BOOTSTRAP_RESULT_PENDING','FINAL RESULTS PENDING','{Cite','{BOOTSTRAP'])
    images=sorted(folder.glob('page-*.png'),key=lambda p:int(p.stem.split('-')[-1]));assert len(images)==len(texts)
    for start in range(0,len(images),4):
        canvas=Image.new('RGB',(1800,2400),'#cccccc');draw=ImageDraw.Draw(canvas)
        for i,p in enumerate(images[start:start+4]):
            canvas.paste(ImageOps.contain(Image.open(p),(895,1165)),((i%2)*900,(i//2)*1200+25))
            draw.text(((i%2)*900+8,(i//2)*1200+6),source.stem+' | '+p.stem,fill='black')
        canvas.save(folder/f'contact_{start+1:03d}.png')
    rec={'file':source.name,'pages':len(texts),'sparse_pages_to_review':sparse,'outside_page_words':outside,'sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'page_starts':[{'page':i+1,'words':len(t.split()),'text_start':' '.join(t.split())[:200]} for i,t in enumerate(texts)]}
    records.append(rec)
    print(source.name,len(texts),'pages; sparse',sparse,flush=True)
    (folder/'extracted_text.txt').write_text('\n\n'.join(f'PAGE {i+1}\n{t}' for i,t in enumerate(texts)),encoding='utf-8')
(QA/'document_mechanical_QA.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')
