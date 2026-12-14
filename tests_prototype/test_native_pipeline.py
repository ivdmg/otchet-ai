"""Native-template worker acceptance with local content/render/image doubles only."""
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
from app.prototype import documents,presentations
from app.prototype.config import cfg
from app.prototype.models import DB,Document,Job,Order
from app.prototype.worker import run_one
from app.prototype.providers import ProviderError,presentation_call_settings
from .helpers import signup

PLAN={'slides':[{'title':f'Автомобили: аспект {i+1}','subtitle':'Содержание по теме транспорта'} for i in range(10)]}

class NativeAI:
    def __init__(self):self.settings=[]
    def generate(self,topic,headings,step,settings=None):
        if step=='plan':return PLAN,200
        self.settings.append(settings)
        layout=settings['native_layout']
        return {'slots':{s['id']:'Транспорт и безопасность' for s in layout['text_slots']},
                'images':{s['id']:f'Automotive transport scene {len(self.settings)}, {s["aspect_ratio"]} composition' for s in layout['image_slots']},
                'notes':'Ключевой смысл для выступления.','asset_tags':['автомобиль']},300


@pytest.fixture
def native_double(monkeypatch):
    """The real OOXML engine is independently tested; this covers its worker contract."""
    import app.prototype as package
    native=types.ModuleType('app.prototype.native_presentations')
    state={'with_images':True,'image_calls':[],'capacity':[],'render_images':None,'revision':'stable'}
    def layouts(settings,plan=None):
        result=[]
        for i in range(settings['pages']):
            images=[]
            if state['with_images'] and i in (0,2):
                images=[{'id':'s25','size':'1536x864','aspect_ratio':'16:9','prompt_hint':'Объект по теме слайда'}]
                if i==0:images.append({'id':'s26','size':'1024x1024','aspect_ratio':'1:1','prompt_hint':'Центральная композиция для круглой маски'})
            result.append({'source_slide':i%3+1,'role':'cover' if i==0 else 'closing' if i==9 else 'body',
                           'revision':state['revision'],'text_slots':[{'id':'s2','kind':'title','max_chars':80},{'id':'s3','kind':'body','max_chars':120}],
                           'image_slots':images})
        return result
    def tasks(settings,plan=None):
        result=[]
        for i,layout in enumerate(layouts(settings,plan)):
            for slot in layout['image_slots']:
                result.append({**slot,'key':f'image_{len(result)+1}','slide_index':i,'slot_id':slot['id']})
        return result
    def pipeline(plan,settings=None):
        count=settings['pages'];images=tasks(settings,plan)
        return ([(f'slide_{i+1}',f'Слайд {i+1}',30/count if images else 80/count) for i in range(count)]+
                [(t['key'],'Иллюстрация',50/len(images)) for t in images]+
                [('validation','Проверка',5),('pptx','PowerPoint',7),('pdf','PDF',8)])
    def prepare(value,layout,approved,index,total):
        assert set(value['slots'])=={s['id'] for s in layout['text_slots']}
        assert set(value['images'])=={s['id'] for s in layout['image_slots']}
        if any(len(value['slots'][s['id']])>s['max_chars'] for s in layout['text_slots']):raise ValueError('native_text_overflow')
        return {**value,'source_slide':layout['source_slide']}
    def build(doc,content,images):
        state['render_images']=images
        assert len(content['layouts'])==10
        deck=Presentation();deck.slide_width=Inches(16);deck.slide_height=Inches(9)
        for i,value in enumerate(content['slides']):
            slide=deck.slides.add_slide(deck.slide_layouts[6])
            slide.shapes.add_textbox(Inches(1),Inches(1),Inches(9),Inches(2)).text=' '.join(value['slots'].values())
            for (index,slot),data in images.items():
                if index==i:slide.shapes.add_picture(io.BytesIO(data),Inches(10),Inches(1),Inches(3),Inches(3))
        result=io.BytesIO();deck.save(result);return result.getvalue()
    def pdf(data):
        assert len(Presentation(io.BytesIO(data)).slides)==10
        out=io.BytesIO();page=canvas.Canvas(out)
        for i in range(10):page.drawString(40,700,f'Slide {i+1}');page.showPage()
        page.save();return out.getvalue()
    native.is_native=lambda settings:settings.get('presentation_template')=='native-test'
    native.select_layouts=layouts;native.image_tasks=tasks;native.pipeline=pipeline
    native.prepare_slide_content=prepare;native.build_pptx=build;native.build_pdf_from_pptx=pdf
    native.verify_pptx=lambda data,count:len(Presentation(io.BytesIO(data)).slides)==count
    native.verify_pdf=lambda data,count:len(PdfReader(io.BytesIO(data)).pages)==count
    monkeypatch.setitem(sys.modules,'app.prototype.native_presentations',native)
    monkeypatch.setattr(package,'native_presentations',native,raising=False)
    original_pipeline=documents.pipeline
    monkeypatch.setattr(documents,'pipeline',lambda plan,settings=None:pipeline(plan,settings) if native.is_native(settings or {}) else original_pipeline(plan,settings))
    monkeypatch.setattr(cfg,'MOCK_PAYMENTS',True)
    monkeypatch.setattr(cfg,'IMAGE_API_KEY','explicit-native-test-key')
    monkeypatch.setattr(presentations,'check_image_capacity',lambda db,count,exclude_document_id=None:state['capacity'].append(count))
    buffer=io.BytesIO();Image.new('RGB',(640,640),'#c4dbe8').save(buffer,format='PNG');image=buffer.getvalue()
    def generate(prompt,style,**kwargs):state['image_calls'].append((prompt,style,kwargs));return image
    monkeypatch.setattr(presentations,'generate_image',generate)
    monkeypatch.setattr(presentations,'verify_pptx',native.verify_pptx)
    return state,native


