"""Word layout contracts and real pagination."""
import io
from types import SimpleNamespace
import pytest
from docx import Document
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
from pypdf import PdfReader
from app.prototype import documents
from app.prototype.layout import normalize, body_units
from app.prototype.schemas import Draft

PLAN={'chapters':[{'title':'Принципы сохранения данных','sections':['Классификация информации','Выбор стратегии']},
                  {'title':'Контроль восстановления','sections':['Проверка копий','Оценка результата']} ]}


def fixture_document(pages):
    d=SimpleNamespace(id='layout-test',topic='Резервное копирование учебных данных',doc_type='abstract',
        settings={'pages':pages,'chapters':2,'subject':'Информатика'},
        approved_plan=PLAN,title_data={'name':'Тестовый автор','year':2026,'title_defaults':{
            'university':'Тестовый университет','department':'Информационные системы','studentName':'Автор А. А.',
            'supervisor':'Руководитель Б. Б.','city':'Тестовый город','group':'ТЕСТ-1'}})
    units=documents.freeze_units(d.settings,PLAN)
    text=('Сохранение данных - важная часть работы информационной системы. '
          'Резервная копия позволяет восстановить сведения после сбоя оборудования. '
          'Качество копирования проверяют с помощью контрольного восстановления. ')
    steps={u['key']:{'paragraphs':[text]*2,'table':None} for u in units if u['key'] not in ('validation','docx','pdf')}
    steps['bibliography']={'paragraphs':['Список использованных источников','1. Тестовый источник для проверки оформления. '
                                        'Издание используется только в автоматическом тесте и не является научной библиографией.'],'table':None}
    steps['intro']['paragraphs'][0]=steps['intro']['paragraphs'][0].replace(' - ',' — ')
    return d,units,steps


def test_word_structure_uses_native_toc_and_flowing_subsections():
    d,units,steps=fixture_document(10)
    data=documents.build(d,steps,units)
    word=Document(io.BytesIO(data))
    assert word.sections[0].right_margin.cm==pytest.approx(1.5,abs=.01)
    assert word.sections[0].different_first_page_header_footer
    city = next(p for p in word.paragraphs if p.text=='Тестовый город, 2026')
    assert city.style.name=='Normal' and city._p.xpath('./w:pPr/w:framePr')
    text='\n'.join(p.text for p in word.paragraphs)
    assert 'Автор А. А.' in text and 'Руководитель Б. Б.' in text and 'ТЕСТ-1' in text
    assert '—' not in text and '–' not in text
    assert sum(p.text=='СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ' for p in word.paragraphs)==1
    assert not any(p.text=='Список использованных источников' for p in word.paragraphs)
    assert 'TOC ' in word._element.xml
    for p in word.paragraphs:
        assert not p.style.name.startswith('Heading')
        if p.style.name in ('GostSection','GostChapter','GostSubsection'):
            assert p.style.element.pPr.find(qn('w:outlineLvl')).get(qn('w:val'))=='9'
        if p.style.name=='GostSubsection':
            assert not p.paragraph_format.page_break_before
        if p.style.name=='GostChapter':
            assert p.paragraph_format.page_break_before
        if p.style.name=='Normal' and p.text:
            assert p.style.paragraph_format.alignment==WD_ALIGN_PARAGRAPH.JUSTIFY
    assert max(u['page'] for u in body_units(PLAN,d.settings))==8


