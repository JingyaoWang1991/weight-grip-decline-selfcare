"""V6 publication compliance and continuity with frozen V5 numerical inputs."""
from pathlib import Path
import json,csv,re,hashlib,datetime,xml.etree.ElementTree as ET
from PIL import Image
from pypdf import PdfReader
ROOT=Path(__file__).resolve().parent;V5=ROOT.parent.parent/'v5_editorial_refinement'/'04_figures'
sty=json.loads((ROOT/'style.json').read_text());manifest=json.loads((ROOT/'qa/figure_manifest.json').read_text());out=[]
panels={'1':3,'2':4,'3':2,'4':2,'S1':2,'S2':2,'S3':3,'S4':5,'S5':3,'S6':3,'S7':4,'S8':5,'S9':4}
for p in sorted((ROOT/'publication').glob('*.pdf')):
    pdf=PdfReader(p);assert len(pdf.pages)==1;page=pdf.pages[0];width=float(page.mediabox.width)/72*25.4;assert abs(width-180)<.01
    fonts=[]
    for f in page['/Resources']['/Font'].values():
        font=f.get_object();fonts.append(str(font.get('/BaseFont')))
        for child in font.get('/DescendantFonts',[f]):
            fd=child.get_object().get('/FontDescriptor');fd=fd.get_object() if fd else {};assert any(k in fd for k in ['/FontFile','/FontFile2','/FontFile3'])
    svg=ET.fromstring(p.with_suffix('.svg').read_text(encoding='utf-8'));nodes=list(svg.iter('{http://www.w3.org/2000/svg}text'));texts=[''.join(n.itertext()).strip() for n in nodes]
    assert not any(re.fullmatch('[A-F]',x) for x in texts),(p.name,'Uppercase panel')
    number=re.match(r'Figure(S?\d+)_',p.stem).group(1);labels=[chr(97+i) for i in range(panels[number])];assert all(texts.count(x)==1 for x in labels),(p.name,labels)
    sizes=[float(m.group(1)) for n in nodes if (m:=re.search(r'font-size:\s*([\d.]+)px',n.attrib.get('style','')))];assert min(sizes)>=8 and max(sizes)<=12
    with Image.open(p.with_suffix('.tiff')) as im:
        assert im.mode=='RGB' and im.info['dpi']==(600,600) and abs(im.width/600*25.4-180)<.05;dims=list(im.size)
    assert all(p.with_suffix('.'+x).stat().st_size<10_000_000 for x in ['pdf','svg','tiff'])
    out.append(dict(figure=p.stem,width_mm=width,PDF_pages=1,embedded_fonts=fonts,min_font_pt=min(sizes),max_font_pt=max(sizes),panel_labels=labels,TIFF_mode='RGB',TIFF_dpi=600,TIFF_pixels=dims,TIFF_bytes=p.with_suffix('.tiff').stat().st_size,PDF_bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
for p,h in manifest['inputs'].items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,('Input changed since render',p)
audit=[];S7='FigureS7_bootstrap_comparison.csv';files=sorted((ROOT/'source_data').glob('*.csv'))
assert {p.name for p in files}-{S7}=={p.name for p in (V5/'source_data').glob('*.csv')}-{S7}
for p in files:
    old=V5/'source_data'/p.name;newhash=hashlib.sha256(p.read_bytes()).hexdigest();oldhash=hashlib.sha256(old.read_bytes()).hexdigest()
    if p.name!=S7:
        assert newhash==oldhash,p.name;audit.append(dict(file=p.name,V6_sha256=newhash,V5_sha256=oldhash,byte_identical=True))
    else:
        a=list(csv.DictReader(old.open(encoding='utf-8')));b=list(csv.DictReader(p.open(encoding='utf-8')));assert len(a)==len(b)==23
        for x,y in zip(a,b):
            for k in ['outcome','contrast','endpoint','estimate','Rubin_lower','Rubin_upper']:assert x[k]==y[k],(k,x,y)
            assert int(float(y['B']))==1000
        audit.append(dict(file=p.name,V6_sha256=newhash,V5_sha256=oldhash,byte_identical=False,primary_points_and_intervals_unchanged=True,bootstrap_replicates=1000))
(ROOT/'qa/source_data_equivalence.json').write_text(json.dumps(dict(status='PASS',n_files=len(audit),files=audit),indent=2),encoding='utf-8')
contrast=json.loads((ROOT/'qa/text_contrast_checks.json').read_text());assert contrast['minimum_observed']>=4.5
assert sty['cohort_colors']==json.loads((V5/'style.json').read_text())['cohort_colors']
inventory=json.loads((ROOT/'figure_legends.json').read_text(encoding='utf-8'));assert len(inventory)==13
for entry in inventory:assert not re.search(r'\([A-E](?:[–, ]+[A-E])?\)',entry['legend']),entry['number']
for n in ['1','2','4','S1','S5','S7','S8','S9']:assert 'activities of daily living (ADLs)' in next(x for x in inventory if x['number']==n)['legend'],n
pending=[x['label'] for x in inventory if x['status']!='complete'];assert len(out)+len(pending)==13
if not pending:assert json.loads((ROOT.parent/'02_analysis/joint_bootstrap/full/summary.json').read_text())['B_success']==1000
result=dict(status='PASS_COMPLETE_SET' if not pending else 'PASS_FOR_RENDERED_FIGURES',time_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),n_figures=len(out),expected_figures=13,pending_figures=pending,journal_limits_checked=dict(width_mm=180,max_MB_each=10,one_figure_per_file=True,minimum_text_pt=8,maximum_text_pt=12,TIFF_RGB_dpi=600,embedded_PDF_fonts=True,max_panels_main=4,max_panels_supplement=5,panel_labels='lowercase'),source_inputs_unchanged_since_render=True,unaffected_source_CSVs_byte_identical_to_V5=True,country_palette_unchanged=True,text_contrast_minimum_observed=contrast['minimum_observed'],figures=out)
(ROOT/'qa/FINAL_FIGURE_QA.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
(ROOT/'V6_FIGURE_STATUS.json').write_text(json.dumps(dict(status=result['status'],main_figures=4,supplementary_figures=9,pending=pending,analysis_recomputed_by_figure_script=False),indent=2),encoding='utf-8')
print(result['status'],len(out),'figures;',pending)
