from document_common import *
from docx.enum.section import WD_SECTION
import argparse
parser=argparse.ArgumentParser();parser.add_argument('--allow-pending',action='store_true');args=parser.parse_args()
d=load_json(MAN/'supplementary_content.json');library={r['id']:r for r in d['references']};used=[]
if not args.allow_pending:assert d['build_status']['ready_for_final_assembly'],d['build_status']
def cite(text):
    def batch(m):
        nums=[]
        for key in re.findall(r'\{([A-Za-z][A-Za-z0-9_]+)\}',m.group()):
            assert key in library,key
            if key not in used:used.append(key)
            nums.append('S'+str(used.index(key)+1))
        return '['+', '.join(nums)+']'
    result=re.sub(r'(?:\{[A-Za-z][A-Za-z0-9_]+\})+',batch,str(text))
    return re.sub(r'([.;])(\[[S\d, ]+\])',lambda m:'\u00a0'+m.group(2)+m.group(1),result).replace('KLoSA (Korea)','KLoSA (South Korea)').replace('grip outside >0–100 kg','grip ≤0 or >100 kg')
doc=document('P06 | Supplementary methods and results')
heading(doc,'Supporting Information',0)
paragraph(doc,load_json(MAN/'manuscript_revised_content.json')['title'],bold=True)
paragraph(doc,'Journal of Cachexia, Sarcopenia and Muscle',size=12)
paragraph(doc,'Authors: '+'Jingyao Wang1,2*, Beien Zhang2,3*, Minghui Tang1,2*, Qin Wang5*, Junchen Zheng4, Xin Liu1,2, Siqi Zheng1,2, DongHua Yang6, Zhesheng Chen7, Jie Li1,2#. *These authors contributed equally to this work. #Corresponding author.',size=11)
paragraph(doc,'Affiliations: '+"1Department of Breast Center, Cancer Hospital of Shantou University Medical College, Shantou, Guangdong 515031, China; 2Guangdong Engineering Research Center of AI-Powered Precision Cancer Diagnostics and Therapeutics (Proposed)/Guangdong Engineering Technology Research Center of AI-Powered Precision Cancer Diagnostics and Therapeutics, Cancer Hospital of Shantou University Medical College, Shantou, Guangdong 515031, China; 3Department of Science and Education, Cancer Hospital of Shantou University Medical College, Shantou, Guangdong 515031, China; 4School of Nursing, Jinan University, Guangzhou 510632, China; 5Department of Oral Surgery, Stomatological Hospital, Southern Medical University, Guangzhou 510280, China; 6New York College of Traditional Chinese Medicine, Mineola, NY 11501, USA; 7Department of Pharmaceutical Sciences, College of Pharmacy and Health Sciences, St John's University, Queens, NY 11439, USA.",size=11)
paragraph(doc,'Corresponding author: '+'Jie Li, Cancer Hospital of Shantou University Medical College, 7 Raoping Road, Shantou, Guangdong 515031, China (affiliations 1 and 2). Email: jieli1@stu.edu.cn. Telephone: 0754-88555844. Fax: none. Jie Li is the single corresponding author entered in the submission system, as the journal permits only one corresponding author.',size=11)
note(doc,'Contents: detailed methods; harmonization, ascertainment, source-specific and sensitivity results; auxiliary designs; supplementary references and figure legends. Percentages are risks or observed frequencies as identified; risk differences are in percentage points. Participant-level data are not included.')
note(doc,'The submission PDF also includes all nine supplementary figures after their legends. The editable Word file contains the methods, tables, references and legends.')
doc.add_page_break()
for sec in d['sections']:
    heading(doc,sec['heading'])
    for p in sec['paragraphs']:paragraph(doc,cite(p),size=11)

