"""Assemble the submission's complete supporting PDF with vector figures retained."""
from pathlib import Path
import hashlib,json
from pypdf import PdfReader,PdfWriter

ROOT=Path(__file__).resolve().parents[1]
SUB=ROOT/'07_submission';QA=ROOT/'05_quality'
source=QA/'render_Supplementary_material/Supplementary_material.pdf'
docx=SUB/'Supplementary_material.docx'
stamp=source.parent/'render_sha256.txt'
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert source.exists() and stamp.read_text().strip()==sha(docx), 'Stale supplementary render'
legends=json.loads((ROOT/'04_figures/figure_legends.json').read_text(encoding='utf-8'))
figures=[f for f in legends if str(f['number']).startswith('S')]
assert len(figures)==9
writer=PdfWriter();writer.append(str(source))
segments=[dict(kind='supplementary_text',file=str(source),sha256=sha(source),pages=len(PdfReader(source).pages))]
offset=segments[0]['pages']
for f in figures:
    prefix='Figure'+str(f['number'])+'_'
    found=list((ROOT/'04_figures/publication').glob(prefix+'*.pdf'))
    assert len(found)==1,(prefix,found)
    p=found[0];reader=PdfReader(p)
    assert len(reader.pages)==1
    writer.append(str(p),outline_item='Fig. '+str(f['number'])+' '+f['title'])
    segments.append(dict(kind='supplementary_figure',figure=str(f['number']),file=str(p),sha256=sha(p),pages=1,output_page=offset+1))
    offset+=1
title=json.loads((ROOT/'06_manuscript/manuscript_revised_content.json').read_text(encoding='utf-8'))['title']
writer.add_metadata({'/Title':title+' — Supporting Information','/Subject':'Journal of Cachexia, Sarcopenia and Muscle','/Author':'Jingyao Wang; Beien Zhang; Minghui Tang; Junchen Zheng; Xin Liu; Siqi Zheng; DongHua Yang; Zhesheng Chen; Jie Li; Qin Wang','/Creator':'P06 V6; Word/LibreOffice and Matplotlib; assembled with pypdf'})
output=SUB/'Supporting_Information.pdf'
with output.open('wb') as handle:writer.write(handle)
reader=PdfReader(output)
assert len(reader.pages)==offset
assert 'Journal of Cachexia' in reader.pages[0].extract_text()
record=dict(status='ASSEMBLED_PENDING_VISUAL_REVIEW',file=str(output),sha256=sha(output),pages=offset,segments=segments,
            source_docx_sha256=sha(docx),author_fields_intentionally_pending=True,
            note='Final submission PDF contains all text, tables, references, legends and nine vector supplementary figures. Each source segment requires final visual QA; merging preserves its page contents.')
(QA/'supporting_pdf_assembly.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'file':str(output),'pages':offset,'sha256':sha(output)},indent=2))
