"""End-to-end presentation through the real deck engine, offline.

Fake text and image adapters only: no provider request is made. This exercises
create -> plan -> approve -> order -> worker -> download with the real engine.
"""
import io
import zipfile
from pathlib import Path

import pytest
from PIL import Image
from pptx import Presentation
from pypdf import PdfReader
from sqlalchemy import select

from app.prototype import presentations
from app.prototype.config import cfg
from app.prototype.models import DB, Job
from app.prototype.worker import run_one
from .helpers import signup

TEMPLATE = 'native-grid'
PAGES = 10
PLAN = {'slides': [{'title': f'Инфраструктура города: направление {i + 1}',
                    'subtitle': 'Городская среда и транспорт'} for i in range(PAGES)]}
FILLER = 'Городская среда и транспорт меняются вместе с районом'


def cut(text, limit):
    out = ''
    for word in text.split():
        trial = word if not out else out + ' ' + word
        if len(trial) > limit:
            break
        out = trial
    return out or text[:limit]


def fill_contract(contract, seed):
    content = {}
    for key, spec in contract.items():
        if 'max_chars' in spec:
            if key == 'value':
                content[key] = str(seed % 9 + 1)
            else:
                content[key] = cut(f'{FILLER} {seed}', spec['max_chars'])
        elif 'item' in spec:
            items = []
            for i in range(spec['count']):
                item = {}
                for field, sub in spec['item'].items():
                    if field == 'icon':
                        item[field] = sub['choices'][i % len(sub['choices'])]
                    elif field == 'value':
                        item[field] = str(i + 1)
                    else:
                        item[field] = cut(f'Пункт {i + 1}: {FILLER}', sub['max_chars'])
                items.append(item)
            content[key] = items
        elif 'items' in spec:
            content[key] = {
                'title': cut(f'Колонка {seed}', spec['title']['max_chars']),
                'items': [cut(f'Пункт {i + 1}: {FILLER}', spec['items']['each']['max_chars'])
                          for i in range(spec['items']['count'])],
            }
        elif 'each' in spec:
            content[key] = [cut(f'Вывод {i + 1}: {FILLER} {seed}', spec['each']['max_chars'])
                            for i in range(spec['count'])]
    return content


class NativeAI:
    def __init__(self):
        self.cards = 0
        self.frames = 0

    def generate(self, topic, headings, step, settings=None, preflight=False):
        if step == 'plan':
            return PLAN, 300
        card = settings['card']
        self.cards += 1
        content = fill_contract(card['content'], self.cards)
        image = ''
        if card['image'] is not None:
            scenes = ['A tram crossing a green city square at sunrise',
                      'Cyclists on a tree-lined bike lane in the city center',
                      'Workers planting trees in a courtyard with new benches',
                      'A pedestrian street with wide pavements and warm lights',
                      'Aerial view of a green residential district in autumn light']
            image = scenes[self.frames % len(scenes)]
            self.frames += 1
        return {'content': content, 'image': image, 'notes': 'Ключевая мысль слайда.'}, 320


@pytest.fixture
def native_env(monkeypatch):
    monkeypatch.setattr(cfg, 'MOCK_PAYMENTS', True)
    monkeypatch.setattr(cfg, 'IMAGE_API_KEY', 'explicit-native-engine-test')
    monkeypatch.setattr(presentations, 'check_image_capacity',
                        lambda *args, **kwargs: {'required_units': 0, 'available_units': 0})
    calls = []
    buffer = io.BytesIO()
    Image.new('RGB', (768, 768), '#9db8c9').save(buffer, 'PNG')
    picture = buffer.getvalue()

    def generate(prompt, style, **kwargs):
        calls.append((prompt, style, kwargs))
        return picture

    monkeypatch.setattr(presentations, 'generate_image', generate)
    return calls


@pytest.fixture
def real_pdf(monkeypatch):
    executable = Path(cfg.SOFFICE)
    if not executable.is_file():
        pytest.skip('LibreOffice is not installed')
    return executable


