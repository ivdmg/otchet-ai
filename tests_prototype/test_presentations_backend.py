"""Presentation API/worker acceptance uses explicit local AI and image doubles."""
import io
from pathlib import Path
import pytest
from sqlalchemy import select
from app.prototype.config import cfg
from app.prototype.models import DB,Document,Job,Order,now
from app.prototype.schemas import Draft,PresentationPlan
from app.prototype.worker import run_one
from app.prototype import documents,presentations
from app.prototype.providers import ProviderError
from .helpers import signup

INPUT={'doc_type':'presentation','topic':'Солнечная энергетика в современном мире','anonymized':True,'pages':10,'subject':'Экология','image_style':'graphic','presentation_template':'editorial'}
PLAN={'slides':[{'title':('Солнечная энергетика' if i==0 else 'Выводы' if i==9 else f'Аспект солнечной энергетики {i}'),'subtitle':f'Пояснение к слайду {i+1}'} for i in range(10)]}

@pytest.fixture(autouse=True)
def no_live_quota_requests(monkeypatch):
    monkeypatch.setattr(presentations,'image_capacity',lambda count: {'required_units':count,'available_units':10000})

class SlideAI:
    def __init__(self): self.calls=[]
    def generate(self,topic,headings,step,settings=None):
        self.calls.append(step)
        if step=='plan': return PLAN,400
        approved=settings['approved_slide']
        return {'title':approved['title'],'subtitle':approved['subtitle'],'bullets':['Солнечные панели преобразуют свет в электричество.','Аккумуляторы позволяют сохранить энергию.'],'image_prompt':'Solar panels in a green meadow, sunlight, landscape composition, no lettering','notes':'Тестовая заметка докладчика.'},500


def approved(client, monkeypatch):
    signup(client)
    monkeypatch.setattr(cfg,'MOCK_PAYMENTS',True)
    monkeypatch.setattr(cfg,'IMAGE_API_KEY','explicit-image-test-key')
    r=client.post('/api/v1/documents',json=INPUT)
    assert r.status_code==202,r.text
    docid=r.json()['document_id']
    ai=SlideAI()
    run_one(ai)
    snapshot=client.get('/api/v1/documents/'+docid).json()
    assert snapshot['state']=='plan_ready',snapshot
    assert client.put('/api/v1/documents/'+docid+'/plan',json=PLAN).status_code==200
    approval=client.post('/api/v1/documents/'+docid+'/approve')
    assert approval.status_code==200,approval.text
    order=client.post('/api/v1/documents/'+docid+'/orders',json={'method':'cash','approval_hash':approval.json()['approval_hash']})
    assert order.status_code==202,order.text
    return docid,order.json(),ai


def test_presentation_settings_and_plan_bounds():
    assert Draft(**INPUT).pages==10
    for n in (9,31,True,10.5,'10'):
        with pytest.raises(ValueError): Draft(**{**INPUT,'pages':n})
    with pytest.raises(ValueError): Draft(**{**INPUT,'include_materials':True})
    with pytest.raises(ValueError): Draft(**{**INPUT,'image_style':'unknown'})
    assert PresentationPlan.model_validate(PLAN)
    assert sum(x[2] for x in presentations.pipeline(PLAN,INPUT))==pytest.approx(100)


@pytest.mark.parametrize('storage',['disk','bytea'])
def test_full_presentation_checkpoint_delivery(client,monkeypatch,storage):
    monkeypatch.setattr(cfg,'STORAGE',storage)
    docid,order,ai=approved(client,monkeypatch)
    calls=[]
    from PIL import Image
    buf=io.BytesIO();Image.new('RGB',(640,640),'#c4dbe8').save(buf,format='PNG');image=buf.getvalue()
    def generate(prompt,style):
        calls.append((prompt,style));return image
    monkeypatch.setattr(presentations,'generate_image',generate)
    for _ in range(24):
        if not run_one(ai): break
    view=client.get('/api/v1/documents/'+docid).json()
    assert view['state']=='completed',[(j['status'],j['stage'],j['error'],j['percent']) for j in view['jobs']]
    assert view['actual_pages']==10
    assert len(calls)==10 and all(style=='graphic' for _,style in calls)
    assert len([c for c in ai.calls if c.startswith('slide_')])==10
    delivery=view['delivery_id']
    pptx=client.get(f'/api/v1/deliveries/{delivery}/pptx')
    pdf=client.get(f'/api/v1/deliveries/{delivery}/pdf')
    assert pptx.status_code==200 and pptx.content.startswith(b'PK')
    assert 'presentationml' in pptx.headers['content-type']
    assert pdf.status_code==200 and pdf.content.startswith(b'%PDF')
    presentations.verify_pptx(pptx.content,10)
    presentations.verify_pdf(pdf.content,10)
    assert client.get(f'/api/v1/deliveries/{delivery}/docx').status_code==404
    assert client.get('/api/v1/documents/'+docid).json()['jobs'][-1]['percent']==100
    assert not list((cfg.DATA_DIR/'documents').glob(docid+'-image-*.png'))
    before=len(calls)
    assert client.get(f'/api/v1/deliveries/{delivery}/pptx').content==pptx.content
    assert len(calls)==before
    signup(client,'other-presentation@example.org')
    assert client.get(f'/api/v1/deliveries/{delivery}/pptx').status_code==404