sec=doc.add_section(WD_SECTION.NEW_PAGE);sec.orientation=WD_ORIENT.LANDSCAPE;sec.page_width=Inches(11.69);sec.page_height=Inches(8.27)
sec.top_margin=sec.bottom_margin=Inches(.7);sec.left_margin=sec.right_margin=Inches(.7)
WIDTHS={
 'Table S1A':[1.5,1.5,1.55,2.7,2.65],
 'Table S1B':[5.2,1.55,1.6,1.55],
 'Table S2A':[1.45,.7,1.7,1.9,2.25,1.9],
 'Table S2B':[1.2,1.25,.75,2.1,1.35,1.8,1.45],
 'Table S2C':[1.7,1.8,1.25,1.4,1.7,1.2,.85],
 'Table S3':[1.4,2.45,1.35,.8,1,1.1,.75,1.05],
 'Table S4A':[1.65,.8,1.35,1.35,2.0,1.6,1.15],
 'Table S4B':[1.7,.8,1.5,1.3,2.0,1.6,1.0],
 'Table S5A':[1.6,1.25,1.35,2.0,1.6,.75,.75,.6],
 'Table S5B':[4.6,1.7,.6,1.5,1.5],
 'Table S6':[1.5,1.6,1.35,2.0,1.65,1,.8],
 'Table S7':[1.8,1.6,1.4,2.0,1.8,1.3],
 'Table S8A':[2.0,1.7,2.05,2.05,2.1],
 'Table S8B':[2.3,2.8,1.3,1.3,1.2,1.0],
 'Table S8C':[2.1,1.8,1.4,2.0,1.7,.9],
 'Table S10A':[1.5,.6,2.2,.8,1.05,1.05,1.35,1.35],
 'Table S10B':[1.65,.65,1.05,1.35,1.35,1.2,2.65],
 'Table S10C':[1.6,2.6,1.2,3.4,1.1],
 'Table S10D':[1.35,1.5,.7,.9,1,1,1.8,1.65],
 'Table S11A':[2.4,2.5,1.5,2.0,1.5],
 'Table S11B':[2.2,4.2,2.5,1.0],
 'Table S11C':[3.5,1.1,1.1,1.5,1.3,1.4],
 'Table S12':[2.5,2.9,4.5],
}
tables_used=[]
for i,t in enumerate(d['tables']):
    caption=heading(doc,t['label']+' '+t['title'])
    if i:caption.paragraph_format.page_break_before=True
    widths=WIDTHS.get(t['label'])
    if widths is None:
        lengths=[max([len(str(h))]+[min(55,len(str(row[j]))) for row in t['rows']]) for j,h in enumerate(t['headers'])]
        weights=[max(14,n)**.65 for n in lengths];widths=[9.9*w/sum(weights) for w in weights]
    display_rows=[[cite(x) for x in row] for row in t['rows']]
    if t['label']=='Table S10D':
        for row in display_rows:
            row[:]=['M3' if x=='M3_annual' else x for x in row]
    tb=table(doc,[cite(x) for x in t['headers']],display_rows,widths=widths,size=9.5 if len(t['headers'])>=7 or t['label']=='Table S7' else 10)
    if t['label'] in ['Table S7','Table S14A']:
        for el in tb._tbl.tblPr.findall(qn('w:tblCellMar')):
            for side in ['top','bottom']:el.find(qn('w:'+side)).set(qn('w:w'),'35')
        for row in tb.rows:
            for cell in row.cells:
                for p in cell.paragraphs:p.paragraph_format.space_before=p.paragraph_format.space_after=Pt(.5)
    for p in t['notes']:note(doc,cite(p))
    tables_used.append({'label':t['label'],'rows':len(t['rows']),'columns':len(t['headers']),'width_inches':sum(widths)})
sec=doc.add_section(WD_SECTION.NEW_PAGE);sec.orientation=WD_ORIENT.PORTRAIT;sec.page_width=Inches(8.27);sec.page_height=Inches(11.69)
sec.top_margin=sec.bottom_margin=Inches(.8);sec.left_margin=sec.right_margin=Inches(.85)
heading(doc,'Supplementary references')
for i,key in enumerate(used,1):
    p=paragraph(doc,f'S{i}. '+reference_text(library[key]),size=10.5);p.paragraph_format.line_spacing=1.1;p.paragraph_format.space_after=Pt(3)
    p.paragraph_format.left_indent=Inches(.3);p.paragraph_format.first_line_indent=Inches(-.3)
heading(doc,'Supplementary figure legends')
figures=[]
for f in load_json(ROOT/'04_figures/figure_legends.json'):
    if not str(f['number']).startswith('S'):continue
    if f.get('status') not in ['ready','complete','rendered'] and not args.allow_pending:
        assert (ROOT/'04_figures/publication'/f['files'][0]).exists() if isinstance(f.get('files'),list) else True
    heading(doc,'Fig. '+str(f['number'])+' '+f['title'].rstrip('.'),2)
    legend_text=re.sub(r'(Figure|Table|Fig\.) ([S]?\d+[A-Z]?)',lambda m:m.group(1)+'\u00a0'+m.group(2),cite(f['legend'].rstrip('.')))
    lp=paragraph(doc,legend_text,size=11);lp.paragraph_format.keep_together=True;figures.append(f['number'])
save(doc,SUB/'Supplementary_material.docx')
(QA/'supplement_format_and_citation_audit.json').write_text(json.dumps({'tables':tables_used,'figures':figures,'references':used,'build_status':d['build_status']},ensure_ascii=False,indent=2),encoding='utf-8')
print('Supplement assembled:',len(tables_used),'tables,',len(used),'references,',len(figures),'figure legends')
