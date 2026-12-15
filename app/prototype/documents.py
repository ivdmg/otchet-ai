import hashlib
import io
import json
import re
import os
from pathlib import Path
from pydantic import BaseModel, ConfigDict, Field, model_validator
import docx
from .config import cfg
from .models import now


class Table(BaseModel):
    model_config = ConfigDict(extra='forbid')
    headers: list[str] = Field(min_length=1, max_length=6)
    rows: list[list[str]] = Field(min_length=1, max_length=20)
    caption: str = Field(max_length=200)


class Formula(BaseModel):
    model_config = ConfigDict(extra='forbid')
    expression: str = Field(min_length=3,max_length=180)
    symbols: list[str] = Field(default_factory=list,max_length=3)


class Listing(BaseModel):
    model_config = ConfigDict(extra='forbid')
    language: str = Field(default='text',max_length=30)
    caption: str = Field(min_length=3,max_length=120)
    code: str = Field(min_length=3,max_length=1200)


class Footnote(BaseModel):
    model_config = ConfigDict(extra='forbid')
    anchor: str = Field(min_length=2,max_length=90)
    text: str = Field(min_length=5,max_length=180)


class Content(BaseModel):
    model_config = ConfigDict(extra='forbid')
    paragraphs: list[str] = Field(min_length=1, max_length=20)
    table: Table | None = None
    formula: Formula | None = None
    listing: Listing | None = None
    footnote: Footnote | None = None

    @model_validator(mode='before')
    @classmethod
    def extract_inline_formula(cls, value):
        if not isinstance(value, dict) or not isinstance(value.get('paragraphs'), list):
            return value
        paragraphs = []
        formula = value.get('formula')
        for paragraph in value['paragraphs']:
            marker = re.search(r'\bformula\s*=\s*(?=\{)', paragraph) if isinstance(paragraph,str) else None
            if not marker:
                paragraphs.append(paragraph)
                continue
            raw, end = json.JSONDecoder().raw_decode(paragraph[marker.end():])
            embedded = Formula.model_validate(raw).model_dump()
            if formula is not None and Formula.model_validate(formula).model_dump() != embedded:
                raise ValueError('conflicting_formula')
            formula = embedded
            prose = (paragraph[:marker.start()] + paragraph[marker.end()+end:]).strip()
            if prose:
                paragraphs.append(prose)
        return {**value, 'paragraphs':paragraphs, 'formula':formula}

    def checked(self):
        if not 80 <= sum(len(x) for x in self.paragraphs) <= 16000:
            raise ValueError('invalid_content_length')
        if self.table:
            if any(len(row) != len(self.table.headers) for row in self.table.rows):
                raise ValueError('invalid_table_width')
            if any(len(cell) > 1000 for row in self.table.rows for cell in row):
                raise ValueError('invalid_table_cell')
        def strings(value):
            if isinstance(value,str): yield value
            elif isinstance(value,dict):
                for child in value.values(): yield from strings(child)
            elif isinstance(value,list):
                for child in value: yield from strings(child)
        for text in strings(self.model_dump()):
            if any(ord(ch) < 32 and ch not in '\n\t' for ch in text):
                raise ValueError('invalid_xml_character')
        if sum(value is not None for value in (self.table,self.formula,self.listing))>1:
            raise ValueError('one_material_per_section')
        if self.formula and any(len(s)>160 for s in self.formula.symbols): raise ValueError('formula_symbol_too_long')
        if self.listing and (len(self.listing.code.splitlines())>8 or any(len(s)>72 for s in self.listing.code.splitlines())):
            raise ValueError('listing_too_large')
        return self


def pipeline(plan, settings=None):
    if (settings or {}).get('doc_type') == 'presentation':
        from . import native_presentations
        if native_presentations.is_native(settings):return native_presentations.pipeline(plan,settings)
        from .presentations import pipeline as presentation_pipeline
        return presentation_pipeline(plan,settings)
    from .layout import body_units
    body = body_units(plan, settings or {})
    return [('intro','Введение',5)] + [(u['key'], u['heading'],70/len(body)) for u in body] + [
        ('conclusion','Заключение',5), ('bibliography','Список использованных источников',5),
        ('validation','Проверка структуры',5), ('docx','Сохранение Word',5), ('pdf','PDF и проверка выдачи',5)]