def order(client):
    signup(client)
    data={'doc_type':'presentation','topic':'Современные автомобили и безопасность','anonymized':True,'pages':10,'presentation_template':'native-test'}
    created=client.post('/api/v1/documents',json=data)
    assert created.status_code==202,created.text
    docid=created.json()['document_id'];ai=NativeAI();run_one(ai)
    approval=client.post('/api/v1/documents/'+docid+'/approve')
    assert approval.status_code==200,approval.text
    purchased=client.post('/api/v1/documents/'+docid+'/orders',json={'method':'cash','approval_hash':approval.json()['approval_hash']})
    assert purchased.status_code==202,purchased.text
    return docid,ai,purchased.json()['id']


@pytest.mark.parametrize('with_images',[False,True])
def test_native_template_pipeline_uses_only_existing_frames(client,monkeypatch,native_double,with_images):
    state,native=native_double;state['with_images']=with_images
    if not with_images:monkeypatch.setattr(cfg,'IMAGE_API_KEY','')
    docid,ai,orderid=order(client)
    for _ in range(17):run_one(ai)
    view=client.get('/api/v1/documents/'+docid).json()
    assert view['state']=='completed',[(j['stage'],j['status'],j['error']) for j in view['jobs']]
    assert len(state['image_calls'])==(3 if with_images else 0)
    assert len(ai.settings)==10
    assert {s['id'] for s in ai.settings[0]['native_layout']['image_slots']}=={s['id'] for s in native.select_layouts({'pages':10})[0]['image_slots']}
    assert 'max_chars' in ai.settings[0]['native_layout']['text_slots'][0]
    assert 'sample' not in ai.settings[0]['native_layout']['text_slots'][0]
    if with_images:
        assert set(state['render_images'])=={(0,'s25'),(0,'s26'),(2,'s25')}
        assert [x[2]['aspect_ratio'] for x in state['image_calls']]==['16:9','1:1','16:9']
        assert [x[2]['size'] for x in state['image_calls']]==['1536x864','1024x1024','1536x864']
        assert ai.settings[1]['previous_image_scenes']
    else:
        assert state['render_images']=={} and not state['capacity']
    assert client.get(f'/api/v1/deliveries/{view["delivery_id"]}/pptx').status_code==200
    assert client.get(f'/api/v1/deliveries/{view["delivery_id"]}/pdf').status_code==200
    with DB() as db:
        job=db.scalar(select(Job).where(Job.order_id==orderid))
        assert 'native_layouts' not in job.metrics and 'native_image_tasks' not in job.metrics
    assert not list((cfg.DATA_DIR/'documents').glob(docid+'-image-*.png'))


