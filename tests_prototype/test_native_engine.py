"""Real native engine: manifests, slot budgets, image budget and offline export.

Every test here uses the shipped PowerPoint files and locally generated placeholder
images. No provider is called; `presentations.generate_image` is never imported.
"""
import copy,io,json
from pathlib import Path
from types import SimpleNamespace
import pytest
from PIL import Image
from pptx import Presentation
from pypdf import PdfReader
from app.prototype import economics,native_presentations as native
from app.prototype.config import cfg
from app.prototype.schemas import Draft


def plan(pages):
    return {'slides':[{'title':f'Транспорт: аспект {i+1}','subtitle':'Безопасность на дорогах'} for i in range(pages)]}


def document(template,pages):
    return SimpleNamespace(settings={'presentation_template':template,'pages':pages,'subject':'Транспорт'},
                           approved_plan=plan(pages))


def text_for(slot,index):
    limit=slot.get('prompt_max_chars',slot['max_chars'])
    if slot['kind'] in ('title','heading'):
        value=f'Тема {index+1}: транспорт'
    elif slot['kind'] in ('number','metric'):
        value='12'
    else:
        value='Транспорт и безопасность на дорогах города'
    words=value.split()
    while words and len(' '.join(words))>limit:words.pop()
    value=' '.join(words) or 'Транспорт'
    return value[:limit]


def picture(size):
    width,height=(int(value) for value in size.split('x'))
    buffer=io.BytesIO();Image.new('RGB',(width,height),'#8fb4c9').save(buffer,'PNG')
    return buffer.getvalue()


def build(template,pages):
    layouts=native.select_layouts(document(template,pages).settings,plan(pages))
    slides=[];images={}
    for index,layout in enumerate(layouts):
        prompts={slot['id']:f'Scene {index}-{slot["id"]} road safety' for slot in layout['image_slots'] if not slot.get('neutral')}
        raw={'slots':{slot['id']:text_for(slot,index) for slot in layout['text_slots']},'images':prompts,'notes':'Заметка'}
        slides.append(native.prepare_slide_content(raw,layout,plan(pages)['slides'][index],index,pages))
        for slot in layout['image_slots']:
            if not slot.get('neutral'):images[(index,slot['id'])]=picture(slot['size'])
    data=native.build_pptx(document(template,pages),{'slides':slides,'layouts':layouts},images)
    return data,layouts,images


@pytest.mark.parametrize('template',[entry['id'] for entry in native.catalog()])
def test_every_template_has_a_complete_manifest(template):
    manifest=native.manifest({'presentation_template':template})
    assert manifest['id']==template and manifest['fingerprint']
    roles={slide['role'] for slide in manifest['slides']}
    assert roles=={'cover','closing','body'}
    assert manifest['slides'][0]['role']=='cover' and manifest['slides'][-1]['role']=='closing'
    assert len({slide['source_slide'] for slide in manifest['slides']})==len(manifest['slides'])
    for slide in manifest['slides']:
        for slot in slide['text_slots']:
            assert slot['max_chars']>=1 and slot['width_pt']>0 and slot['height_pt']>0
        for slot in slide['image_slots']:
            assert slot['aspect_ratio'] in ('1:1','16:9','9:16','3:2','2:3','4:3','3:4')


@pytest.mark.parametrize('pages',[10,30])
def test_image_budget_caps_paid_frames_for_every_template(pages):
    for entry in native.catalog():
        settings={'presentation_template':entry['id'],'pages':pages}
        layouts=native.select_layouts(settings,plan(pages))
        tasks=native.image_tasks(settings,plan(pages))
        assert len(tasks)<=cfg.PRESENTATION_IMAGE_BUDGET
        assert len(tasks)==sum(not slot.get('neutral') for layout in layouts for slot in layout['image_slots'])
        assert layouts==native.select_layouts(settings,plan(pages))
        # Frames kept for the design must not carry the source demo photo.
        for layout in layouts:
            for slot in layout['image_slots']:
                assert 'neutral' in slot
        if sum(len(layout['image_slots']) for layout in layouts)>cfg.PRESENTATION_IMAGE_BUDGET:
            assert any(slot.get('neutral') for layout in layouts for slot in layout['image_slots'])


