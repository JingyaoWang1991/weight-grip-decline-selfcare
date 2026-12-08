"""Journal document helpers; execute with the bundled document runtime."""
from pathlib import Path
import csv,json,re,math
from docx import Document
from docx.shared import Inches,Pt,RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT,WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.section import WD_ORIENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
ROOT=Path(__file__).resolve().parents[1]
MAN=ROOT/'06_manuscript';SUB=ROOT/'07_submission';QA=ROOT/'05_quality'
for p in [MAN,SUB,QA]:p.mkdir(exist_ok=True)
AN=ROOT.parent/'v4_clinical_manuscript/02_analysis';OLD=ROOT.parent/'v3_clinical_rebuild';EXT=OLD/'09_item_ADL_exploration'
COUNTRIES={'CHARLS':'China','HRS':'United States','ELSA':'England','SHARE':'13 European countries','KLOSA':'South Korea','MHAS':'Mexico','CLHLS':'China','NHANES':'United States'}
ORDER=['CHARLS','HRS','ELSA','SHARE','KLOSA','MHAS','CLHLS','NHANES']
TASKS=['bathing','dressing','eating','transferring','toileting']
TASK_LABELS=dict(zip(TASKS,['Bathing','Dressing','Eating','Getting in/out of bed','Toileting']))
GROUP_LABELS={'Stable_preserved':'Stable weight / preserved grip','Loss_preserved':'Weight loss only','Stable_decline':'Grip decline only','Loss_decline':'Dual decline','Gain_preserved':'Weight gain / preserved grip','Gain_decline':'Weight gain / grip decline'}
PRIORITY=['P1_grip_vs_weight','P2_dual_vs_weight','P3_good_dual_vs_stable']
PRIORITY_LABELS=dict(zip(PRIORITY,['Grip decline only vs weight loss only','Dual decline vs weight loss only','Dual decline vs stable / preserved within good health']))
def load_json(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def rows(p):
    with Path(p).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def source_label(s):return ('KLoSA' if s=='KLOSA' else s)+' ('+COUNTRIES[s]+')'
def number(v,dec=2):return f'{float(v):.{dec}f}'
def percent(v,dec=2):return number(float(v)*100,dec)
def interval(row,prefix='rd',scale=100,dec=2):
    return f'{float(row[prefix+"_estimate"])*scale:.{dec}f} ({float(row[prefix+"_lower"])*scale:.{dec}f} to {float(row[prefix+"_upper"])*scale:.{dec}f})'
def pvalue(x):
    try:z=float(x)
    except (ValueError,TypeError):return '—'
    if not math.isfinite(z):return '—'
    return '<0.001' if z<.001 else f'{z:.4f}'
def select(data,**keys):
    match=[r for r in data if all(str(r.get(k))==str(v) for k,v in keys.items())]
    if len(match)!=1:raise ValueError((keys,len(match)))
    return match[0]
def set_font(run,size=12,bold=None):
    run.font.name='Times New Roman';run.font.size=Pt(size);run.font.color.rgb=RGBColor(0,0,0)
    if bold is not None:run.bold=bold
    rpr=run._element.get_or_add_rPr();fonts=rpr.rFonts
    if fonts is not None:
        for a in ['ascii','hAnsi','cs']:fonts.set(qn('w:'+a),'Times New Roman')
        fonts.set(qn('w:eastAsia'),'SimSun')
        for a in ['asciiTheme','hAnsiTheme','eastAsiaTheme','cstheme']:
            if qn('w:'+a) in fonts.attrib:del fonts.attrib[qn('w:'+a)]
    color=rpr.find(qn('w:color'))
    if color is not None:
        for a in ['themeColor','themeTint','themeShade']:
            if qn('w:'+a) in color.attrib:del color.attrib[qn('w:'+a)]
def document(short_title,landscape=False,double=False,line_numbers=False):
    d=Document();sec=d.sections[0]
    sec.page_width=Inches(8.27);sec.page_height=Inches(11.69)
    if landscape:sec.orientation=WD_ORIENT.LANDSCAPE;sec.page_width,sec.page_height=sec.page_height,sec.page_width
    sec.top_margin=sec.bottom_margin=Inches(.8);sec.left_margin=sec.right_margin=Inches(.85)
    sec.header_distance=sec.footer_distance=Inches(.35)
    for style in d.styles:
        if hasattr(style,'font'):
            style.font.name='Times New Roman';style.font.color.rgb=RGBColor(0,0,0)
            if style._element.rPr is not None:
                for node in style._element.rPr.findall(qn('w:color')):
                    node.set(qn('w:val'),'000000')
                    for a in list(node.attrib):
                        if a!=qn('w:val'):del node.attrib[a]
        for n in list(style._element.iter(qn('w:pBdr'))):n.getparent().remove(n)
    normal=d.styles['Normal'];normal.font.size=Pt(12)
    normal.paragraph_format.line_spacing=2 if double else 1.15
    normal.paragraph_format.space_after=Pt(6)
    for name,size in [('Title',16),('Heading 1',13),('Heading 2',12),('Heading 3',11)]:
        st=d.styles[name];st.font.size=Pt(size);st.font.bold=True;st.font.color.rgb=RGBColor(0,0,0)
        st.paragraph_format.space_before=Pt(12);st.paragraph_format.space_after=Pt(6)
        st.paragraph_format.keep_with_next=True
    hp=sec.header.paragraphs[0];hp.alignment=WD_ALIGN_PARAGRAPH.RIGHT
    set_font(hp.add_run(short_title),9)
    fp=sec.footer.paragraphs[0];fp.alignment=WD_ALIGN_PARAGRAPH.CENTER
    set_font(fp.add_run('Page '),9)
    fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');fp._p.append(fld)
    if line_numbers:
        ln=OxmlElement('w:lnNumType');ln.set(qn('w:countBy'),'1');ln.set(qn('w:start'),'1');ln.set(qn('w:restart'),'continuous');ln.set(qn('w:distance'),'220');sec._sectPr.append(ln)
    d.core_properties.title=short_title;d.core_properties.author='';d.core_properties.last_modified_by='';d.core_properties.subject='P06 multicohort study'
    return d
def paragraph(d,text,size=None,bold=False,style=None):
    p=d.add_paragraph(style=style)
    r=p.add_run(str(text));set_font(r,size or 12,bold)
    p.paragraph_format.widow_control=True
    return p
def heading(d,text,level=1):
    p=d.add_paragraph(text,style='Title' if level==0 else f'Heading {level}')
    for r in p.runs:set_font(r,16 if level==0 else 13 if level==1 else 12,True)
    return p
def note(d,text):
    p=paragraph(d,text,size=10);p.paragraph_format.line_spacing=1.1;return p
def table(d,headers,data,widths=None,size=10):
    t=d.add_table(rows=1,cols=len(headers));t.alignment=WD_TABLE_ALIGNMENT.CENTER;t.autofit=False
    if widths:
        for col,width in zip(t.columns,widths):col.width=Inches(width)
    pr=t._tbl.tblPr;b=OxmlElement('w:tblBorders')
    for side in ['top','left','bottom','right','insideH','insideV']:
        el=OxmlElement('w:'+side);el.set(qn('w:val'),'single');el.set(qn('w:sz'),'4');el.set(qn('w:color'),'D9D9D9');b.append(el)
    pr.append(b)
    mar=OxmlElement('w:tblCellMar')
    for side,value in [('top','70'),('bottom','70'),('left','90'),('right','90')]:
        el=OxmlElement('w:'+side);el.set(qn('w:w'),value);el.set(qn('w:type'),'dxa');mar.append(el)
    pr.append(mar)
    for j,h in enumerate(headers):t.rows[0].cells[j].text=str(h)
    head=t.rows[0]._tr.get_or_add_trPr();repeat=OxmlElement('w:tblHeader');repeat.set(qn('w:val'),'true');head.append(repeat)
    for row in data:
        cells=t.add_row().cells
        for j,value in enumerate(row):cells[j].text=str(value)
    for i,row in enumerate(t.rows):
        # Keep each row intact while allowing the table to continue over pages.
        cant=OxmlElement('w:cantSplit');row._tr.get_or_add_trPr().append(cant)
        for j,cell in enumerate(row.cells):
            if widths:cell.width=Inches(widths[j])
            cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            if i==0:
                sh=OxmlElement('w:shd');sh.set(qn('w:fill'),'E8EBEE');cell._tc.get_or_add_tcPr().append(sh)
            for p in cell.paragraphs:
                p.alignment=WD_ALIGN_PARAGRAPH.LEFT if j==0 else WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_after=Pt(1.5);p.paragraph_format.space_before=Pt(1.5);p.paragraph_format.line_spacing=1.08
                for run in p.runs:set_font(run,size,i==0)
    return t
def save(d,p):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    for n in list(d._element.iter(qn('w:pBdr'))):n.getparent().remove(n)
    d.save(p);return p
def reference_text(ref):
    if ref.get('formatted_vancouver'):
        text=ref['formatted_vancouver']
        if ref['id']=='Katz1963ADL':
            for old,new in [('KATZ','Katz'),('FORD','Ford'),('MOSKOWITZ','Moskowitz'),('JACKSON','Jackson'),('JAFFE','Jaffe')]:text=text.replace(old,new)
        return text
    a=ref['authors_short'].rstrip('.')+'. '
    journal=ref.get('journal_abbreviation') or ref.get('journal_abbrev') or ref['journal']
    v=str(ref.get('volume') or '');issue=str(ref.get('issue') or '');pages=str(ref.get('pages') or ref.get('article_number') or '')
    loc=f'{ref["year"]}'
    if v:loc+=';'+v
    if issue:loc+='('+issue+')'
    if pages:loc+=':'+pages
    tail=(' doi:'+ref['doi'].rstrip('.')+'.') if ref.get('doi') else (' '+ref.get('source_url',''))
    return a+ref['title'].rstrip('.')+'. '+journal+'. '+loc+'.'+tail
