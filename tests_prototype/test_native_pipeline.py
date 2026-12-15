"""Deck-engine worker contract with local doubles only (no provider calls)."""
import io
import sys
import types
from pathlib import Path

import pytest
from sqlalchemy import select
from PIL import Image
from pptx import Presentation
from pptx.util import Inches
from reportlab.pdfgen import canvas
from pypdf import PdfReader

from app.prototype import documents, presentations
from app.prototype.config import cfg
from app.prototype.models import DB, Document, Job
from app.prototype.worker import run_one
from app.prototype.providers import ProviderError, presentation_call_settings
from .helpers import signup

PLAN = {'slides': [{'title': f'Автомобили: аспект {i + 1}', 'subtitle': 'Содержание по теме транспорта'}
                   for i in range(10)]}


class NativeAI:
    def __init__(self):
        self.settings = []

    def generate(self, topic, headings, step, settings=None):
        if step == 'plan':
            return PLAN, 200
        self.settings.append(settings)
        card = settings['card']
        content = {}
        for key, spec in card['content'].items():
            if 'max_chars' in spec:
                content[key] = 'Транспорт и безопасность'[:spec['max_chars']]
            else:
                content[key] = [] if not isinstance(spec, dict) else 'Транспорт'
        if card['layout'] in ('cover', 'closing', 'section', 'statement', 'split_photo', 'photo_full',
                              'photo_bleed_left', 'photo_circle', 'quote', 'bullets', 'cards', 'stats',
                              'steps', 'compare'):
            content = {'title': 'Транспорт и город'}
            if 'subtitle' in card['content']:
                content['subtitle'] = 'Безопасность на дорогах'
            if 'text' in card['content']:
                content['text'] = 'Городской транспорт и безопасность'
            if 'lead' in card['content']:
                content['lead'] = 'Короткая вводная фраза'
            if 'source' in card['content']:
                content['source'] = 'Вывод'
            if 'bullets' in card['content']:
                content['bullets'] = ['Первый тезис', 'Второй тезис', 'Третий тезис']
            if 'cards' in card['content']:
                content['cards'] = [{'title': 'Карточка', 'text': 'Описание', 'icon': 'target'} for _ in range(3)]
            if 'metrics' in card['content']:
                content['metrics'] = [{'value': str(i + 1), 'label': 'Подпись'} for i in range(3)]
            if 'steps' in card['content']:
                content['steps'] = [{'title': 'Шаг', 'text': 'Описание шага'} for _ in range(3)]
            if 'left' in card['content']:
                content['left'] = {'title': 'Первое', 'items': ['Пункт один', 'Пункт два']}
                content['right'] = {'title': 'Второе', 'items': ['Пункт один', 'Пункт два']}
        image = ''
        if card['image']:
            image = f'Automotive transport scene {len(self.settings)}, {card["image"]["aspect_ratio"]} composition'
        return {'content': content, 'image': image, 'notes': 'Ключевой смысл для выступления.'}, 300


