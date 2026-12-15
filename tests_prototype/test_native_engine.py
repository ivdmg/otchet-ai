"""Deck engine: themes, layout contracts, deterministic fitting, assembly and palette.

No provider is called. Images are locally generated pictures or palette artwork.
"""
import io
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image
from pptx import Presentation
from pptx.util import Pt
from pypdf import PdfReader

from app.prototype import deck_previews, economics, native_presentations as native
from app.prototype.config import cfg
from app.prototype.schemas import Draft

THEMES = [theme['id'] for theme in native.THEMES]


def plan(pages):
    return {'slides': [{'title': f'Транспорт и город: аспект {i + 1}',
                        'subtitle': 'Безопасность на дорогах'} for i in range(pages)]}


def document(template, pages):
    return SimpleNamespace(
        topic='Транспорт и город',
        settings={'presentation_template': template, 'pages': pages, 'subject': 'Транспорт',
                  'doc_type': 'presentation'},
        approved_plan=plan(pages))


def picture(size=(1600, 900), color='#8fb4c9'):
    buffer = io.BytesIO()
    Image.new('RGB', size, color).save(buffer, 'PNG')
    return buffer.getvalue()


def _words(text, limit):
    out = ''
    for word in text.split():
        trial = word if not out else out + ' ' + word
        if len(trial) > limit:
            break
        out = trial
    return out or text[:limit]


def raw_for(layout, index):
    """Valid card content filling the contract budgets (word-aligned)."""
    kind = layout['id']
    spec = native.CONTRACTS[kind]
    base = 'Транспорт и безопасность на дорогах города меняются каждый день вместе с районом'

    def value(limit, seed):
        return _words(base + f' пример {seed}', limit)

    content = {}
    for key, field in spec.items():
        if 'max_chars' in field:
            content[key] = str(index + 1) if key == 'value' else value(field['max_chars'], f'{key}-{index}')
        elif 'item' in field:
            items = []
            for i in range(field.get('max', field['count'])):
                item = {}
                for name, sub in field['item'].items():
                    if name == 'icon':
                        item[name] = native.ICON_CHOICES[i % len(native.ICON_CHOICES)]
                    elif name == 'value':
                        item[name] = str(i + 1)
                    else:
                        item[name] = value(sub['max_chars'], f'{key}-{name}-{i}-{index}')
                items.append(item)
            content[key] = items
        elif 'items' in field:
            content[key] = {
                'title': value(field['title']['max_chars'], f'{key}-title'),
                'items': [value(field['items']['each']['max_chars'], f'{key}-{i}')
                          for i in range(field['items'].get('max', field['items']['count']))],
            }
        elif 'each' in field:
            content[key] = [value(field['each']['max_chars'], f'{key}-{i}')
                            for i in range(field.get('max', field['count']))]
    image = 'A green city street with a tram, cyclists and pedestrians in morning light' if layout.get('image_slot') else ''
    return {'content': content, 'image': image, 'notes': 'Заметка для докладчика.'}


def prepare_all(template, pages):
    doc = document(template, pages)
    layouts = native.select_layouts(doc.settings, doc.approved_plan)
    slides = [native.prepare_slide_content(raw_for(layout, index), layout, plan(pages)['slides'][index],
                                           index, pages)
              for index, layout in enumerate(layouts)]
    return doc, layouts, slides


def build(template, pages=10, images=None):
    doc, layouts, slides = prepare_all(template, pages)
    if images is None:
        images = {}
        for task in native.image_tasks(doc.settings, doc.approved_plan):
            images[(task['slide_index'], task['slot_id'])] = picture()
    return doc, native.build_pptx(doc, {'slides': slides, 'layouts': layouts}, images), layouts, slides


