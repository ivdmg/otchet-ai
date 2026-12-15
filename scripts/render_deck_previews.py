"""Render template previews (WebP per layout) and write both template catalogues.

    SOFFICE=... .venv/bin/python scripts/render_deck_previews.py

Builds each theme's 14-slide sample deck through the real engine (real photographs from
assets/deck-preview-photos in image frames, no paid provider calls), converts with
LibreOffice and writes
public/presentation-templates/<id>-<n>.webp plus the server/public catalogues.
"""
from __future__ import annotations
import io
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import Image  # noqa: E402
import pymupdf  # noqa: E402

from app.prototype import native_presentations as engine  # noqa: E402
from app.prototype import deck_previews  # noqa: E402

PUBLIC = ROOT / 'public' / 'presentation-templates'
PUBLIC_CATALOG = PUBLIC / 'catalog.json'
SERVER = ROOT / 'app' / 'prototype' / 'assets' / 'native-template-catalog.json'
PHOTOS = ROOT / 'app' / 'prototype' / 'assets' / 'deck-preview-photos'
PHOTO_BY_LAYOUT = {'cover': 'cover.jpg', 'split_photo': 'split.jpg', 'photo_full': 'full.jpg',
                   'photo_circle': 'circle.jpg', 'photo_bleed_left': 'bleed.jpg', 'section': 'section.jpg'}


def build_sample(template_id):
    plan = deck_previews.demo_plan()
    settings = {'presentation_template': template_id, 'pages': engine.PREVIEW_SLIDES,
                'subject': deck_previews.DEMO_SUBJECT, 'doc_type': 'presentation'}
    doc = SimpleNamespace(settings=settings, approved_plan=plan, topic=deck_previews.DEMO_TOPIC)
    layouts = engine.select_layouts(settings, plan)
    assert len(layouts) == engine.PREVIEW_SLIDES, (template_id, [l['id'] for l in layouts])
    slides = []
    for index, (layout, raw) in enumerate(zip(layouts, deck_previews.demo_slides())):
        prepared = engine.prepare_slide_content(raw, layout, plan['slides'][index], index, len(layouts))
        slides.append(prepared)
    images = {}
    for index, layout in enumerate(layouts):
        if layout.get('image_slot'):
            photo = PHOTOS / PHOTO_BY_LAYOUT.get(layout['id'], 'cover.jpg')
            images[(index, layout['image_slot']['id'])] = photo.read_bytes()
    if template_id == 'native-blueprint':
        images[(None, 'theme')] = (PHOTOS / 'blueprint-slot.png').read_bytes()
    return engine.build_pptx(doc, {'slides': slides, 'layouts': layouts}, images)


def render(template_id, clean=False):
    data = build_sample(template_id)
    pdf = engine.build_pdf_from_pptx(data)
    document = pymupdf.open(stream=pdf, filetype='pdf')
    PUBLIC.mkdir(parents=True, exist_ok=True)
    for number in range(document.page_count):
        page = document[number]
        scale = 1280 / page.rect.width
        pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False)
        image = Image.open(io.BytesIO(pix.tobytes('png'))).convert('RGB')
        target = PUBLIC / f'{template_id}-{number + 1}.webp'
        image.save(target, 'WEBP', quality=82, method=4)
    print(template_id, document.page_count, 'slides')
    return document.page_count


def main():
    ids = [theme['id'] for theme in engine.THEMES]
    for old in PUBLIC.glob('native-*.webp'):
        old.unlink()
    for template_id in ids:
        render(template_id)
    catalog = engine.catalog()
    PUBLIC_CATALOG.write_text(json.dumps(catalog, ensure_ascii=False, indent=1))
    SERVER.write_text(json.dumps(catalog, ensure_ascii=False, indent=1))
    print('catalog:', len(catalog), 'templates')


if __name__ == '__main__':
    main()