@pytest.fixture
def native_double(monkeypatch):
    """Worker contract only; the real engine has its own tests."""
    import app.prototype as package
    native = types.ModuleType('app.prototype.native_presentations')
    state = {'with_images': True, 'image_calls': [], 'capacity': [], 'render_images': None, 'revision': 'stable'}

    def layouts(settings, plan=None):
        result = []
        for i in range(settings['pages']):
            image = None
            if state['with_images'] and i in (0, 2):
                image = ({'id': 'photo', 'size': '1024x1536', 'aspect_ratio': '2:3'} if i == 0
                         else {'id': 'photo', 'size': '1024x1024', 'aspect_ratio': '1:1'})
            result.append({'index': i, 'id': 'cover' if i == 0 else 'closing' if i == 9 else 'cards',
                           'role': 'cover' if i == 0 else 'closing' if i == 9 else 'body',
                           'image_slot': image, 'revision': state['revision'],
                           'fields': {'title': {'max_chars': 60, 'hint': 'заголовок'}, 'text': {'max_chars': 120, 'hint': 'текст'}}})
        return result

    def tasks(settings, plan=None):
        result = []
        for i, layout in enumerate(layouts(settings, plan)):
            if layout['image_slot']:
                result.append({**layout['image_slot'], 'key': f'image_{len(result) + 1}',
                               'slide_index': i, 'slot_id': 'photo'})
        return result

    def pipeline(plan, settings=None):
        count = settings['pages']
        images = tasks(settings, plan)
        return ([(f'slide_{i + 1}', f'Слайд {i + 1}', 30 / count if images else 80 / count) for i in range(count)] +
                [(t['key'], 'Иллюстрация', 50 / len(images)) for t in images] +
                [('validation', 'Проверка', 5), ('pptx', 'PowerPoint', 7), ('pdf', 'PDF', 8)])

    def prompt_contract(layout):
        return {'layout': layout['id'], 'role': layout['role'], 'content': layout['fields'],
                'image': {'aspect_ratio': layout['image_slot']['aspect_ratio'], 'max_chars': 420, 'hint': 'сцена'}
                if layout['image_slot'] else None}

    def prepare(value, layout, approved, index, total):
        assert set(value['content']) == set(layout['fields'])
        if layout['image_slot'] and not value['image']:
            raise ValueError('native_slot_mismatch')
        return {'layout': layout['id'], 'content': value['content'],
                'images': {'photo': value['image']} if value['image'] else {}, 'notes': value['notes']}

    def build(doc, content, images):
        state['render_images'] = images
        assert len(content['layouts']) == 10
        deck = Presentation()
        deck.slide_width = Inches(16)
        deck.slide_height = Inches(9)
        for i, value in enumerate(content['slides']):
            slide = deck.slides.add_slide(deck.slide_layouts[6])
            slide.shapes.add_textbox(Inches(1), Inches(1), Inches(9), Inches(2)).text = str(value['content'])
            for (index, slot), data in images.items():
                if index == i:
                    slide.shapes.add_picture(io.BytesIO(data), Inches(10), Inches(1), Inches(3), Inches(3))
        result = io.BytesIO()
        deck.save(result)
        return result.getvalue()

    def pdf(data):
        assert len(Presentation(io.BytesIO(data)).slides) == 10
        out = io.BytesIO()
        page = canvas.Canvas(out)
        for i in range(10):
            page.drawString(40, 700, f'Slide {i + 1}')
            page.showPage()
        page.save()
        return out.getvalue()

    native.is_native = lambda settings: settings.get('presentation_template') == 'native-test'
    native.select_layouts = layouts
    native.image_tasks = tasks
    native.pipeline = pipeline
    native.prompt_contract = prompt_contract
    native.prepare_slide_content = prepare
    native.build_pptx = build
    native.build_pdf_from_pptx = pdf
    native.verify_pptx = lambda data, count: len(Presentation(io.BytesIO(data)).slides) == count
    native.verify_pdf = lambda data, count: len(PdfReader(io.BytesIO(data)).pages) == count
    monkeypatch.setitem(sys.modules, 'app.prototype.native_presentations', native)
    monkeypatch.setattr(package, 'native_presentations', native, raising=False)
    original_pipeline = documents.pipeline
    monkeypatch.setattr(documents, 'pipeline',
                        lambda plan, settings=None: pipeline(plan, settings) if native.is_native(settings or {}) else original_pipeline(plan, settings))
    monkeypatch.setattr(cfg, 'MOCK_PAYMENTS', True)
    monkeypatch.setattr(cfg, 'IMAGE_API_KEY', 'explicit-native-test-key')
    monkeypatch.setattr(presentations, 'check_image_capacity',
                        lambda db, count, exclude_document_id=None: state['capacity'].append(count))
    buffer = io.BytesIO()
    Image.new('RGB', (640, 640), '#c4dbe8').save(buffer, format='PNG')
    image = buffer.getvalue()

    def generate(prompt, style, **kwargs):
        state['image_calls'].append((prompt, style, kwargs))
        return image

    monkeypatch.setattr(presentations, 'generate_image', generate)
    monkeypatch.setattr(presentations, 'verify_pptx', native.verify_pptx)
    return state, native


