"""Render changed DOCX files through the skill's canonical renderer, two at a time."""
from pathlib import Path
import subprocess,sys,os,json,hashlib,concurrent.futures
ROOT=Path(__file__).resolve().parents[1]
RENDER=Path('C:/Users/pe/tools/documents-runtime/documents/26.1030.10813/skills/documents/render_docx.py')
env=os.environ.copy();env['PATH']=str(ROOT.parent/'v4_clinical_manuscript/_runtime/LibreOffice/LibreOffice/program')+';C:/Users/pe/.cache/shared-runtimes/primary-runtime/dependencies/native/poppler/Library/bin;'+env['PATH']
def render(p):
    out=ROOT/'05_quality'/('render_'+p.stem);out.mkdir(exist_ok=True)
    sig=hashlib.sha256(p.read_bytes()).hexdigest();stamp=out/'render_sha256.txt'
    if stamp.exists() and stamp.read_text()==sig:return {'file':p.name,'status':'unchanged','directory':str(out)}
    # Remove only obsolete page previews inside this known per-document QA directory.
    for old in out.glob('page-*.png'):old.unlink()
    run=subprocess.run([sys.executable,'-X','utf8',str(RENDER),str(p),'--output_dir',str(out),'--emit_pdf'],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace')
    (out/'render.log').write_text(run.stdout,encoding='utf-8')
    if run.returncode:raise RuntimeError(p.name+': '+run.stdout[-2000:])
    stamp.write_text(sig)
    return {'file':p.name,'status':'rendered','pages':len(list(out.glob('page-*.png'))),'directory':str(out),'sha256':sig}
files=sorted((ROOT/'07_submission').glob('*.docx'))
if len(sys.argv)>1:files=[p for p in files if p.stem in sys.argv[1:]]
results=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
    for result in pool.map(render,files):
        results.append(result);print(json.dumps(result),flush=True)
(ROOT/'05_quality/render_inventory.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
