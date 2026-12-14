"""Single source for the public template catalogue.

Used by the compiler and by `scripts/refresh_native_catalog.py`, so preview counts,
fonts and image-frame counts can never drift between the server and the UI.
"""
from __future__ import annotations
import json,re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
STORE=ROOT/'presentation-templates'/'processed'
OVERRIDES=ROOT/'app'/'prototype'/'assets'/'native-template-overrides.json'
ASSETS=ROOT/'app'/'prototype'/'assets'/'native-template-catalog.json'
PUBLIC=ROOT/'public'/'presentation-templates'/'catalog.json'
WEIGHTS=('Light','SemiBold','Semi-Bold','Bold','Heavy','Medium','Italics','Italic','Grand','Black')


def family(font):
    words=[word for word in str(font).split() if word not in WEIGHTS]
    return ' '.join(words).strip()


def fonts_for(override):
    """Human design families, without theme aliases, weights or system defaults."""
    result=[]
    for font in override.get('fonts',[]):
        name=family(font)
        if not name or name.startswith('+') or name in ('Arial','Calibri','Noto Sans JP'):continue
        if name not in result:result.append(name)
    return result[:2]


def description_for(override):
    """One clean customer-facing sentence; internal audit notes stay in overrides."""
    notes=str(override.get('notes','')).strip()
    notes=re.split(r'\.\s*\d+\s*[—–-]',notes)[0]
    notes=re.split(r'\.\s',notes)[0]
    notes=notes.split('\n')[0].strip().rstrip('.')
    if len(notes)>130:
        notes=notes[:130].rsplit(' ',1)[0].rstrip('.,;:')+'…'
    return notes


def entry(override,manifest):
    slides=manifest['slides'];working=len(slides)
    dimensions=manifest.get('dimensions') or [12192000,6858000]
    return {
        'id':override['id'],
        'name':override['name'],
        'description':description_for(override),
        'tags':['PPTX-шаблон',f'{working} макетов'],
        'colors':override.get('colors',[])[:3],
        'fonts':fonts_for(override),
        'image_frames':sum(len(slide['image_slots']) for slide in slides),
        'preview_count':working,
        'preview_format':'webp',
        'preview_width':1280,
        'preview_height':round(1280*dimensions[1]/dimensions[0]),
        **({'hidden':True} if override.get('hidden') else {}),
    }


def build():
    overrides=json.loads(OVERRIDES.read_text())
    catalog=[]
    for override in overrides.values():
        path=STORE/override['id']/'manifest.json'
        if not path.is_file():continue
        catalog.append(entry(override,json.loads(path.read_text())))
    return catalog


def write():
    catalog=build()
    payload=json.dumps(catalog,ensure_ascii=False,indent=2)
    ASSETS.write_text(payload)
    PUBLIC.parent.mkdir(parents=True,exist_ok=True)
    PUBLIC.write_text(payload)
    return catalog


if __name__=='__main__':
    items=write()
    print(f'{len(items)} templates; {sum(item["preview_count"] for item in items)} previews expected.')