@pytest.mark.parametrize('pages',[7,10])
def test_real_pdf_actual_pages_and_clickable_contents(pages):
    d,units,steps=fixture_document(pages)
    d.file_bytes=None
    documents.store(d,documents.build(d,steps,units),'formatting')
    documents.convert_pdf(d)
    pdf=PdfReader(io.BytesIO(documents.read_pdf(d)))
    assert len(pdf.pages)==d.actual_pages
    assert 'Тестовый университет' in pdf.pages[0].extract_text()
    assert 'СОДЕРЖАНИЕ' in pdf.pages[1].extract_text()
    assert 'ВВЕДЕНИЕ' in pdf.pages[2].extract_text()
    assert 'ЗАКЛЮЧЕНИЕ' in pdf.pages[-2].extract_text()
    assert 'СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ' in pdf.pages[-1].extract_text()
    contents=Document(io.BytesIO(documents.read(d)))
    toc = contents._element.xpath('//w:instrText')
    assert any('TOC' in field.text for field in toc)
    assert contents._element.xpath('//w:hyperlink[@w:anchor]')
    assert 'ВВЕДЕНИЕ' in pdf.pages[1].extract_text()
    for name in ('Normal','GostChapter','GostSection','GostSubsection'):
        levels = contents.styles[name].element.xpath('./w:pPr/w:outlineLvl')
        assert all(level.get(qn('w:val'))=='9' for level in levels)


def test_impossible_volume_rejected_before_ai():
    with pytest.raises(ValueError): Draft(topic='Тестовая учебная тема',pages=6,chapters=2,anonymized=True)
    with pytest.raises(ValueError): Draft(topic='Тестовая учебная тема',pages=7,chapters=3,anonymized=True)


def test_table_caption_is_numbered_by_server_above_table():
    d,units,steps=fixture_document(7)
    steps['section_0']['table']={'headers':['Метод','Результат'],'rows':[['Копирование','Проверка']],
                                  'caption':'Таблица 99 — Сравнение вариантов'}
    word=Document(io.BytesIO(documents.build(d,steps,units)))
    caption=next(p for p in word.paragraphs if p.text=='Таблица 1 - Сравнение вариантов')
    assert caption.alignment==WD_ALIGN_PARAGRAPH.LEFT
    assert caption.paragraph_format.first_line_indent.cm==0
    assert caption._p.getnext().tag==qn('w:tbl')
    assert word.tables[0].rows[0]._tr.trPr.find(qn('w:tblHeader')) is not None


def test_long_section_is_repaired_without_losing_known_usage(client,monkeypatch):
    from app.prototype.config import cfg
    from app.prototype.models import DB,Job
    from app.prototype.worker import run_one
    from sqlalchemy import select
    from .helpers import signup,TestAI
    from .test_studio_v2 import approved
    signup(client);monkeypatch.setattr(cfg,'MOCK_PAYMENTS',True)
    did,signature=approved(client)
    client.post('/api/v1/documents/'+did+'/orders',json={'method':'cash','approval_hash':signature})
    assert run_one(TestAI())  # Introduction.
    class RepairAI:
        def __init__(self): self.targets=[]
        def generate(self,topic,headings,step,settings=None):
            self.targets.append(settings['target_words'])
            words=300 if len(self.targets)==1 else 40
            return {'paragraphs':[' '.join(['данные']*words)],'table':None},500
    ai=RepairAI()
    run_one(ai)
    with DB.begin() as db:
        job=db.scalar(select(Job).where(Job.document_id==did,Job.kind=='document'))
        assert job.error=='ai_section_too_long' and job.state=='retry'
        assert 'section_0' not in job.steps
        usage=job.usage
        job.retry_at=0
    run_one(ai)
    assert ai.targets[1]<ai.targets[0]
    with DB() as db:
        job=db.scalar(select(Job).where(Job.document_id==did,Job.kind=='document'))
        assert 'section_0' in job.steps and job.usage==usage+500
        assert job.charged==job.usage


def test_failed_partial_document_cannot_be_downloaded(client):
    from app.prototype.models import DB,Document,uid,now
    from .helpers import signup
    owner=signup(client)
    with DB.begin() as db:
        doc=Document(user_id=owner['id'],topic='Проверка запрета частичной выдачи',doc_type='abstract',
                     state='failed',settings={'pages':7},delivery_id=uid(),expires=now()+60,file_hash='a'*64)
        db.add(doc);db.flush();delivery=doc.delivery_id;did=doc.id
    assert client.get('/api/v1/documents/'+did).json()['delivery_id'] is None
    assert client.get('/api/v1/deliveries/'+delivery+'/docx').status_code==409


