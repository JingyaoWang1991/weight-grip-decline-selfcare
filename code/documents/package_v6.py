"""Build only explicitly allowed aggregate/code and submission packages."""
from document_common import *
import argparse,zipfile,hashlib,datetime,io

parser=argparse.ArgumentParser();parser.add_argument('--plan-only',action='store_true');args=parser.parse_args()
OUT=ROOT/'09_release';OUT.mkdir(exist_ok=True)
V5=ROOT.parent/'v5_editorial_refinement'
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
forbidden={'.parquet','.npz','.npy','.dta','.sav','.sas7bdat','.duckdb','.rds','.pkl','.pickle','.exe','.dll','.msi'}
report=ROOT/'V6_REVISION_REPORT_CN.txt'
readme=OUT/'REPRODUCTION_README_EN.txt'
upload=OUT/'UPLOAD_MAP_CN.txt'
assert all(p.exists() for p in [report,readme,upload])

submission=[(report,'READ_ME_CN.txt'),(upload,'UPLOAD_MAP_CN.txt')]
for p in sorted(SUB.glob('*.docx')):
    folder='01_Manuscript' if p.stem=='Manuscript' else '02_Main_tables' if p.stem.startswith('Table_') else '06_Editable_sources' if p.stem=='Supplementary_material' else '05_Submission_documents'
    submission.append((p,folder+'/'+p.name))
submission.append((SUB/'Supporting_Information.pdf','04_Supporting_information/Supporting_Information.pdf'))
for p in sorted((ROOT/'04_figures/publication').iterdir()):
    if p.suffix.lower() not in ['.pdf','.tiff','.svg']:continue
    folder='06_Editable_sources/figures' if p.suffix=='.svg' else '06_Editable_sources/supplementary_figures' if p.stem.startswith('FigureS') else '03_Main_figures'
    submission.append((p,folder+'/'+p.name))
for p in sorted((ROOT/'04_figures/preview').glob('Figure*.png')):
    submission.append((p,'07_Figure_previews/'+p.name))

repro=[(readme,'READ_ME_EN.txt'),(report,'V6_REVISION_REPORT_CN.txt')]
for dirname in ['00_journal','01_protocol','03_references','04_figures','05_quality','06_manuscript','08_reproducibility']:
    for p in sorted((ROOT/dirname).rglob('*')):
        if not p.is_file() or p.suffix.lower() not in ['.txt','.json','.csv','.ris','.py']:continue
        if '__pycache__' in p.parts or any(x.startswith('render_') for x in p.parts):continue
        if p.name in ['release_file_plan.json']:continue
        repro.append((p,'v6_submission_strengthening/'+p.relative_to(ROOT).as_posix()))
des=ROOT/'02_analysis/design_inference'
for record in load_json(des/'release_allowlist.json')['files']:
    p=des/record['path'];assert sha(p)==record['sha256']
    repro.append((p,'v6_submission_strengthening/'+p.relative_to(ROOT).as_posix()))
repro.append((des/'release_allowlist.json','v6_submission_strengthening/02_analysis/design_inference/release_allowlist.json'))
mort=ROOT/'02_analysis/one_year_mortality'
for name in load_json(mort/'aggregate_allowlist.json')['allowed_files']+['aggregate_allowlist.json']:
    p=mort/name;repro.append((p,'v6_submission_strengthening/'+p.relative_to(ROOT).as_posix()))
boot=ROOT/'02_analysis/joint_bootstrap'
for record in load_json(boot/'release_allowlist.json')['files']:
    p=boot/record['path'];assert sha(p)==record['sha256']
    repro.append((p,'v6_submission_strengthening/'+p.relative_to(ROOT).as_posix()))
repro.append((boot/'release_allowlist.json','v6_submission_strengthening/02_analysis/joint_bootstrap/release_allowlist.json'))
for p in sorted((boot/'full').glob('replicate_*.json')):
    # Checkpoints contain aggregate effects, fit diagnostics and seeds, never draw indices.
    r=load_json(p);assert r['success'] and len(r['contrasts'])==69
    repro.append((p,'v6_submission_strengthening/'+p.relative_to(ROOT).as_posix()))
p=ROOT/'02_analysis/bootstrap_strict_joint.py'
repro.append((p,'v6_submission_strengthening/02_analysis/bootstrap_strict_joint.py'))