def order(client, monkeypatch, template=TEMPLATE):
    signup(client)
    created = client.post('/api/v1/documents', json={
        'doc_type': 'presentation', 'topic': 'Городская инфраструктура и транспорт',
        'anonymized': True, 'pages': PAGES, 'subject': 'Градостроительство',
        'presentation_template': template})
    assert created.status_code == 202, created.text
    document = created.json()['document_id']
    ai = NativeAI()
    run_one(ai)
    assert client.put(f'/api/v1/documents/{document}/plan', json=PLAN).status_code == 200
    approval = client.post(f'/api/v1/documents/{document}/approve')
    assert approval.status_code == 200, approval.text
    purchased = client.post(f'/api/v1/documents/{document}/orders',
                            json={'method': 'cash', 'approval_hash': approval.json()['approval_hash']})
    assert purchased.status_code == 202, purchased.text
    return document, ai


@pytest.mark.parametrize('template', ['native-grid', 'native-cinema', 'native-swiss', 'native-atlas', 'native-blueprint'])
def test_real_engine_completes_and_delivers_clean_files(client, monkeypatch, native_env, real_pdf, template):
    document, ai = order(client, monkeypatch, template)
    job = None
    for _ in range(24):
        run_one(ai)
        with DB() as db:
            job = db.scalar(select(Job).where(Job.document_id == document, Job.kind == 'document'))
            if job and job.state == 'completed':
                break
    assert job.state == 'completed', (job.state, job.stage, job.error, job.metrics.get('last_error'))
    view = client.get(f'/api/v1/documents/{document}').json()
    assert view['state'] == 'completed'
    assert 1 <= len(native_env) <= cfg.PRESENTATION_IMAGE_BUDGET
    assert {call[2].get('aspect_ratio') for call in native_env} <= set(presentations.IMAGE_SIZE_RATIOS.values())
    pptx = client.get(f'/api/v1/deliveries/{view["delivery_id"]}/pptx')
    pdf = client.get(f'/api/v1/deliveries/{view["delivery_id"]}/pdf')
    assert pptx.status_code == 200 and pdf.status_code == 200
    deck = Presentation(io.BytesIO(pptx.content))
    assert len(deck.slides) == PAGES
    assert len(PdfReader(io.BytesIO(pdf.content)).pages) == PAGES
    with zipfile.ZipFile(io.BytesIO(pptx.content)) as package:
        xml = b' '.join(package.read(name) for name in package.namelist() if name.endswith('.xml'))
        assert any(name.startswith('ppt/fonts/') for name in package.namelist())
    for leak in (b'slidesmania', b'reallygreatsite', b'Lorem ipsum', b'Presented by James Porter'):
        assert leak not in xml
    assert all(not slide.has_notes_slide or not slide.notes_slide.notes_text_frame.text.strip() for slide in deck.slides)

def speech_order(client, monkeypatch, template='native-swiss'):
    signup(client)
    created = client.post('/api/v1/documents', json={
        'doc_type': 'presentation', 'topic': 'Городская инфраструктура и транспорт',
        'anonymized': True, 'pages': PAGES, 'subject': 'Градостроительство',
        'presentation_template': template, 'include_speech': True})
    assert created.status_code == 202, created.text
    document = created.json()['document_id']
    ai = NativeAI()
    run_one(ai)
    assert client.put(f'/api/v1/documents/{document}/plan', json=PLAN).status_code == 200
    approval = client.post(f'/api/v1/documents/{document}/approve')
    assert approval.status_code == 200, approval.text
    assert approval.json()['speech_kopecks'] == 4000
    assert approval.json()['price_kopecks'] == 14000
    purchased = client.post(f'/api/v1/documents/{document}/orders',
                            json={'method': 'cash', 'approval_hash': approval.json()['approval_hash']})
    assert purchased.status_code == 202, purchased.text
    assert purchased.json()['amount_kopecks'] == 14000
    return document, ai