@pytest.mark.parametrize('template',['native-mono','native-medical','native-thesis','native-newspaper'])
def test_text_budget_never_exceeds_the_frame_and_generated_copy_fits(template):
    layouts=native.select_layouts(document(template,30).settings,plan(30))
    checked=0
    for layout in layouts:
        for slot in layout['text_slots']:
            assert 1<=slot['prompt_max_chars']<=slot['max_chars']
            value=text_for(slot,0)
            assert len(value)<=slot['prompt_max_chars']
            # Copy that overflows the frame is shrunk, never cut: planning keeps it whole.
            planned=native.plan_typography(value,slot)
            assert ' '.join(planned['lines']).replace('-','')==value.replace('-','')
            assert planned['size']>=min(native._shrink_floor(slot),6.0)-1e-6
            checked+=1
    assert checked>40


@pytest.mark.parametrize('template',['native-mono','native-medical','native-pitch'])
def test_real_pptx_contains_every_slide_and_neutral_frames(template):
    data,layouts,images=build(template,10)
    deck=Presentation(io.BytesIO(data))
    assert len(deck.slides)==10
    native.verify_pptx(data,10)
    neutral=[(index,slot['id']) for index,layout in enumerate(layouts) for slot in layout['image_slots'] if slot.get('neutral')]
    for index,slot in neutral:assert (index,slot) in images


def test_neutral_fill_is_a_real_png_and_keeps_masks():
    data=native._neutral_image(['000000','3F3F3F','FFFFFF'])
    image=Image.open(io.BytesIO(data))
    assert image.format=='PNG' and min(image.size)>=128
    assert image.convert('L').getextrema()[0]!=image.convert('L').getextrema()[1]


@pytest.mark.skipif(not Path(cfg.SOFFICE).is_file(),reason='LibreOffice is not installed')
def test_real_pdf_is_rendered_from_the_real_pptx():
    data,_,_=build('native-mono',10)
    pdf=native.build_pdf_from_pptx(data)
    native.verify_pdf(pdf,10)
    assert len(PdfReader(io.BytesIO(pdf)).pages)==10


def test_scene_conflict_catches_repeated_objects_but_not_different_scenes():
    solar='A solar panel array on a roof under bright sun, wide shot'
    assert native.scene_conflict(solar,[solar])
    assert native.scene_conflict(solar,['A solar panel array on a roof, wide photograph'])
    assert not native.scene_conflict('A worker installing solar panels on a factory roof',
                                     ['A scientist testing water filters in a laboratory'])
    assert not native.scene_conflict('A solar panel array on a roof',['Panels on a roof'])


def test_prompt_contract_hides_neutral_frames_and_tightens_budgets():
    from app.prototype.providers import presentation_call_settings
    settings={'presentation_template':'native-medical','pages':30,'subject':'Медицина'}
    layouts=native.select_layouts(settings,plan(30))
    neutral=any(slot.get('neutral') for layout in layouts for slot in layout['image_slots'])
    assert neutral
    for index,layout in enumerate(layouts):
        call=presentation_call_settings(settings,plan(30),index,layout)
        assert [slot['id'] for slot in call['native_layout']['image_slots']]==[
            slot['id'] for slot in layout['image_slots'] if not slot.get('neutral')]
        for sent,slot in zip(call['native_layout']['text_slots'],layout['text_slots']):
            assert sent['max_chars']==slot['prompt_max_chars']<=slot['max_chars']
            assert 'sample' not in sent


def test_branding_is_scrubbed_from_layout_names_and_instruction_text():
    parts={
        'ppt/slideLayouts/slideLayout1.xml':b'<p:cSld name="SlidesMania Template"><a:t>Do not remove the SlidesMania text</a:t></p:cSld>',
        'ppt/theme/theme1.xml':b'<a:theme name="SlidesMania"><a:clrScheme name="Simple Light"/></a:theme>',
        'ppt/slides/slide1.xml':b'<a:t>\xd0\xa2\xd0\xb5\xd0\xba\xd1\x81\xd1\x82</a:t>',
    }
    cleaned=native.scrub_branding(dict(parts))
    assert b'SlidesMania' not in cleaned['ppt/slideLayouts/slideLayout1.xml']
    assert b'SlidesMania' not in cleaned['ppt/theme/theme1.xml']
    assert b'name="Presentation"' in cleaned['ppt/slideLayouts/slideLayout1.xml']
    assert b'Simple Light' in cleaned['ppt/theme/theme1.xml']
    assert cleaned['ppt/slides/slide1.xml']==parts['ppt/slides/slide1.xml']


