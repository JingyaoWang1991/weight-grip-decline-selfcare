"""Render the actual publication PDFs with Poppler for independent visual inspection."""
from pathlib import Path
import subprocess,json,hashlib,datetime
ROOT=Path(__file__).resolve().parent
POPPLER=Path('C:/Users/pe/.cache/shared-runtimes/primary-runtime/dependencies/native/poppler/Library/bin/pdftoppm.exe')
OUT=ROOT/'qa/pdf_renders';OUT.mkdir(exist_ok=True)
manifest=[]
for pdf in sorted((ROOT/'publication').glob('*.pdf')):
    prefix=OUT/pdf.stem
    subprocess.run([str(POPPLER),'-png','-r','160','-singlefile',str(pdf),str(prefix)],check=True,capture_output=True)
    png=prefix.with_suffix('.png');assert png.exists()
    manifest.append(dict(pdf=str(pdf),pdf_sha256=hashlib.sha256(pdf.read_bytes()).hexdigest(),render=str(png),render_sha256=hashlib.sha256(png.read_bytes()).hexdigest()))
(ROOT/'qa/pdf_render_manifest.json').write_text(json.dumps(dict(time_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),renderer=str(POPPLER),dpi=160,figures=manifest),indent=2),encoding='utf-8')
print('Rendered actual PDFs:',len(manifest))