def test_native_layout_mutation_stops_before_images(client,native_double):
    state,native=native_double
    docid,ai,orderid=order(client)
    run_one(ai)
    state['revision']='changed'
    run_one(ai)
    with DB() as db:
        job=db.scalar(select(Job).where(Job.order_id==orderid))
        assert job.state=='paused' and job.error=='invalid_document_content'
    assert not state['image_calls']


def native_layout():
    return {'source_slide':1,'template_id':'native-proof','fingerprint':'fixed','role':'body',
        'text_slots':[{'id':'s2','kind':'title','max_chars':80,'font':'Golos Text','size_pt':20,
                       'width_pt':400,'height_pt':90,'line_height':1.14}],
        'image_slots':[]}


@pytest.mark.parametrize('change,reason',[
    ({'slots':{'unknown':'Транспорт'}},'native_slot_mismatch'),
    ({'slots':{'s2':'Lorem ipsum'}},'native_placeholder_leak'),
    ({'slots':{'s2':'Транспорт\x01'}},'native_text_overflow'),
])
def test_real_native_slot_validation_rejects_bad_copy(change,reason):
    from app.prototype import native_presentations as native
    value={'slots':{'s2':'Транспорт и безопасность'},'images':{},'notes':''}
    value.update(change)
    with pytest.raises(ValueError,match=reason):native.prepare_slide_content(value,native_layout(),{},0,10)


def test_long_copy_is_shrunk_to_the_frame_instead_of_failing_the_order():
    from app.prototype import native_presentations as native
    value={'slots':{'s2':'А'*81},'images':{},'notes':''}
    result=native.prepare_slide_content(value,native_layout(),{},0,10)
    plan=result['typography']['s2']
    # Never truncates: either shrinks, grows into free space, or both.
    assert plan['size']<=20
    assert plan['lines'] and all(plan['lines'])
    assert len(' '.join(plan['lines']))>=len('А'*81)


def test_real_native_rejects_duplicate_image_scenes():
    from app.prototype import native_presentations as native
    layout=native_layout();layout['image_slots']=[{'id':'s25'},{'id':'s26'}]
    value={'slots':{'s2':'Транспорт'},'images':{'s25':'A car driving on an urban road','s26':'A car driving on an urban road'}}
    with pytest.raises(ValueError,match='native_duplicate_image_scene'):
        native.prepare_slide_content(value,layout,{},0,10)


def test_real_native_thirty_slide_sequence_preserves_roles_and_variety(monkeypatch):
    from app.prototype import native_presentations as native
    slides=[]
    for number,role in [(1,'cover'),(2,'body'),(3,'body'),(4,'body'),(5,'closing')]:
        slides.append({'source_slide':number,'role':role,'signature':str(number),'text_slots':[], 'image_slots':[]})
    monkeypatch.setattr(native,'manifest',lambda settings:{'id':'native-proof','fingerprint':'fixed','slides':slides})
    settings={'pages':30,'presentation_template':'native-proof'}
    selected=native.select_layouts(settings)
    assert len(selected)==30 and selected[0]['role']=='cover' and selected[-1]['role']=='closing'
    assert all(s['role']=='body' for s in selected[1:-1])
    assert all(a['source_slide']!=b['source_slide'] for a,b in zip(selected[1:-2],selected[2:-1]))
    assert {s['source_slide'] for s in selected[10:-1]}=={2,3,4}
    assert selected==native.select_layouts(settings)
    assert native.image_tasks(settings)==[]
    assert sum(unit[2] for unit in native.pipeline({'slides':[{}]*30},settings))==pytest.approx(100)