@pytest.mark.parametrize('template', THEMES)
def test_every_theme_builds_a_clean_ten_slide_deck(template):
    doc, data, layouts, slides = build(template, 10)
    native.verify_pptx(data, 10)
    deck = Presentation(io.BytesIO(data))
    assert len(deck.slides) == 10
    assert layouts[0]['id'] == 'cover' and layouts[-1]['id'] == 'closing'
    assert all(layout['role'] == 'body' for layout in layouts[1:-1])
    assert len({layout['id'] for layout in layouts}) >= 5
    tasks = native.image_tasks(doc.settings, doc.approved_plan)
    assert 1 <= len(tasks) <= cfg.PRESENTATION_IMAGE_BUDGET
    assert all(not slide.has_notes_slide or not slide.notes_slide.notes_text_frame.text.strip() for slide in deck.slides)
    with zipfile.ZipFile(io.BytesIO(data)) as package:
        names = package.namelist()
        xml = b' '.join(package.read(name) for name in names if name.endswith('.xml'))
    assert b'Lorem ipsum' not in xml and b'slidesmania' not in xml.lower()
    assert any(name.startswith('ppt/fonts/') for name in names)
    assert b'embeddedFontLst' in zipfile.ZipFile(io.BytesIO(data)).read('ppt/presentation.xml')


@pytest.mark.parametrize('pages', [10, 30])
def test_layout_sequence_is_deterministic_and_never_repeats_neighbours(pages):
    for template in THEMES:
        doc = document(template, pages)
        layouts = native.select_layouts(doc.settings, doc.approved_plan)
        assert len(layouts) == pages
        assert layouts == native.select_layouts(doc.settings, doc.approved_plan)
        assert layouts[0]['id'] == 'cover' and layouts[-1]['id'] == 'closing'
        assert all(a['id'] != b['id'] for a, b in zip(layouts[1:], layouts[2:]))
        tasks = native.image_tasks(doc.settings, doc.approved_plan)
        assert len(tasks) <= cfg.PRESENTATION_IMAGE_BUDGET
        photo_tasks = [task for task in tasks if task['slot_id'] != 'theme']
        assert len(photo_tasks) == sum(bool(layout['image_slot']) for layout in layouts)
        theme_tasks = [task for task in tasks if task['slot_id'] == 'theme']
        assert len(theme_tasks) == (1 if template == 'native-blueprint' else 0)


def test_image_limit_caps_tasks_and_switches_layouts_to_text_twins():
    settings = {'presentation_template': 'native-grid', 'pages': 30, 'image_limit': 2}
    layouts = native.select_layouts(settings, plan(30))
    tasks = native.image_tasks(settings, plan(30))
    assert len(tasks) == 2
    assert sum(bool(layout['image_slot']) for layout in layouts) == 2
    assert layouts[0]['image_slot'] and layouts[0]['id'] == 'cover'
    assert all(a['id'] != b['id'] for a, b in zip(layouts[1:], layouts[2:]))
    zero = native.select_layouts({'presentation_template': 'native-grid', 'pages': 10, 'image_limit': 0}, plan(10))
    assert all(layout['image_slot'] is None for layout in zero)
    assert native.image_tasks({'presentation_template': 'native-grid', 'pages': 10, 'image_limit': 0}, plan(10)) == []


def test_image_task_sizes_match_frame_ratios():
    settings = {'presentation_template': 'native-mono', 'pages': 14}
    layouts = native.select_layouts(settings, plan(14))
    tasks = native.image_tasks(settings, plan(14))
    by_slide = {task['slide_index']: task for task in tasks}
    for layout in layouts:
        if not layout['image_slot']:
            continue
        task = by_slide[layout['index']]
        if layout['id'] == 'photo_circle':
            assert (task['size'], task['aspect_ratio']) == ('1024x1024', '1:1')
        elif layout['id'] in ('photo_full', 'section'):
            assert (task['size'], task['aspect_ratio']) == ('1536x864', '16:9')
        else:
            assert (task['size'], task['aspect_ratio']) == ('1024x1536', '2:3')
        assert task['key'].startswith('image_') and task['slot_id'] == 'photo'


def test_prompt_contract_is_compact_and_free_of_geometry():
    from app.prototype.providers import presentation_call_settings
    settings = {'presentation_template': 'native-atlas', 'pages': 14, 'subject': 'Экология'}
    the_plan = plan(14)
    layouts = native.select_layouts(settings, the_plan)
    for index, layout in enumerate(layouts):
        call = presentation_call_settings(settings, the_plan, index, layout)
        card = call['card']
        assert card['layout'] == layout['id']
        assert card['content'] and all(isinstance(v, dict) for v in card['content'].values())
        assert 'sample' not in repr(card) and 'box' not in repr(card) and 'size_pt' not in repr(card)
        if layout['image_slot']:
            assert card['image']['aspect_ratio'] == layout['image_slot']['aspect_ratio']
            assert 'hint' in card['image']
        else:
            assert card['image'] is None
        for field in card['content'].values():
            if 'max_chars' in field:
                assert field['max_chars'] >= 10 and field['hint']
        assert call['approved_slide'] == the_plan['slides'][index]