def freeze_units(settings, plan):
    if settings.get('doc_type') == 'presentation':
        return [{'key':key,'heading':heading,'weight':weight} for key,heading,weight in pipeline(plan,settings)]
    from .layout import body_units, minimum_pages
    body = {u['key']:u for u in body_units(plan,settings)}
    requested = settings.get('pages',minimum_pages(len(plan['chapters'])))
    from .catalog import CATALOG
    return [{'key':key,'heading':heading,'weight':weight,
             **({'source_count':CATALOG[settings.get('doc_type','abstract')]['source_count']} if key=='bibliography' else {}),
             **(body[key] if key in body else {'page':{'intro':3,'conclusion':requested-1,'bibliography':requested}.get(key)}),
             'target_words':generation_settings(settings,plan,key)['target_words'],
             'material_kind':generation_settings(settings,plan,key)['material_kind']}
            for key,heading,weight in pipeline(plan,settings)]


def job_pipeline(job,document):
    return [(u['key'],u['heading'],u['weight']) for u in job.units] if job.units else pipeline(document.approved_plan,document.settings)


def generation_settings(settings, plan, key, units=None):
    from .layout import body_units
    from .catalog import CATALOG
    result = dict(settings)
    if key == 'bibliography':
        if units:
            result['source_count'] = next(u for u in units if u['key']==key).get('source_count',0)
        else:
            result['source_count'] = CATALOG[settings.get('doc_type','abstract')]['source_count']
    targets = {'intro':160, 'conclusion':140, 'bibliography':max(100,result.get('source_count',0)*22), **{u['key']:u['target_words'] for u in body_units(plan,settings)}}
    result['target_words'] = next(u['target_words'] for u in units if u['key']==key) if units else targets.get(key,0)
    material = material_slots(plan,settings).get(key,'none')
    result['allow_footnote'] = settings.get('doc_type') == 'vkr' and any(
        u['key']==key and u['section']==0 and u['part']==0 for u in body_units(plan,settings))
    result['material_kind']=material
    if units: result['material_kind']=next(u for u in units if u['key']==key).get('material_kind',material)
    if material!='none' and not units: result['target_words']=max(25,result['target_words']-45)
    return result


# Visual and computational materials follow the discipline: a table fits any
# subject, a formula or a code listing does not belong in medicine or law.
# Hints are deliberately narrow: "технология" or "кодекс" must not look technical.
CODE_HINTS = ('программ','информатик','информационн','python','java','sql','алгоритм',
              'базы данных','автоматизац','нейросет','веб-','сайт','верстк')
FORMULA_HINTS = ('математ','формул','расчёт','расчет','вычислен','статистик','экономи','финанс',
                 'физик','хими','инженер','механик','сопротивлен','теплотехн','электротехн',
                 'оптимизац','вероятност','метролог','бухгалтерск','геометр','интеграл','дифференциал')


def discipline(settings, plan):
    parts = [str(settings.get('subject','')), str(settings.get('topic','')), str(settings.get('notes',''))]
    for chapter in plan.get('chapters',[]):
        parts.append(str(chapter.get('title','')))
        parts.extend(str(section) for section in chapter.get('sections',[]))
    text = ' '.join(parts).casefold()
    code = any(hint in text for hint in CODE_HINTS)
    return code, code or any(hint in text for hint in FORMULA_HINTS)