def test_formula_json_inside_prose_becomes_native_equation():
    d,units,steps=fixture_document(7)
    steps['section_1']['paragraphs'].append('formula={"expression":"x = a + b","symbols":["x - результат"]}')
    word=Document(io.BytesIO(documents.build(d,steps,units)))
    assert [node.text for node in word._element.xpath('//m:oMath/m:r/m:t')] == ['x = a + b']
    assert all('formula=' not in p.text for p in word.paragraphs)


@pytest.mark.parametrize(('kind','count'), [('abstract',4),('coursework',10),('vkr',20)])
def test_bibliography_count_is_frozen_and_renders_numbered_entries(kind,count):
    d,_,steps=fixture_document(7)
    d.doc_type=d.settings['doc_type']=kind
    units=documents.freeze_units(d.settings,d.approved_plan)
    settings=documents.generation_settings(d.settings,d.approved_plan,'bibliography',units)
    assert settings['source_count']==count
    steps['bibliography']['paragraphs']=[f'Издание {i+1}. Учебный источник, 2026.' for i in range(count)]
    word=Document(io.BytesIO(documents.build(d,steps,units)))
    refs=[p.text for p in word.paragraphs if p.style.name=='GostReferences']
    assert len(refs)==count and refs[-1].startswith(f'{count}.\tИздание')


def test_final_formatting_with_native_diploma_note_and_variable_table():
    from docx.opc.constants import RELATIONSHIP_TYPE
    d,units,steps=fixture_document(10)
    d.doc_type=d.settings['doc_type']='vkr'
    steps['section_0']['footnote']={'anchor':'Резервная копия','text':'Копия для восстановления сведений.'}
    steps['section_0']['table']={'headers':[f'Поле {i}' for i in range(5)],
                              'rows':[[f'Ячейка {r}.{c}' for c in range(5)] for r in range(10)],
                              'caption':'Тестовый набор'}
    steps['section_0']['paragraphs'].append('Источники: служебный дубль библиографии.')
    steps['section_1']['formula']={'expression':'x = a + b','symbols':['x - результат']}
    d.file_bytes=None
    documents.store(d,documents.build(d,steps,units),'final-layout')
    documents.convert_pdf(d)
    word=Document(io.BytesIO(documents.read(d)))
    notes=word.part.part_related_by(RELATIONSHIP_TYPE.FOOTNOTES)
    assert 'Копия для восстановления сведений.' in notes.blob.decode()
    pdf = PdfReader(io.BytesIO(documents.read_pdf(d)))
    assert any('Копия для восстановления сведений.' in page.extract_text() for page in pdf.pages)
    assert word._element.xpath('//w:footnoteReference')
    assert len(word.tables[0].rows)==11 and len(word.tables[0].columns)==5
    cell_paragraph = word.tables[0].rows[1].cells[0].paragraphs[0]
    assert (cell_paragraph.paragraph_format.line_spacing or cell_paragraph.style.paragraph_format.line_spacing)==1.5
    assert 'служебный дубль' not in ' '.join(p.text for p in word.paragraphs)
    assert all(p.text.strip()!='(1)' for p in word.paragraphs)
    d.doc_type='coursework'
    other=Document(io.BytesIO(documents.build(d,steps,units)))
    assert not other._element.xpath('//w:footnoteReference')