def test_prepare_rejects_missing_or_oversized_copy():
    settings = {'presentation_template': 'native-mono', 'pages': 10}
    layouts = native.select_layouts(settings, plan(10))
    cover, cards = layouts[0], layouts[2]
    with pytest.raises(ValueError, match='native_slot_mismatch'):
        native.prepare_slide_content({'content': {}, 'image': 'A city street'}, cover, {}, 0, 10)
    with pytest.raises(ValueError, match='native_slot_mismatch'):
        native.prepare_slide_content({'content': {'title': 'Тема', 'subtitle': 'Подзаголовок'}, 'image': ''},
                                     cover, {}, 0, 10)
    good = {'content': {'title': 'Тема работы', 'subtitle': 'Подзаголовок'}, 'image': 'A city street at dawn'}
    prepared = native.prepare_slide_content(good, cover, {}, 0, 10)
    assert prepared['images'] == {'photo': 'A city street at dawn'}
    with pytest.raises(ValueError, match='native_text_budget'):
        native.prepare_slide_content({'content': {'title': 'Тема' * 60, 'subtitle': 'Подзаголовок'},
                                      'image': 'A city street at dawn'}, cover, {}, 0, 10)
    assert cards['id'] == 'cards'
    with pytest.raises(ValueError, match='native_slot_mismatch'):
        native.prepare_slide_content({'content': {'title': 'Заголовок', 'cards': [{'title': 'Один', 'text': 'Текст'}]}},
                                     cards, {}, 2, 10)
    four = [{'title': f'Карточка {i}', 'text': 'Описание пункта с фактом', 'icon': 'target'} for i in range(6)]
    prepared = native.prepare_slide_content({'content': {'title': 'Заголовок', 'cards': four}}, cards, {}, 2, 10)
    assert len(prepared['content']['cards']) == 4


def test_wrap_and_fit_never_lose_words_and_respect_the_box():
    text = ('Городская среда меняется каждый день вокруг нас, и двор становится удобнее '
            'для жителей: появляются деревья, освещение и безопасные маршруты к школе.')
    size, lines, bleed, needed = native.fit_block(text, 300, 120, 'Golos Text', False, 20, 10, 1.35)
    assert size <= 20 and ' '.join(lines) == ' '.join(text.split())
    assert needed + bleed <= 120.05
    assert all(native.text_width(line, 'Golos Text', False, size) <= 300 + 0.05 for line in lines)
    # A single over-long word is split rather than overflowing the frame.
    long_word = 'Электроэнцефалография'
    size2, lines2, _, _ = native.fit_block(long_word, 80, 60, 'Manrope', True, 30, 10, 1.1)
    assert ''.join(lines2) == long_word
    assert all(native.text_width(line, 'Manrope', True, size2) <= 80 + 0.05 for line in lines2)


@pytest.mark.parametrize('template', ['native-mono', 'native-editorial', 'native-newspaper',
                                      'native-neon', 'native-poster', 'native-magazine', 'native-blueprint',
                                      'native-cinema', 'native-swiss', 'native-atlas'])
def test_text_boxes_never_overlap_and_stay_inside_the_slide(template):
    _, data, _, _ = build(template, 14)
    deck = Presentation(io.BytesIO(data))
    slide_w, slide_h = deck.slide_width, deck.slide_height
    for number, slide in enumerate(deck.slides):
        boxes = []
        for shape in slide.shapes:
            assert shape.left >= -Pt(0.5) and shape.top >= -Pt(0.5)
            assert shape.left + shape.width <= slide_w + Pt(0.5)
            assert shape.top + shape.height <= slide_h + Pt(0.5)
            if shape.has_text_frame and shape.text_frame.text.strip():
                boxes.append((shape.text_frame.text[:24], shape.left, shape.top,
                              shape.left + shape.width, shape.top + shape.height))
        for i, a in enumerate(boxes):
            for b in boxes[i + 1:]:
                width = min(a[3], b[3]) - max(a[1], b[1])
                height = min(a[4], b[4]) - max(a[2], b[2])
                assert width <= Pt(0.5) or height <= Pt(0.5), (number + 1, a[0], b[0])


