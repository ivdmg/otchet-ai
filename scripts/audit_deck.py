"""Offline layout audit for the deck engine (no providers, no database).

    SOFFICE=... .venv/bin/python scripts/audit_deck.py [--themes native-mono,native-grid]

Builds the demo deck and a maximum-length stress deck for every theme through the real
engine, converts with LibreOffice and checks the rendered PDF for:
  * a text line outside the page;
  * two lines from different text boxes printed over each other;
  * text smaller than 9 pt (excluding the page number);
  * a slide without text;
and reports the smallest body font size per layout.
"""
from __future__ import annotations
import argparse
import itertools
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pymupdf  # noqa: E402
from app.prototype import native_presentations as engine  # noqa: E402
from app.prototype import deck_previews  # noqa: E402


def _spans(page):
    result = []
    for block in page.get_text('dict')['blocks']:
        for line in block.get('lines', []):
            for span in line['spans']:
                if span['text'].strip():
                    result.append(span)
    return result


def audit_pdf(pdf, layouts, label):
    document = pymupdf.open(stream=pdf, filetype='pdf')
    problems = []
    min_sizes = []
    if document.page_count != len(layouts):
        problems.append(f'page count {document.page_count} != {len(layouts)}')
    for number, page in enumerate(document):
        spans = _spans(page)
        kind = layouts[number]['id'] if number < len(layouts) else '?'
        if not spans:
            problems.append(f'p{number + 1} {kind}: no text')
            continue
        width, height = page.rect.width, page.rect.height
        smallest = None
        for span in spans:
            x0, y0, x1, y1 = span['bbox']
            text = span['text'].strip()
            is_page_number = text.isdigit() and len(text) == 2 and y0 > height - 40
            if x0 < -1 or y0 < -1 or x1 > width + 1 or y1 > height + 1:
                problems.append(f'p{number + 1} {kind}: outside page {text!r} bbox={[round(v, 1) for v in span["bbox"]]}')
            if not is_page_number and span['size'] < 8.9:
                problems.append(f'p{number + 1} {kind}: font {span["size"]:.1f}pt for {text[:40]!r}')
            if not is_page_number:
                smallest = span['size'] if smallest is None else min(smallest, span['size'])
        min_sizes.append((kind, round(smallest or 0, 1)))
        for a, b in itertools.combinations(spans, 2):
            ax0, ay0, ax1, ay1 = a['bbox']
            bx0, by0, bx1, by1 = b['bbox']
            ox = min(ax1, bx1) - max(ax0, bx0)
            oy = min(ay1, by1) - max(ay0, by0)
            if ox <= 0 or oy <= 0:
                continue
            area = ox * oy
            small = min((ax1 - ax0) * (ay1 - ay0), (bx1 - bx0) * (by1 - by0))
            if area > 0.32 * small and oy > 0.45 * min(ay1 - ay0, by1 - by0):
                problems.append(f'p{number + 1} {kind}: overlap {a["text"][:24]!r} x {b["text"][:24]!r}')
    if problems:
        print(f'FAIL {label}:')
        for problem in problems:
            print('   ', problem)
    else:
        worst = sorted(min_sizes, key=lambda item: item[1])[:3]
        print(f'ok   {label}: smallest fonts {worst}')
    return problems


FILLER = [
    'Городская среда меняется каждый день вокруг нас и двор становится удобнее для жителей',
    'Пешеходные маршруты связывают двор со школой поликлиникой магазином и остановкой транспорта',
    'Озеленение снижает температуру воздуха летом и создаёт тень над детской площадкой и скамейками',
    'Освещение проходов и безбарьерные входы делают пространство доступным в тёмное время суток',
    'Согласованный с жителями проект служит дольше и реже требует переделок после сдачи объекта',
    'Реконструкция идёт очерёдями чтобы двор оставался доступным для людей на время работ',
    'Деревья взрослеют медленно и потому посадки закладывают до разметки парковки и дорожек',
]


def clip(text, limit):
    words = text.split()
    line = ''
    for word in words:
        trial = word if not line else line + ' ' + word
        if len(trial) > limit:
            break
        line = trial
    if not line:
        line = text[:limit]
    return line


def stress_value(seed, limit, prefix=''):
    base = FILLER[seed % len(FILLER)]
    value = clip(base, max(1, limit - len(prefix)))
    return prefix + value