def test_typography_shrinks_instead_of_cutting_and_keeps_text_complete():
    layouts=native.select_layouts(document('native-milk',10).settings,plan(10))
    slot=layouts[0]['text_slots'][0]
    long_text='Воронки в маркетинге: как устроены этапы и как их строить'
    plan_result=native.plan_typography(long_text,slot)
    assert plan_result['size']<=slot['size_pt']
    assert plan_result['size']>=min(native._shrink_floor(slot),6.0)-0.01
    assert plan_result['cut']=='' or plan_result['cut'] in long_text
    assert ' '.join(plan_result['lines']).startswith('Воронки')
    for line in plan_result['lines']:
        assert native._measure(line,native._metric_font(slot),plan_result['size'])<=slot['area_w_pt']+1
    assert len(plan_result['lines'])*plan_result['size']*slot['line_height']<=slot['area_h_pt']+plan_result.get('grow',0)+plan_result['size']*0.3+slot.get('pad_pt',0)


def test_text_that_cannot_fit_moves_to_notes_instead_of_disappearing():
    layouts=native.select_layouts(document('native-milk',10).settings,plan(10))
    layout=copy.deepcopy(layouts[3])
    for slot in layout['text_slots']:
        slot['size_pt']=30;slot['area_w_pt']=90;slot['area_h_pt']=20;slot['max_chars']=400
    long_text=('Первое предложение целиком. Второе предложение тоже важное. '
               'Третье предложение с подробностями и выводами.')
    prepared=native.prepare_slide_content({'slots':{slot['id']:f'{long_text} Вариант {index}.' for index,slot in enumerate(layout['text_slots'])},
                                           'images':{slot['id']:f'Scene {slot["id"]} road safety'
                                                     for slot in layout['image_slots'] if not slot.get('neutral')},
                                           'notes':'заметка'},layout,{},3,10)
    # The whole model text stays on the slide: no words are moved away or dropped.
    assert not any(plan['cut'] for plan in prepared['typography'].values())
    assert 'Продолжение' not in prepared['notes']
    for plan_slot in prepared['typography'].values():
        text=' '.join(plan_slot['lines']).replace('-','')
        assert text.startswith('Первое предложение')
        assert 'выводами.' in text
        assert plan_slot['size']>=6.0-1e-6


def test_built_images_keep_the_frame_ratio_and_are_not_stretched():
    import zipfile
    from PIL import Image
    data,layouts,images=build('native-milk',10)
    with zipfile.ZipFile(io.BytesIO(data)) as package:
        for name in package.namelist():
            if not name.startswith('ppt/media/native-'):continue
            image=Image.open(io.BytesIO(package.read(name)))
            index=int(name.split('-')[-2])-1;slot_id=name.rsplit('-',1)[-1].split('.')[0]
            layout=layouts[index]
            slot=next(s for s in layout['image_slots'] if s['id']==slot_id)
            frame=slot['box'];ratio=frame[2]/frame[3]
            assert abs(image.size[0]/image.size[1]-ratio)/ratio<0.05,(name,image.size,ratio)


def test_economics_keep_the_margin_target_for_every_template():
    assert economics.image_budget()>=cfg.PRESENTATION_IMAGE_BUDGET
    for pages in (10,30):
        for entry in native.catalog():
            tasks=native.image_tasks({'presentation_template':entry['id'],'pages':pages},plan(pages))
            estimate=economics.estimate(pages,len(tasks),unit=economics.IMAGE_COST_WORST_KOPECKS)
            assert estimate['meets_target'],(entry['id'],pages,estimate)
            assert estimate['profit_kopecks']>=economics.PRICE_KOPECKS//2


def test_empty_slot_does_not_kill_the_deck_and_gets_a_topic_word():
    plan={'slides':[{'title':'Воронки в маркетинге','subtitle':'Этапы'}]}
    layouts=native.select_layouts({'presentation_template':'native-medical','pages':10},plan)
    slide=layouts[0]
    slots={s['id']:('' if index==0 else 'Короткий текст блока') for index,s in enumerate(slide['text_slots'])}
    images={s['id']:'A hospital corridor with doctors' for s in slide['image_slots'] if not s.get('neutral')}
    prepared=native.prepare_slide_content({'slots':slots,'images':images,'notes':'','asset_tags':[]},slide,plan['slides'][0],0,1)
    assert prepared['slots'][slide['text_slots'][0]['id']].strip(),prepared['slots']
    empty={s['id']:'' for s in slide['text_slots']}
    prepared=native.prepare_slide_content({'slots':empty,'images':images,'notes':'','asset_tags':[]},slide,{'title':''},0,1)
    assert set(prepared['slots'])==set(empty)