def test_image_request_marker_prevents_duplicate_spend(client,monkeypatch):
    docid,order,ai=approved(client,monkeypatch)
    for _ in range(10):run_one(ai)
    calls=[]
    def ambiguous(*args):
        calls.append(True)
        raise ProviderError('image_timeout',True,1)
    monkeypatch.setattr(presentations,'generate_image',ambiguous)
    run_one(ai)
    with DB.begin() as db:
        job=db.scalar(select(Job).where(Job.order_id==order['id']))
        assert job.metrics['image_requests']['image_1']
        # Simulate lease recovery after a process died during its external request.
        job.state='queued';job.retry_at=0;job.lease_until=0
    run_one(ai)
    assert len(calls)==1
    with DB() as db:
        job=db.scalar(select(Job).where(Job.order_id==order['id']))
        assert job.error=='image_result_unknown'
    snapshot=client.get('/api/v1/documents/'+docid).json()
    assert snapshot['state']=='paused' and not snapshot['jobs'][-1]['recovery']['can_retry']


def test_empty_body_slide_retries_text_before_any_images(client,monkeypatch):
    docid,order,ai=approved(client,monkeypatch)
    image_calls=[]
    monkeypatch.setattr(presentations,'generate_image',lambda *args:image_calls.append(args))
    run_one(ai)  # Cover legitimately has no bullets.
    class EmptyBody(SlideAI):
        def generate(self,*args,**kwargs):
            value,usage=super().generate(*args,**kwargs)
            value['bullets']=[]
            return value,usage
    run_one(EmptyBody())
    with DB.begin() as db:
        job=db.scalar(select(Job).where(Job.order_id==order['id']))
        assert job.state=='retry' and job.stage=='slide_2'
        assert job.error=='invalid_document_content'
        assert 'slide_2' not in job.steps
        job.retry_at=0
    assert not image_calls
    run_one(ai)
    with DB() as db:
        job=db.scalar(select(Job).where(Job.order_id==order['id']))
        assert len(job.steps['slide_2']['bullets'])==2
    assert not image_calls


def test_insufficient_image_capacity_blocks_order_before_payment(client,monkeypatch):
    signup(client)
    monkeypatch.setattr(cfg,'MOCK_PAYMENTS',True)
    monkeypatch.setattr(cfg,'IMAGE_API_KEY','explicit-test-key')
    docid=client.post('/api/v1/documents',json=INPUT).json()['document_id']
    run_one(SlideAI())
    approval=client.post('/api/v1/documents/'+docid+'/approve').json()
    def insufficient(count): raise ProviderError('image_credits_required')
    monkeypatch.setattr(presentations,'image_capacity',insufficient)
    response=client.post('/api/v1/documents/'+docid+'/orders',json={'method':'cash','approval_hash':approval['approval_hash']})
    assert response.status_code==503 and response.json()['detail']=='image_credits_required'
    with DB() as db:
        assert db.scalar(select(Order).where(Order.document_id==docid)) is None
        assert db.get(Document,docid).state=='approved'


def test_image_rejection_pauses_and_resumes_only_missing_images(client,monkeypatch):
    docid,order,ai=approved(client,monkeypatch)
    from PIL import Image
    buffer=io.BytesIO();Image.new('RGB',(640,640),'#c4dbe8').save(buffer,format='PNG');image=buffer.getvalue()
    calls=[]
    def generate(prompt,style):
        calls.append(prompt)
        if len(calls)==4:
            raise ProviderError('image_access_denied',diagnostics={'http_status':403})
        return image
    monkeypatch.setattr(presentations,'generate_image',generate)
    for _ in range(14):run_one(ai)
    snapshot=client.get('/api/v1/documents/'+docid).json()
    assert snapshot['state']=='paused'
    assert snapshot['jobs'][-1]['recovery']['can_retry']
    with DB() as db:
        job=db.scalar(select(Job).where(Job.order_id==order['id']))
        assert len([k for k in job.steps if k.startswith('image_')])==3
        assert 'image_4' not in job.metrics['image_requests']
        saved_order=db.get(Order,order['id'])
        assert saved_order.refunded==0 and saved_order.state=='paused'
    assert not run_one(ai)  # Paused jobs never trigger additional paid requests.
    assert len(calls)==4
    assert client.post('/api/v1/documents/'+docid+'/retry').status_code==202
    for _ in range(11):run_one(ai)
    assert client.get('/api/v1/documents/'+docid).json()['state']=='completed'
    assert len(calls)==11  # Ten successes and one explicit rejection, no repeated successes.
    assert len(ai.calls)==11  # Plan plus ten slide texts; no regeneration on resume.


def test_presentation_plan_rejects_chapters_and_wrong_slide_count(client,monkeypatch):
    docid,_,_=approved(client,monkeypatch)
    # Ordered documents reject mutation before schema can replace their plan.
    assert client.put('/api/v1/documents/'+docid+'/plan',json=PLAN).status_code==409