def material_slots(plan, settings):
    """Tables spread across the body; formula and listing only where the topic allows."""
    if not settings.get('include_materials'):
        return {}
    from .layout import body_units
    body = body_units(plan,settings)
    pages = sorted({unit['page'] for unit in body})
    if not pages:
        return {}
    slots = {}
    tables = min(len(pages), max(2,(len(pages)+1)//2), 5)
    step = (len(pages)-1)/max(1,tables-1)
    for page in sorted({pages[round(i*step)] for i in range(tables)}):
        slots[next(u for u in body if u['page']==page)['key']] = 'table'
    code, formulas = discipline(settings,plan)
    free = [u['key'] for u in body if u['key'] not in slots]
    if formulas and len(free) >= 2:
        slots[free[len(free)//2]] = 'formula'
        free = [k for k in free if k not in slots]
    if code and len(free) >= 2:
        slots[free[-1]] = 'listing'
    return slots


def download_name(document, format):
    """The delivered file is named after the work, in the language of the work."""
    title = str(document.topic or '')
    title = re.sub(r'[\\/:*?"<>|]+', ' ', title)
    title = re.sub(r'[\x00-\x1f]+', ' ', title)
    title = re.sub(r'\s+', ' ', title).strip(' .')
    base = (title[:120].rstrip(' .') or 'Работа')
    if format == 'speech':
        return base + ' — план рассказа.docx'
    return base+'.'+format


def progress(job, document):
    if job.kind == 'plan':
        return dict(stage=job.stage, current_section=None, completed_units=int(job.state=='completed'),
                    total_units=1, percent=100 if job.state=='completed' else 0)
    if job.state == 'completed':
        return dict(stage='completed',current_section=None,completed_units=len(job.steps),total_units=len(job.steps),percent=100 if document.pdf_hash else 95)
    steps = job_pipeline(job,document)
    done = job.steps or {}
    percent = sum(weight for key,_,weight in steps if key in done)
    if not document.file_hash or not document.pdf_hash or job.state != 'completed':
        percent = min(percent, 95)
    current = next((title for key,title,_ in steps if key not in done), None)
    return dict(stage=job.stage, current_section=current, completed_units=sum(k in done for k,_,_ in steps),
                total_units=len(steps), percent=round(percent,2))


def build(document, steps, units=None):
    from .layout import build as render
    units = units or freeze_units(document.settings, document.approved_plan)
    data = render(document, steps, units, Content)
    verify_docx(data, steps, {unit['key']:unit['heading'] for unit in units})
    return data


def verify_docx(data, steps=None, headings=None):
    if not 1000 <= len(data) <= 5*1024*1024:
        raise ValueError('file_size_limit')
    output = docx.Document(io.BytesIO(data))
    text = '\n'.join(p.text for p in output.paragraphs)
    if steps:
        for key, content in steps.items():
            if key in ('validation','docx','pdf'):
                continue
            from .layout import content_paragraphs, normalize
            heading = (headings or {}).get(key) or {'intro':'Введение','conclusion':'Заключение','bibliography':'Список использованных источников'}.get(key, '')
            clean = Content.model_validate(content).checked().model_dump()
            for p in content_paragraphs(clean, heading):
                if key == 'bibliography':
                    p = re.sub(r'^\d+[.)]\s+', '', p)
                if normalize(p) not in text:
                    raise ValueError('docx_content_missing')
    if len(text) < 100:
        raise ValueError('empty_docx')


def store(document, data, attempt_token):
    # Attempt-specific immutable path prevents a stale worker overwriting a new file.
    if cfg.STORAGE == 'bytea':
        document.file_bytes = data
    folder = cfg.DATA_DIR / 'documents'
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{document.id}-{attempt_token}.{'pptx' if document.doc_type == 'presentation' else 'docx'}"
    temporary = target.with_suffix('.tmp')
    with temporary.open('wb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temporary, target)
    document.file_path = str(target.resolve())
    document.file_hash = hashlib.sha256(data).hexdigest()
    document.expires = now()+86400


def store_speech(document, data, attempt_token):
    """Store the speech plan DOCX next to the deck (same delivery expiry)."""
    if cfg.STORAGE == 'bytea':
        document.speech_bytes = data
    folder = cfg.DATA_DIR / 'documents'
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{document.id}-{attempt_token}.speech.docx"
    temporary = target.with_suffix('.tmp')
    with temporary.open('wb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temporary, target)
    document.speech_path = str(target.resolve())
    document.speech_hash = hashlib.sha256(data).hexdigest()


def read_speech(document):
    if (not document.speech_hash or not document.expires or document.expires <= now()
            or not (document.speech_bytes is not None or document.speech_path)):
        raise FileNotFoundError('speech_expired_or_missing')
    data = document.speech_bytes if document.speech_bytes is not None else Path(document.speech_path).read_bytes()
    if hashlib.sha256(data).hexdigest() != document.speech_hash:
        raise ValueError('speech_integrity_error')
    word = docx.Document(io.BytesIO(data))
    if not any(p.text.strip() for p in word.paragraphs):
        raise ValueError('speech_integrity_error')
    return data


def read(document):
    if not document.file_hash or not document.expires or document.expires <= now():
        raise FileNotFoundError('document_expired_or_missing')
    data = document.file_bytes if document.file_bytes is not None else Path(document.file_path).read_bytes()
    if hashlib.sha256(data).hexdigest() != document.file_hash:
        raise ValueError('file_integrity_error')
    if document.doc_type == 'presentation':
        from . import native_presentations,presentations
        renderer=native_presentations if native_presentations.is_native(document.settings) else presentations
        renderer.verify_pptx(data,document.settings.get('pages',10))
    else:
        verify_docx(data)
    return data


def read_pdf(document):
    if not document.pdf_hash or not document.expires or document.expires <= now():
        raise FileNotFoundError('delivery_expired')
    data = Path(document.pdf_path).read_bytes()
    if hashlib.sha256(data).hexdigest() != document.pdf_hash:
        raise ValueError('pdf_integrity_error')
    return data


def pdf_body_text(page, number, has_footnotes=False):
    chunks = []
    bottom = float(page.mediabox.bottom)
    def collect(text, matrix, position, _font, _size):
        y = position[4]*matrix[1] + position[5]*matrix[3] + matrix[5]
        # Word can emit the footer before the body in PDF reading order.
        if has_footnotes and _size is not None and 0 < _size <= 10:
            return
        if number > 1 and text.strip() == str(number) and bottom <= y < bottom + 48:
            return
        chunks.append(text)
    page.extract_text(visitor_text=collect)
    return ''.join(chunks)


def pdf_paragraph_matches(text,style,compact):
    import re
    import unicodedata
    norm=lambda value:re.sub(r'\s+','',unicodedata.normalize('NFKC',value)).replace('\u00ad','')
    if style.casefold() in ('gostcontents','toc 1','toc 2','toc 3') and '\t' in text:
        heading,page=text.rsplit('\t',1)
        # A short remaining tab leader can be one dot, not necessarily two.
        return bool(re.search(re.escape(norm(heading))+r'\.*'+re.escape(norm(page)),compact))
    return norm(text) in compact


def convert_pdf(document):
    """Validate a private working copy; publish immutable paths only after success."""
    import tempfile
    from types import SimpleNamespace
    from .models import uid
    source=Path(document.file_path).resolve()
    original=read(document)
    with tempfile.TemporaryDirectory(prefix='gost-format-',dir=source.parent) as folder:
        working=Path(folder)/'working.docx';working.write_bytes(original)
        trial=SimpleNamespace(file_path=str(working),file_hash=hashlib.sha256(original).hexdigest(),
                              file_bytes=None,expires=now()+86400,settings=document.settings)
        _convert_pdf(trial)
        destination=source.parent/f'{document.id}-formatted-{uid()}.docx'
        pdf=destination.with_suffix('.pdf')
        os.replace(trial.file_path,destination)
        os.replace(trial.pdf_path,pdf)
        document.file_path,document.pdf_path=str(destination),str(pdf)
        document.file_hash,document.pdf_hash,document.actual_pages=trial.file_hash,trial.pdf_hash,trial.actual_pages
        if document.file_bytes is not None: document.file_bytes=destination.read_bytes()


def _convert_pdf(document):
    import subprocess
    import tempfile
    from pypdf import PdfReader
    source = Path(document.file_path).resolve()
    target = source.with_suffix('.pdf')
    if cfg.PDF_CONVERTER == 'libreoffice':
        # LibreOffice's plain --convert-to does NOT refresh the TOC field (the DOCX
        # would ship with the "Обновите оглавление" placeholder). Update all indexes
        # in place via a Basic macro in the user profile, then export the PDF.
        subprocess.run([cfg.SOFFICE, '--headless', '--norestore', '--nologo',
                        'macro:///Standard.Module1.UpdateIndexes("'+str(source)+'")'],
                       timeout=120, check=True, capture_output=True)
        with tempfile.TemporaryDirectory(prefix='gost-lo-') as profile:
            subprocess.run([cfg.SOFFICE, '-env:UserInstallation='+Path(profile).as_uri(), '--headless',
                            '--convert-to','pdf','--outdir',str(source.parent),str(source)],
                           timeout=120, check=True, capture_output=True)
    else:
        # Trusted locally generated DOCX only. Dedicated Word instance, macros disabled,
        # no network content, output hidden. Process lifetime is bounded by subprocess.
        script = Path(__file__).with_name('word_pdf.ps1')
        subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-File',str(script),
                        '-Source',str(source),'-Target',str(target)],timeout=120,check=True,capture_output=True)
    refreshed = source.read_bytes()
    document.file_hash = hashlib.sha256(refreshed).hexdigest()
    if document.file_bytes is not None: document.file_bytes = refreshed
    if target.stat().st_size > 20*1024*1024: raise ValueError('pdf_size_limit')
    data = target.read_bytes()
    reader = PdfReader(io.BytesIO(data))
    word = docx.Document(io.BytesIO(read(document)))
    if any((field.text or '').strip().startswith('TOC ') for field in word._element.xpath('//w:instrText')):
        if not word._element.xpath('//w:hyperlink[@w:anchor]'):
            raise ValueError('toc_update_failed')
    has_footnotes = bool(word._element.xpath('//w:footnoteReference'))
    text = ''.join(pdf_body_text(page, number, has_footnotes) for number,page in enumerate(reader.pages,1))
    if len(text) < 100 or not any('а' <= c.lower() <= 'я' for c in text):
        raise ValueError('pdf_text_missing')
    # Both representations must contain the same paragraphs (normalize PDF line wrapping).
    import re
    import unicodedata
    # Word exports OMML letters as mathematical italic Unicode glyphs.
    # Compatibility normalization compares the actual characters, not font variants.
    norm = lambda x: re.sub(r'\s+','',unicodedata.normalize('NFKC',x)).translate(str.maketrans({'\u00ad':None,'−':'-','∗':'*'}))
    compact = norm(text)
    for p in word.paragraphs:
        if p.text and not pdf_paragraph_matches(p.text,p.style.name,compact):
            raise ValueError('pdf_content_mismatch')
    for table in word.tables:
        for row in table.rows:
            for cell in row.cells:
                if cell.text and norm(cell.text) not in compact: raise ValueError('pdf_table_mismatch')
    for element in word._element.xpath('//m:t'):
        if element.text and norm(element.text) not in compact: raise ValueError('pdf_formula_mismatch')
    document.pdf_path = str(target)
    document.pdf_hash = hashlib.sha256(data).hexdigest()
    document.actual_pages = len(reader.pages)


DELIVERY_TTL = 90 * 86400


def expire(db):
    from sqlalchemy import delete, select
    from .models import Document, Job
    from .db import counter
    guests = db.scalars(select(Document).where(Document.user_id.is_(None), Document.expires <= now())
                        .with_for_update(skip_locked=True)).all()
    for guest in guests:
        job = db.scalar(select(Job).where(Job.document_id == guest.id).with_for_update(skip_locked=True))
        if job and job.state not in ('queued','running','retry','paused'):
            counter(db, 'guest-history:tokens:'+job.model).value += job.usage
            counter(db, 'guest-history:jobs:'+job.model).value += 1
            db.execute(delete(Job).where(Job.id == job.id))
            db.delete(guest)
    for document in db.scalars(select(Document).where(Document.expires <= now(),
                              Document.delivery_id.is_not(None)).with_for_update(skip_locked=True)):
        active = db.scalar(select(Job.id).where(Job.document_id == document.id,Job.state.in_(['queued','running','retry','paused'])))
        if active: continue
        root = (cfg.DATA_DIR/'documents').resolve()
        for file in (document.file_path,document.pdf_path,document.speech_path):
            if file:
                path = Path(file).resolve()
                if path.is_relative_to(root): path.unlink(missing_ok=True)
        for path in root.glob(document.id+'-*'):
            if path.is_file() and path.suffix in ('.tmp','.docx','.pdf','.pptx','.png','.bin'): path.unlink(missing_ok=True)
        document.file_bytes = document.file_path = document.pdf_path = None
        document.speech_bytes = document.speech_path = None
        document.title_data = {}
        document.file_hash = document.pdf_hash = None
        document.speech_hash = None
        document.plan = document.approved_plan = None
        if document.state == 'completed': document.state = 'expired'
        for job in db.scalars(select(Job).where(Job.document_id == document.id)):
            job.steps = {key:{'expired':True} for key in job.steps}
            job.units = [{k:v for k,v in u.items() if k != 'heading'} for u in job.units]