# This original import is needed by the frozen whole-procedure implementation.
helper=ROOT.parent/'v3_clinical_rebuild/06_results/bootstrap_primary_pipeline.py'
repro.append((helper,'v3_clinical_rebuild/06_results/bootstrap_primary_pipeline.py'))
prior=V5/'09_release/P06_JCSM_V5_reproducibility_20261107.zip'
prior_record=next(r for r in load_json(V5/'09_release/RELEASE_MANIFEST.json')['packages'] if r['file']==prior.name)
assert sha(prior)==prior_record['sha256']
repro.append((prior,'v5_frozen_aggregate_package.zip'))

def check_archive(blob,depth=0):
    assert depth<5
    with zipfile.ZipFile(blob) as z:
        assert z.testzip() is None
        for info in z.infolist():
            parts=Path(info.filename).parts
            assert 'private' not in [x.lower() for x in parts],info.filename
            assert Path(info.filename).suffix.lower() not in forbidden,info.filename
            if info.filename.lower().endswith('.zip'):check_archive(io.BytesIO(z.read(info)),depth+1)
check_archive(prior)

def planned(pairs):
    out=[];seen=set()
    for p,arc in pairs:
        p=Path(p);arc=str(arc).replace('\\','/')
        assert p.is_file(),p
        assert arc not in seen and '..' not in Path(arc).parts and not arc.startswith('/'),arc
        assert 'private' not in [x.lower() for x in p.parts] and p.suffix.lower() not in forbidden,p
        seen.add(arc);out.append({'source':str(p),'archive_path':arc,'bytes':p.stat().st_size,'sha256':sha(p)})
    return out
plans={'submission':planned(submission),'reproducibility':planned(repro)}
(QA/'release_file_plan.json').write_text(json.dumps({'status':'ALLOWLIST_VALIDATED','individual_records_included':False,'frozen_nested_archives_scanned':True,'packages':plans},indent=2),encoding='utf-8')
if args.plan_only:
    print(json.dumps({k:len(v) for k,v in plans.items()}));raise SystemExit
final_qa=load_json(QA/'FINAL_V6_QA.json')
assert final_qa['status']=='PASS'
for d in final_qa['documents']:
    assert sha(SUB/d['file'])==d['sha256'], 'Document changed after final QA'
assert sha(SUB/'Supporting_Information.pdf')==final_qa['complete_supporting_pdf']
assert sha(QA/'V6_NUMERICAL_INTEGRATION_QA.json')==final_qa['numerical_integration_sha256']
fq=load_json(ROOT/'04_figures/qa/FINAL_FIGURE_QA.json')
assert fq['status']=='PASS_COMPLETE_SET' and len(fq['figures'])==13
for f in fq['figures']:
    assert sha(ROOT/'04_figures/publication'/(f['figure']+'.pdf'))==f['sha256']

def pack(name,records):
    with zipfile.ZipFile(OUT/name,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for r in records:
            assert sha(r['source'])==r['sha256']
            z.write(r['source'],r['archive_path'])
        z.writestr('SHA256_MANIFEST.json',json.dumps([{k:r[k] for k in ['archive_path','bytes','sha256']} for r in records],indent=2))
    with zipfile.ZipFile(OUT/name) as z:
        assert z.testzip() is None
        for r in records:
            b=z.read(r['archive_path']);assert len(b)==r['bytes'] and hashlib.sha256(b).hexdigest()==r['sha256']
    check_archive(OUT/name)
    return {'file':name,'files':len(records),'bytes':(OUT/name).stat().st_size,'sha256':sha(OUT/name),'verification':'PASS'}
packages=[pack('P06_JCSM_V6_submission_materials_20261108.zip',plans['submission']),pack('P06_JCSM_V6_reproducibility_20261108.zip',plans['reproducibility'])]
record={'version':'V6','created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'primary_point_estimates_unchanged':True,'individual_level_data_included':False,'journal_submission_performed':False,'author_completion_required':True,'residual_reporting_limitations':load_json(QA/'V6_NUMERICAL_INTEGRATION_QA.json')['residual_reporting_limitations'],'packages':packages}
(OUT/'RELEASE_MANIFEST.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
print(json.dumps(record,indent=2))