def test_every_prepared_text_lands_on_the_slide_whole():
    doc, layouts, slides = prepare_all('native-editorial', 14)
    texts = []
    for layout, slide in zip(layouts, slides):
        for key, value in slide['content'].items():
            if isinstance(value, str) and value.strip():
                texts.append((' '.join(value.split()).upper() if layout['id'] == 'quote' and key == 'title'
                              else ' '.join(value.split()), layout['id'], key))
    data = native.build_pptx(doc, {'slides': slides, 'layouts': layouts}, {})
    deck = Presentation(io.BytesIO(data))
    page_text = []
    for slide in deck.slides:
        chunks = []
        for shape in slide.shapes:
            if shape.has_text_frame and shape.text_frame.text.strip():
                chunks.append(' '.join(part.text for part in shape.text_frame.paragraphs))
        page_text.append(' '.join(' '.join(chunks).split()))
    for text, kind, key in texts:
        if key in ('value', 'label') or len(text) < 3:
            continue
        assert any(text in page for page in page_text), (kind, key, text[:50])


def test_images_are_centre_cropped_to_the_frame_and_masked():
    doc, layouts, slides = prepare_all('native-mono', 14)
    wide = picture((1600, 400), '#336699')
    images = {(task['slide_index'], task['slot_id']): wide
              for task in native.image_tasks(doc.settings, doc.approved_plan)}
    data = native.build_pptx(doc, {'slides': slides, 'layouts': layouts}, images)
    deck = Presentation(io.BytesIO(data))
    frames = 0
    for number, slide in enumerate(deck.slides):
        layout = layouts[number]
        for shape in slide.shapes:
            if shape.shape_type is not None and hasattr(shape, 'image'):
                frames += 1
                with Image.open(io.BytesIO(shape.image.blob)) as image:
                    ratio = image.width / image.height
                frame_ratio = shape.width / shape.height
                assert abs(ratio - frame_ratio) / frame_ratio < 0.03, (layout['id'], ratio, frame_ratio)
        if layout['id'] == 'photo_circle':
            pic = next(shape for shape in slide.shapes if hasattr(shape, 'image'))
            geom = pic._element.spPr.find(
                '{http://schemas.openxmlformats.org/drawingml/2006/main}prstGeom')
            assert geom.get('prst') == 'ellipse'
    assert frames == 6
    # A round-rect theme clips the square frame with a rounded rectangle instead.
    doc_r, layouts_r, slides_r = prepare_all('native-grid', 14)
    data_r = native.build_pptx(doc_r, {'slides': slides_r, 'layouts': layouts_r}, images)
    deck_r = Presentation(io.BytesIO(data_r))
    index = next(i for i, layout in enumerate(layouts_r) if layout['id'] == 'photo_circle')
    pic = next(shape for shape in deck_r.slides[index].shapes if hasattr(shape, 'image'))
    geom = pic._element.spPr.find('{http://schemas.openxmlformats.org/drawingml/2006/main}prstGeom')
    assert geom.get('prst') == 'ellipse'