def stress_slides(layouts, scale=1.0):
    slides = []
    for index, layout in enumerate(layouts):
        kind = layout['id']
        contract = engine.CONTRACTS[kind]
        content = {}
        seed = index
        for key, spec in contract.items():
            if 'max_chars' in spec:
                limit = max(1, int(spec['max_chars'] * scale))
                if key == 'value':
                    content[key] = '4'
                elif key == 'title' and kind in ('cover', 'closing', 'section', 'statement', 'split_photo', 'quote'):
                    content[key] = stress_value(seed, limit)
                elif key == 'title':
                    content[key] = stress_value(seed, limit)
                else:
                    content[key] = stress_value(seed + 1, limit)
                seed += 2
            elif isinstance(spec, dict) and 'item' in spec:
                count = spec.get('max', spec['count'])
                items = []
                for i in range(count):
                    item = {}
                    for field, field_spec in spec['item'].items():
                        if field == 'icon':
                            item[field] = engine.ICON_CHOICES[i % len(engine.ICON_CHOICES)]
                        elif field == 'value':
                            item[field] = '120'
                        else:
                            item[field] = stress_value(seed + i, max(1, int(field_spec['max_chars'] * scale)))
                    items.append(item)
                    seed += 1
                if kind == 'compare':
                    content[key] = items
                else:
                    content[key] = items
            elif isinstance(spec, dict) and 'items' in spec:
                count = spec['items'].get('max', spec['items']['count'])
                content[key] = {
                    'title': stress_value(seed, max(1, int(spec['title']['max_chars'] * scale))),
                    'items': [stress_value(seed + i, max(1, int(spec['items']['each']['max_chars'] * scale))) for i in range(count)],
                }
        raw = {'content': content,
               'image': 'Modern green city courtyard with trees and benches, architecture photo' if layout.get('image_slot') else '',
               'notes': 'Заметка' if index % 2 else ''}
        if layout['id'] == 'closing':
            raw['content']['bullets'] = [stress_value(index + i, max(1, int(contract['bullets']['each']['max_chars'] * scale))) for i in range(4)]
        if layout['id'] == 'bullets':
            raw['content']['bullets'] = [stress_value(index + i, max(1, int(contract['bullets']['each']['max_chars'] * scale))) for i in range(5)]
        approved = {'title': 'Тема слайда', 'subtitle': 'Подзаголовок слайда'}
        slides.append(engine.prepare_slide_content(raw, layout, approved, index, len(layouts)))
    return slides


def build_decks(theme_id, scale=1.0):
    plan = deck_previews.demo_plan()
    settings = {'presentation_template': theme_id, 'pages': engine.PREVIEW_SLIDES,
                'subject': deck_previews.DEMO_SUBJECT, 'doc_type': 'presentation'}
    doc = SimpleNamespace(settings=settings, approved_plan=plan, topic=deck_previews.DEMO_TOPIC)
    layouts = engine.select_layouts(settings, plan)
    demo = [engine.prepare_slide_content(raw, layout, plan['slides'][i], i, len(layouts))
            for i, (layout, raw) in enumerate(zip(layouts, deck_previews.demo_slides()))]
    stress = stress_slides(layouts, scale)
    return doc, layouts, demo, stress


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--themes', default='all')
    parser.add_argument('--scale', type=float, default=1.0)
    args = parser.parse_args()
    ids = [theme['id'] for theme in engine.THEMES] if args.themes == 'all' else args.themes.split(',')
    failures = 0
    for theme_id in ids:
        doc, layouts, demo, stress = build_decks(theme_id, args.scale)
        for name, slides in (('demo', demo), ('stress', stress)):
            data = engine.build_pptx(doc, {'slides': slides, 'layouts': layouts}, {})
            engine.verify_pptx(data, len(layouts))
            pdf = engine.build_pdf_from_pptx(data)
            out = ROOT / '.local' / 'review' / 'deck-audit'
            out.mkdir(parents=True, exist_ok=True)
            (out / f'{theme_id}-{name}.pdf').write_bytes(pdf)
            failures += len(audit_pdf(pdf, layouts, f'{theme_id} {name}'))
    print('failures:', failures)
    sys.exit(1 if failures else 0)


if __name__ == '__main__':
    main()