def test_inline_bibliography_never_reaches_the_body():
    d,units,steps=fixture_document(7)
    steps['section_0']['paragraphs'].append(
        'Источники для библиографии (требуют проверки сведений): Ивашкин В.Т. и соавт. Гастроэнтерология: '
        'национальное руководство; European Society of Gastrointestinal Endoscopy. Guideline on small-bowel '
        'capsule endoscopy; World Gastroenterology Organisation. Global Guidelines.')
    steps['section_1']['paragraphs'].append(
        'Перечень источников для проверки сведений: Pennazio M. et al. Small-bowel capsule endoscopy. Endoscopy.')
    steps['intro']['paragraphs'].append(
        'Сведения о конкретных параметрах требуют проверки по актуальной документации производителей.')
    word=Document(io.BytesIO(documents.build(d,steps,units)))
    body=' '.join(p.text for p in word.paragraphs
                  if (p.style.name if p.style else '')!='GostReferences'
                  and p.text!='СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ')
    for marker in ('библиограф','первоисточник','Ивашкин','Pennazio','ESGE','требуют проверки','Endoscopy'):
        assert marker.lower() not in body.lower(), marker
    assert 'Сохранение данных' in body


def test_inline_sources_removed_without_losing_the_prose_around_them():
    d,units,steps=fixture_document(7)
    steps['section_0']['paragraphs'][0]=('Резервная копия сохраняет состояние системы. '
        'Источники для библиографии (требуют проверки): Ивашкин В.Т. и соавт. Руководство по восстановлению. '
        'Резервное копирование выполняется по расписанию администратора.')
    word=Document(io.BytesIO(documents.build(d,steps,units)))
    text=' '.join(p.text for p in word.paragraphs)
    assert 'Резервная копия сохраняет состояние системы' in text
    assert 'Резервное копирование выполняется по расписанию администратора' in text
    assert 'Ивашкин' not in text and 'библиографии' not in text


def test_materials_scale_with_volume_and_follow_the_discipline():
    medical={'chapters':[{'title':'Гастроэнтерология','sections':['Классификация','Клинические признаки']},
                         {'title':'Капсульная эндоскопия','sections':['Принцип работы','Протокол исследования']}]}
    base={'pages':10,'chapters':2,'subject':'Медицина','include_materials':True,
          'topic':'Капсульная эндоскопия в гастроэнтерологии','notes':''}
    units=documents.freeze_units(base,medical)
    kinds=[u['material_kind'] for u in units if u['key'].startswith('section_')]
    assert kinds.count('table')>=2, kinds
    assert 'formula' not in kinds and 'listing' not in kinds, kinds
    technical={'chapters':[{'title':'Алгоритмы обработки данных','sections':['Структуры данных','Сложность']},
                           {'title':'Программная реализация','sections':['Модули системы','Тестирование']}]}
    settings={**base,'subject':'Информатика','topic':'Алгоритмы сортировки данных на Python'}
    kinds=[u['material_kind'] for u in documents.freeze_units(settings,technical) if u['key'].startswith('section_')]
    assert kinds.count('table')>=2 and 'formula' in kinds, kinds
    off=[u['material_kind'] for u in documents.freeze_units({**base,'include_materials':False},medical)
         if u['key'].startswith('section_')]
    assert set(off)=={'none'}


def test_download_is_named_after_the_work(client,monkeypatch):
    from types import SimpleNamespace
    from urllib.parse import unquote
    from app.prototype.models import DB,Document,uid,now
    from .helpers import signup
    assert documents.download_name(SimpleNamespace(topic='Капсульная эндоскопия: метод/выбора?'),'pdf')==\
        'Капсульная эндоскопия метод выбора.pdf'
    owner=signup(client)
    with DB.begin() as db:
        doc=Document(user_id=owner['id'],topic='Капсульная эндоскопия тонкой кишки',doc_type='abstract',
                     state='completed',settings={'pages':7},delivery_id=uid(),expires=now()+60,
                     file_hash='a'*64,pdf_hash='b'*64,pdf_path='/nonexistent.pdf')
        db.add(doc);db.flush();delivery=str(doc.delivery_id)
    monkeypatch.setattr(documents,'read',lambda document: b'%PDF-1.4 test delivery')
    response=client.get('/api/v1/deliveries/'+delivery+'/docx')
    assert response.status_code==200
    header=response.headers['content-disposition']
    assert header.startswith('attachment;') and "filename*=UTF-8''" in header
    assert unquote(header.split("UTF-8''",1)[1])=='Капсульная эндоскопия тонкой кишки.docx'
