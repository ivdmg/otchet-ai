# DEPRECATED (deck engine v2): kept for archive only. The shipped engine composes
# themed layout cards in app/prototype/native_presentations.py; previews and catalogues
# are produced by scripts/render_deck_previews.py and scripts/native_catalog.py.
"""Render real slide previews for every native template, offline and free.

Pipeline: processed/<id>/clean.pptx -> LibreOffice PDF -> WebP per working slide.
The working-slide order is exactly the order used by the runtime catalogue, so
`<id>-<n>.webp` matches the same clean slide the engine can emit at position n.

Run with the project venv:
    .venv/bin/python scripts/render_native_previews.py
"""
from __future__ import annotations
import io,json,shutil,subprocess,sys,tempfile
from pathlib import Path
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
STORE=ROOT/'presentation-templates'/'processed'
ASSETS=ROOT/'app'/'prototype'/'assets'/'native-template-catalog.json'
PUBLIC=ROOT/'public'/'presentation-templates'
WIDTH=1280

def soffice():
    import os
    for candidate in (os.environ.get('SOFFICE'),'/Users/ivan/Applications/LibreOffice.app/Contents/MacOS/soffice'):
        if candidate and Path(candidate).is_file():return candidate
    return shutil.which('libreoffice') or shutil.which('soffice')

def render(executable,template_id,folder):
    source=STORE/template_id/'clean.pptx'
    # LibreOffice names the PDF after the source file, so convert a uniquely named copy.
    staged=folder/f'{template_id}.pptx'
    shutil.copyfile(source,staged)
    pdf=folder/f'{template_id}.pdf'
    command=[str(executable),'-env:UserInstallation='+(folder/'profile').as_uri(),'--headless',
             '--convert-to','pdf','--outdir',str(folder),str(staged)]
    result=subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=300)
    if result.returncode or not pdf.is_file():
        raise RuntimeError(f'pdf conversion failed for {template_id}: {result.stderr.decode()[:400]}')
    import pymupdf
    pages=[]
    with pymupdf.open(pdf) as document:
        for page in document:
            zoom=WIDTH/page.rect.width
            pixmap=page.get_pixmap(matrix=pymupdf.Matrix(zoom,zoom),alpha=False)
            pages.append(pixmap)
    return pages

def main():
    executable=soffice()
    if not executable:raise SystemExit('LibreOffice is required to render previews.')
    PUBLIC.mkdir(parents=True,exist_ok=True)
    catalog=json.loads(ASSETS.read_text())
    report=[]
    with tempfile.TemporaryDirectory(prefix='gost-previews-') as raw:
        folder=Path(raw)
        for entry in catalog:
            template_id=entry['id']
            pages=render(executable,template_id,folder)
            manifest=json.loads((STORE/template_id/'manifest.json').read_text())
            expected=len(manifest['slides'])
            if len(pages)!=expected:
                raise SystemExit(f'{template_id}: rendered {len(pages)} pages, manifest expects {expected}')
            for number,pixmap in enumerate(pages,1):
                target=PUBLIC/f'{template_id}-{number}.webp'
                image=Image.open(io.BytesIO(pixmap.tobytes('png')))
                image.save(target,'WEBP',quality=82,method=4)
            entry['preview_count']=len(pages)
            entry['preview_format']='webp'
            entry['preview_width']=pages[0].width
            entry['preview_height']=pages[0].height
            report.append((template_id,len(pages),pages[0].width,pages[0].height))
            print(f'{template_id}: {len(pages)} slides -> {pages[0].width}x{pages[0].height}',flush=True)
    # Old PNG/SVG placeholders for these ids would shadow nothing, but stale files confuse audits.
    for leftover in PUBLIC.glob('native-*.png'):leftover.unlink()
    ASSETS.write_text(json.dumps(catalog,ensure_ascii=False,indent=2))
    public=ROOT/'public'/'presentation-templates'/'catalog.json'
    public.write_text(json.dumps(catalog,ensure_ascii=False,indent=2))
    print(f'\n{sum(item[1] for item in report)} previews in {len(report)} templates.')

if __name__=='__main__':
    sys.exit(main())