def test_real_native_geographic_vector_is_not_reused_for_car_topic(monkeypatch):
    from app.prototype import native_presentations as native
    slides=[{'source_slide':i+1,'role':role,'signature':str(i),'text_slots':[],
        'image_slots':[{'id':'s25','reuse_keywords':['африк'],'size':'1024x1024','aspect_ratio':'1:1'}]}
        for i,role in enumerate(['cover','body','closing'])]
    monkeypatch.setattr(native,'manifest',lambda settings:{'id':'native-proof','fingerprint':'fixed','slides':slides})
    settings={'pages':10,'presentation_template':'native-proof','subject':'Транспорт'}
    plan={'slides':[{'title':'Автомобили и дорожная безопасность','subtitle':''} for _ in range(10)]}
    assert all(s['image_slots'] and not s['reuse_vector_ids'] for s in native.select_layouts(settings,plan))
    geography={'slides':[{'title':'География Африки','subtitle':''} for _ in range(10)]}
    assert all(not s['image_slots'] and s['reuse_vector_ids']==['s25'] for s in native.select_layouts(settings,geography))


def test_real_native_fingerprint_mismatch_rejects_before_assembly(monkeypatch,tmp_path):
    from app.prototype import native_presentations as native
    from types import SimpleNamespace
    folder=tmp_path/'native-proof';folder.mkdir();(folder/'clean.pptx').write_bytes(b'source bytes')
    monkeypatch.setattr(native,'STORE',tmp_path)
    monkeypatch.setattr(native,'manifest',lambda settings:{'id':'native-proof'})
    def forbidden(*args,**kwargs):raise AssertionError('Do not assemble a changed template')
    monkeypatch.setattr(native,'package_slides',forbidden)
    doc=SimpleNamespace(settings={'presentation_template':'native-proof'},approved_plan={})
    with pytest.raises(ProviderError):
        native.build_pptx(doc,{'slides':[],'layouts':[{'fingerprint':'wrong'}]}, {})


def test_real_background_replacement_does_not_replace_foreground_picture():
    from app.prototype import native_presentations as native
    import zipfile
    from lxml import etree as ET
    source_image=io.BytesIO();Image.new('RGB',(640,640),'#005577').save(source_image,format='PNG')
    replacement=io.BytesIO();Image.new('RGB',(640,640),'#eeaa44').save(replacement,format='PNG')
    deck=Presentation();slide=deck.slides.add_slide(deck.slide_layouts[6])
    picture=slide.shapes.add_picture(io.BytesIO(source_image.getvalue()),Inches(4),Inches(1),Inches(2),Inches(2))
    old_rid=picture._element.xpath('.//a:blip')[0].get('{'+native.R+'}embed')
    slide.shapes.add_textbox(Inches(1),Inches(1),Inches(3),Inches(1)).text='Тест'
    buffer=io.BytesIO();deck.save(buffer)
    with zipfile.ZipFile(io.BytesIO(buffer.getvalue())) as archive:parts={n:archive.read(n) for n in archive.namelist()}
    root=native.xml(parts['ppt/slides/slide1.xml']);common=root.find('{'+native.P+'}cSld')
    background=ET.Element('{'+native.P+'}bg');properties=ET.SubElement(background,'{'+native.P+'}bgPr')
    fill=ET.SubElement(properties,'{'+native.A+'}blipFill')
    ET.SubElement(fill,'{'+native.A+'}blip',**{'{'+native.R+'}embed':old_rid})
    stretch=ET.SubElement(fill,'{'+native.A+'}stretch');ET.SubElement(stretch,'{'+native.A+'}fillRect')
    common.insert(0,background);parts['ppt/slides/slide1.xml']=native.serialize(root)
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,'w',zipfile.ZIP_DEFLATED) as archive:
        for name,data in parts.items():archive.writestr(name,data)
    output=native.package_slides(buffer.getvalue(),[1],
        [{'slots':{},'images':{'background':'New background scene'},'notes':''}],
        {(0,'background'):replacement.getvalue()},[{'text_slots':[],'image_slots':[{'id':'background'}]}])
    with zipfile.ZipFile(io.BytesIO(output)) as archive:final=native.xml(archive.read('ppt/slides/slide1.xml'))
    foreground_blip=final.xpath('./p:cSld/p:spTree/p:pic/p:blipFill/a:blip',namespaces=native.NS)[0]
    background_blip=final.xpath('./p:cSld/p:bg/p:bgPr/a:blipFill/a:blip',namespaces=native.NS)[0]
    assert foreground_blip.get('{'+native.R+'}embed')==old_rid
    assert background_blip.get('{'+native.R+'}embed')=='nativeImagebackground'