def _luminance(value):
    digits = value.lstrip('#')
    channels = [int(digits[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast(a, b):
    high, low = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def test_palette_contrast_keeps_text_readable():
    for theme in native.THEMES:
        surface_ink = theme.get('surface_ink', theme['ink'])
        surface_muted = theme.get('surface_muted', theme['muted'])
        for fg, bg, minimum in (
            (theme['ink'], theme['bg'], 4.5), (surface_ink, theme['surface'], 4.5),
            (surface_muted, theme['surface'], 4.5),
            (theme['muted'], theme['bg'], 4.5), (theme['accent_text'], theme['bg'], 4.5),
            (theme['on_accent'], theme['accent'], 3.0),
        ):
            assert _contrast(fg, bg) >= minimum, (theme['id'], fg, bg, round(_contrast(fg, bg), 2))


def test_scene_conflict_catches_repeated_objects_but_not_different_scenes():
    solar = 'A solar panel array on a roof under bright sun, wide shot'
    assert native.scene_conflict(solar, [solar])
    assert native.scene_conflict(solar, ['A solar panel array on a roof, wide photograph'])
    assert not native.scene_conflict('A worker installing solar panels on a factory roof',
                                     ['A scientist testing water filters in a laboratory'])
    assert not native.scene_conflict('A solar panel array on a roof', ['Panels on a roof'])


@pytest.mark.parametrize('template', THEMES)
def test_every_image_slot_uses_a_provider_supported_size_and_ratio(template):
    from app.prototype import presentations
    allowed = presentations.IMAGE_SIZE_RATIOS
    settings = {'presentation_template': template, 'pages': 14}
    layouts = native.select_layouts(settings, plan(14))
    assert any(layout['image_slot'] for layout in layouts)
    for layout in layouts:
        if layout['image_slot']:
            assert layout['image_slot']['size'] in allowed
            assert layout['image_slot']['aspect_ratio'] == allowed[layout['image_slot']['size']]
    for task in native.image_tasks(settings, plan(14)):
        assert task['size'] in allowed
        assert task['aspect_ratio'] == allowed[task['size']]


def test_catalogue_matches_theme_definitions_and_defaults():
    catalog = native.catalog()
    assert [entry['id'] for entry in catalog] == THEMES
    assert len(catalog) == 11 and len(set(THEMES)) == 11
    for entry in catalog:
        assert len(entry['colors']) == 3 and entry['fonts']
        assert entry['preview_count'] == native.PREVIEW_SLIDES == 14
        assert entry['preview_format'] == 'webp' and not entry.get('hidden')
    default = Draft(topic='Экологические технологии', doc_type='presentation', anonymized=True)
    assert default.presentation_template == 'native-mono'
    assert native.is_native({'presentation_template': 'native-blueprint'})
    assert native.is_native({'presentation_template': 'native-newspaper'})
    with pytest.raises(ValueError):
        Draft(topic='Экологические технологии', doc_type='presentation', anonymized=True,
              presentation_template='not-a-theme')


def test_economics_keep_the_margin_target_for_every_theme():
    assert economics.image_budget() >= cfg.PRESENTATION_IMAGE_BUDGET
    for pages in (10, 30):
        for entry in native.catalog():
            tasks = native.image_tasks({'presentation_template': entry['id'], 'pages': pages}, plan(pages))
            estimate = economics.estimate(pages, len(tasks), unit=economics.IMAGE_COST_WORST_KOPECKS)
            assert estimate['meets_target'], (entry['id'], pages, estimate)
            assert estimate['profit_kopecks'] >= economics.PRICE_KOPECKS // 2


@pytest.mark.skipif(not Path(cfg.SOFFICE).is_file(), reason='LibreOffice is not installed')
def test_demo_deck_renders_to_a_valid_pdf():
    settings = {'presentation_template': 'native-grid', 'pages': native.PREVIEW_SLIDES,
                'subject': deck_previews.DEMO_SUBJECT, 'doc_type': 'presentation'}
    the_plan = deck_previews.demo_plan()
    doc = SimpleNamespace(settings=settings, approved_plan=the_plan, topic=deck_previews.DEMO_TOPIC)
    layouts = native.select_layouts(settings, the_plan)
    assert [layout['id'] for layout in layouts] == native.LAYOUT_IDS
    slides = [native.prepare_slide_content(raw, layout, the_plan['slides'][index], index, len(layouts))
              for index, (layout, raw) in enumerate(zip(layouts, deck_previews.demo_slides()))]
    data = native.build_pptx(doc, {'slides': slides, 'layouts': layouts}, {})
    native.verify_pptx(data, len(layouts))
    pdf = native.build_pdf_from_pptx(data)
    native.verify_pdf(pdf, len(layouts))
    reader = PdfReader(io.BytesIO(pdf))
    assert len(reader.pages) == native.PREVIEW_SLIDES
    assert 'Городская среда' in ' '.join(reader.pages[0].extract_text().split())
