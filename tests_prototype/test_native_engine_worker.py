"""End-to-end native presentation through the real engine, offline.

Fake text and image adapters only: no provider request is made. This exercises
create -> plan -> approve -> order -> worker -> download with the shipped PPTX.
"""
import io,zipfile
from pathlib import Path
import pytest
from PIL import Image
from pptx import Presentation
from pypdf import PdfReader
from sqlalchemy import select
from app.prototype import presentations
from app.prototype.config import cfg
from app.prototype.models import DB,Job
from app.prototype.worker import run_one
from .helpers import signup

TEMPLATE='native-thesis'
PAGES=10
PLAN={'slides':[{'title':f'Инфраструктура города: направление {i+1}','subtitle':'Городская среда и транспорт'} for i in range(PAGES)]}

def copy_for(slot,index):
    limit=slot.get('max_chars',40)
    if slot['kind'] in ('title','heading'):
        value=f'Городская среда {index+1}'
    elif slot['kind'] in ('number','metric'):
        value=str(index+1)
    else:
        value='Городской транспорт и безопасность'
    words=value.split()
    while words and len(' '.join(words))>limit:words.pop()
    value=' '.join(words) or 'Город'
    return value[:limit]

class NativeAI:
    def __init__(self):self.slides=0;self.frames=0
    def generate(self,topic,headings,step,settings=None,preflight=False):
        if step=='plan':return PLAN,300
        layout=settings['native_layout']
        self.slides+=1
        subjects=['A tram','Engineers','Cyclists','Residents','Builders','A bus driver','Commuters','A surveyor']
        places=['near a rainy square','on a narrow bridge','beside a river lane','under warm lamps',
                'along a paved sidewalk','above office roofs','at a quiet junction','inside a metro hall',
                'at a logistics depot','around a new park']
        scenes=[f'{subject} {place}' for subject in subjects for place in places]
        images={}
        for slot in layout['image_slots']:
            images[slot['id']]=scenes[self.frames%len(scenes)];self.frames+=1
        return ({'slots':{slot['id']:copy_for(slot,self.slides) for slot in layout['text_slots']},
                 'images':images,'notes':'Ключевая мысль слайда.','asset_tags':['транспорт']},320)


@pytest.fixture
def native_env(monkeypatch):
    monkeypatch.setattr(cfg,'MOCK_PAYMENTS',True)
    monkeypatch.setattr(cfg,'IMAGE_API_KEY','explicit-native-engine-test')
    monkeypatch.setattr(presentations,'check_image_capacity',lambda *args,**kwargs:{'required_units':0,'available_units':0})
    calls=[]
    buffer=io.BytesIO();Image.new('RGB',(768,768),'#9db8c9').save(buffer,'PNG');picture=buffer.getvalue()
    def generate(prompt,style,**kwargs):
        calls.append((prompt,style,kwargs))
        return picture
    monkeypatch.setattr(presentations,'generate_image',generate)
    return calls


@pytest.fixture
def real_pdf(monkeypatch):
    executable=Path(cfg.SOFFICE)
    if not executable.is_file():pytest.skip('LibreOffice is not installed')
    return executable


def order(client,monkeypatch):
    signup(client)
    created=client.post('/api/v1/documents',json={'doc_type':'presentation','topic':'Городская инфраструктура и транспорт',
        'anonymized':True,'pages':PAGES,'subject':'Градостроительство','presentation_template':TEMPLATE})
    assert created.status_code==202,created.text
    document=created.json()['document_id']
    ai=NativeAI();run_one(ai)
    assert client.put(f'/api/v1/documents/{document}/plan',json=PLAN).status_code==200
    approval=client.post(f'/api/v1/documents/{document}/approve')
    assert approval.status_code==200,approval.text
    purchased=client.post(f'/api/v1/documents/{document}/orders',
                          json={'method':'cash','approval_hash':approval.json()['approval_hash']})
    assert purchased.status_code==202,purchased.text
    return document,ai


def test_real_native_template_completes_and_delivers_clean_files(client,monkeypatch,native_env,real_pdf):
    document,ai=order(client,monkeypatch)
    job=None
    for _ in range(20):
        run_one(ai)
        with DB() as db:
            job=db.scalar(select(Job).where(Job.document_id==document,Job.kind=='document'))
            if job and job.state=='completed':break
    assert job.state=='completed',(job.state,job.stage,job.error,job.metrics.get('last_error'))
    view=client.get(f'/api/v1/documents/{document}').json()
    assert view['state']=='completed'
    # One paid image per real frame, each in its own aspect ratio.
    assert 1<=len(native_env)<=cfg.PRESENTATION_IMAGE_BUDGET
    assert {call[2].get('aspect_ratio') for call in native_env}<={'1:1','16:9','9:16','3:2','2:3','4:3','3:4'}
    pptx=client.get(f'/api/v1/deliveries/{view["delivery_id"]}/pptx')
    pdf=client.get(f'/api/v1/deliveries/{view["delivery_id"]}/pdf')
    assert pptx.status_code==200 and pdf.status_code==200
    deck=Presentation(io.BytesIO(pptx.content))
    assert len(deck.slides)==PAGES
    assert len(PdfReader(io.BytesIO(pdf.content)).pages)==PAGES
    with zipfile.ZipFile(io.BytesIO(pptx.content)) as package:
        xml=b' '.join(package.read(name) for name in package.namelist() if name.endswith('.xml'))
    for leak in (b'slidesmania',b'reallygreatsite',b'Lorem ipsum',b'Presented by James Porter'):
        assert leak not in xml
    # Notes carry the speaker text; service pages and demo copy never reach the deck.
    assert any(slide.notes_slide.notes_text_frame.text for slide in deck.slides)