def test_edit_presentation_plan_requires_matching_type_and_count(client):
    signup(client)
    created=client.post('/api/v1/documents',json=INPUT)
    docid=created.json()['document_id']
    run_one(SlideAI())
    url='/api/v1/documents/'+docid+'/plan'
    chapters={'chapters':[{'title':'Первая глава','sections':['Первый раздел']},{'title':'Вторая глава','sections':['Второй раздел']}]}
    assert client.put(url,json=chapters).status_code==422
    extra={'slides':[*PLAN['slides'],{'title':'Лишний слайд','subtitle':''}]}
    assert client.put(url,json=extra).status_code==422
    assert client.put(url,json=PLAN).status_code==200


def test_queued_orders_are_included_in_image_capacity(client,monkeypatch):
    docid,order,ai=approved(client,monkeypatch)
    observed=[]
    monkeypatch.setattr(presentations,'image_capacity',lambda count:observed.append(count))
    with DB.begin() as db:
        presentations.check_image_capacity(db,10)
        presentations.check_image_capacity(db,10,docid)
    assert observed==[20,10]


def test_restart_reuses_confirmed_images_from_refunded_order(client,monkeypatch):
    docid,order,ai=approved(client,monkeypatch)
    from PIL import Image
    buffer=io.BytesIO();Image.new('RGB',(640,640),'#c4dbe8').save(buffer,format='PNG');image=buffer.getvalue()
    calls=[]
    def generate(*args):calls.append(args);return image
    monkeypatch.setattr(presentations,'generate_image',generate)
    for _ in range(13):run_one(ai)
    # Reproduce the old version's terminal failure/refund after three images.
    from app.prototype.recovery import settle_failure
    with DB.begin() as db:
        job=db.scalar(select(Job).where(Job.order_id==order['id']))
        doc=db.get(Document,docid)
        settle_failure(db,job,doc,'image_provider_error')
    restarted=client.post('/api/v1/documents/'+docid+'/restart')
    assert restarted.status_code==201
    newid=restarted.json()['id']
    approval=client.post('/api/v1/documents/'+newid+'/approve').json()
    observed=[]
    monkeypatch.setattr(presentations,'image_capacity',lambda count:observed.append(count))
    purchased=client.post('/api/v1/documents/'+newid+'/orders',json={'method':'cash','approval_hash':approval['approval_hash']})
    assert purchased.status_code==202,purchased.text
    assert observed==[7]  # Three completed images are already available.
    with DB() as db:
        job=db.scalar(select(Job).where(Job.document_id==newid,Job.kind=='document'))
        assert len(job.steps)==13
        assert Path(job.steps['image_1']['path']).name.startswith(newid)
    # Also recover across the second legacy attempt, which failed before any
    # image and therefore has to find the original three checkpoints upstream.
    with DB.begin() as db:
        job=db.scalar(select(Job).where(Job.document_id==newid,Job.kind=='document'))
        job.steps={k:v for k,v in job.steps.items() if not k.startswith('image_')}
        settle_failure(db,job,db.get(Document,newid),'image_provider_error')
    newid=client.post('/api/v1/documents/'+newid+'/restart').json()['id']
    approval=client.post('/api/v1/documents/'+newid+'/approve').json()
    observed.clear()
    purchased=client.post('/api/v1/documents/'+newid+'/orders',json={'method':'cash','approval_hash':approval['approval_hash']})
    assert purchased.status_code==202 and observed==[7]
    for _ in range(10):run_one(ai)
    assert client.get('/api/v1/documents/'+newid).json()['state']=='completed'
    assert len(calls)==10  # Three old images + seven new images, no repeated charge.
    assert len(ai.calls)==11


def test_selected_template_is_saved_and_guides_slide_copy(client,monkeypatch):
    monkeypatch.setitem(INPUT,'presentation_template','blueprint')
    docid,order,ai=approved(client,monkeypatch)
    observed=[]
    original=ai.generate
    def generate(topic,headings,step,settings=None):
        observed.append((settings['slide_layout'],settings['max_bullets']))
        return original(topic,headings,step,settings)
    monkeypatch.setattr(ai,'generate',generate)
    assert client.get('/api/v1/documents/'+docid).json()['settings']['presentation_template']=='blueprint'
    run_one(ai);run_one(ai)
    assert observed==[('cover',0),('timeline',3)]


def test_compact_lead_only_slides_pass_before_any_image_calls(client,monkeypatch):
    docid,order,ai=approved(client,monkeypatch)
    class CompactAI(SlideAI):
        def generate(self,*args,**kwargs):
            value,usage=super().generate(*args,**kwargs)
            value.update(bullets=[],lead='Солнечные панели превращают свет в электричество.')
            return value,usage
    image_calls=[]
    monkeypatch.setattr(presentations,'generate_image',lambda *args:image_calls.append(args))
    for _ in range(10):run_one(CompactAI())
    with DB() as db:
        job=db.scalar(select(Job).where(Job.order_id==order['id']))
        assert len(job.steps)==10 and job.state=='queued'
    assert not image_calls