def order(client):
    signup(client)
    data = {'doc_type': 'presentation', 'topic': 'Современные автомобили и безопасность',
            'anonymized': True, 'pages': 10, 'presentation_template': 'native-test'}
    created = client.post('/api/v1/documents', json=data)
    assert created.status_code == 202, created.text
    docid = created.json()['document_id']
    ai = NativeAI()
    run_one(ai)
    approval = client.post('/api/v1/documents/' + docid + '/approve')
    assert approval.status_code == 200, approval.text
    purchased = client.post('/api/v1/documents/' + docid + '/orders',
                            json={'method': 'cash', 'approval_hash': approval.json()['approval_hash']})
    assert purchased.status_code == 202, purchased.text
    return docid, ai, purchased.json()['id']


@pytest.mark.parametrize('with_images', [False, True])
def test_native_pipeline_uses_card_contract_and_existing_frames(client, monkeypatch, native_double, with_images):
    state, native = native_double
    state['with_images'] = with_images
    if not with_images:
        monkeypatch.setattr(cfg, 'IMAGE_API_KEY', '')
    docid, ai, orderid = order(client)
    for _ in range(17):
        run_one(ai)
    view = client.get('/api/v1/documents/' + docid).json()
    assert view['state'] == 'completed', [(j['stage'], j['status'], j['error']) for j in view['jobs']]
    assert len(state['image_calls']) == (2 if with_images else 0)
    assert len(ai.settings) == 10
    card = ai.settings[0]['card']
    assert card['layout'] == 'cover'
    assert (card['image']['aspect_ratio'] == '2:3') if with_images else (card['image'] is None)
    assert 'max_chars' in card['content']['title'] and card['content']['title']['hint']
    assert 'sample' not in repr(ai.settings[0]['card'])
    if with_images:
        assert set(state['render_images']) == {(0, 'photo'), (2, 'photo')}
        assert [x[2]['aspect_ratio'] for x in state['image_calls']] == ['2:3', '1:1']
        assert [x[2]['size'] for x in state['image_calls']] == ['1024x1536', '1024x1024']
        assert ai.settings[3]['previous_image_scenes']
    else:
        assert state['render_images'] == {} and not state['capacity']
    assert client.get(f'/api/v1/deliveries/{view["delivery_id"]}/pptx').status_code == 200
    assert client.get(f'/api/v1/deliveries/{view["delivery_id"]}/pdf').status_code == 200
    with DB() as db:
        job = db.scalar(select(Job).where(Job.order_id == orderid))
        assert 'native_layouts' not in job.metrics and 'native_image_tasks' not in job.metrics
    assert not list((cfg.DATA_DIR / 'documents').glob(docid + '-image-*.png'))


def test_native_layout_mutation_stops_before_images(client, native_double):
    state, native = native_double
    docid, ai, orderid = order(client)
    run_one(ai)
    state['revision'] = 'changed'
    run_one(ai)
    with DB() as db:
        job = db.scalar(select(Job).where(Job.order_id == orderid))
        assert job.state == 'paused' and job.error == 'invalid_document_content'
    assert not state['image_calls']


def test_real_engine_card_contract_has_no_geometry():
    from app.prototype import native_presentations as native
    settings = {'presentation_template': 'native-blueprint', 'pages': 14, 'subject': 'Океанология'}
    plan = {'slides': [{'title': f'Океан: аспект {i + 1}', 'subtitle': 'Течения и климат'} for i in range(14)]}
    layouts = native.select_layouts(settings, plan)
    calls = [presentation_call_settings(settings, plan, index, layout) for index, layout in enumerate(layouts)]
    assert all('card' in call and 'native_layout' not in call for call in calls)
    text = repr([call['card'] for call in calls])
    assert 'box' not in text and 'size_pt' not in text and 'sample' not in text
    assert sum(bool(call['card']['image']) for call in calls) == sum(task['slot_id'] != 'theme' for task in native.image_tasks(settings, plan))
    for layout in layouts:
        assert layout['id'] in native.CONTRACTS