def test_speech_plan_is_delivered_as_separate_docx_and_slides_have_no_notes(client, monkeypatch, native_env, real_pdf):
    document, ai = speech_order(client, monkeypatch)
    job = None
    for _ in range(30):
        run_one(ai)
        with DB() as db:
            job = db.scalar(select(Job).where(Job.document_id == document, Job.kind == 'document'))
            if job and job.state == 'completed':
                break
    assert job.state == 'completed', (job.state, job.stage, job.error, job.metrics.get('last_error'))
    view = client.get(f'/api/v1/documents/{document}').json()
    assert view['state'] == 'completed' and view['speech_available'] is True
    pptx = client.get(f'/api/v1/deliveries/{view["delivery_id"]}/pptx')
    assert pptx.status_code == 200
    deck = Presentation(io.BytesIO(pptx.content))
    assert len(deck.slides) == PAGES
    assert all(not slide.has_notes_slide or not slide.notes_slide.notes_text_frame.text.strip()
               for slide in deck.slides)
    speech = client.get(f'/api/v1/deliveries/{view["delivery_id"]}/speech')
    assert speech.status_code == 200
    assert 'wordprocessingml' in speech.headers['content-type']
    from docx import Document as Word
    word = Word(io.BytesIO(speech.content))
    text = '\n'.join(p.text for p in word.paragraphs)
    assert 'Сценарий выступления' in text
    assert 'Слайд 1 — «' in text and 'Переключите на слайд 10 —' in text
    assert text.count('Переключите на слайд') == PAGES - 1
    assert 'Ключевая мысль слайда.' in text
    assert 'Что рассказать.' not in text and 'Опорные тезисы' not in text
    cue = next(p for p in word.paragraphs if 'Переключите на слайд 2' in p.text)
    assert cue.runs and all(run.bold for run in cue.runs)
    assert 'filename*=UTF-8' in speech.headers['content-disposition']
    assert client.get(f'/api/v1/deliveries/{view["delivery_id"]}/pdf').status_code == 200


def test_speech_option_toggles_price_and_locks_after_order(client, monkeypatch):
    signup(client); monkeypatch.setattr(cfg, 'MOCK_PAYMENTS', True)
    created = client.post('/api/v1/documents', json={
        'doc_type': 'presentation', 'topic': 'Городская инфраструктура и транспорт',
        'anonymized': True, 'pages': PAGES, 'subject': 'Градостроительство',
        'presentation_template': 'native-swiss'})
    assert created.status_code == 202, created.text
    document = created.json()['document_id']
    ai = NativeAI(); run_one(ai)
    assert client.put(f'/api/v1/documents/{document}/plan', json=PLAN).status_code == 200
    toggled = client.put(f'/api/v1/documents/{document}/options', json={'include_speech': True})
    assert toggled.status_code == 200, toggled.text
    assert toggled.json()['settings']['include_speech'] is True
    assert toggled.json()['quote']['price_kopecks'] == 14000
    assert toggled.json()['quote']['speech_kopecks'] == 4000
    assert toggled.json()['approval_hash'] is None
    approval = client.post(f'/api/v1/documents/{document}/approve').json()
    assert approval['price_kopecks'] == 14000
    order = client.post(f'/api/v1/documents/{document}/orders',
                        json={'method': 'cash', 'approval_hash': approval['approval_hash']})
    assert order.status_code == 202 and order.json()['amount_kopecks'] == 14000
    assert client.put(f'/api/v1/documents/{document}/options', json={'include_speech': False}).status_code == 409


def test_speech_delivery_is_hidden_when_not_purchased(client, monkeypatch, native_env, real_pdf):
    document, ai = order(client, monkeypatch)
    job = None
    for _ in range(24):
        run_one(ai)
        with DB() as db:
            job = db.scalar(select(Job).where(Job.document_id == document, Job.kind == 'document'))
            if job and job.state == 'completed':
                break
    assert job.state == 'completed'
    view = client.get(f'/api/v1/documents/{document}').json()
    assert view['speech_available'] is False
    assert client.get(f'/api/v1/deliveries/{view["delivery_id"]}/speech').status_code == 404


def test_speech_flag_is_validated_and_strict(client):
    signup(client)
    strict = client.post('/api/v1/documents', json={
        'doc_type': 'presentation', 'topic': 'Городская инфраструктура и транспорт',
        'anonymized': True, 'pages': PAGES, 'include_speech': 'true'})
    assert strict.status_code == 422
    abstract = client.post('/api/v1/documents', json={
        'doc_type': 'abstract', 'topic': 'Городская инфраструктура и транспорт',
        'anonymized': True, 'pages': 10, 'chapters': 2, 'include_speech': True})
    assert abstract.status_code == 422
