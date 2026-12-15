# DEPRECATED (deck engine v2): kept for archive only. The shipped engine composes
# themed layout cards in app/prototype/native_presentations.py; previews and catalogues
# are produced by scripts/render_deck_previews.py and scripts/native_catalog.py.
"""Read-only inventory of uploaded PPTX files plus reviewed runtime selections.

Source PPTX files are never modified. The overrides are intentionally explicit:
service slides cannot be reliably classified from shape count or empty text.
Run from the repository root with .venv/bin/python scripts/audit_native_templates.py.
"""
from __future__ import annotations
import hashlib,json,re
from collections import Counter
from pathlib import Path
from zipfile import ZipFile
from lxml import etree
from pptx import Presentation

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'presentation-templates'
AUDIT=ROOT/'.local/native-template-audit'
OVERRIDES=ROOT/'app/prototype/assets/native-template-overrides.json'
A='http://schemas.openxmlformats.org/drawingml/2006/main'
P='http://schemas.openxmlformats.org/presentationml/2006/main'
NS={'a':A,'p':P}

# 1-based original slide numbers. Metric-only text layouts remain usable: text
# values are filled from real input or structural counts. Charts/tables with
# stale data are excluded until the runtime supports rebinding their data.
REVIEW={
 'clean-and-elegant-black-and-white-design.pptx':dict(id='native-mono',name='Монохром',service_slides=[24,25,26],exclude_slides=[12,13,14,21,22],cover_slide=1,closing_slide=23,data_slides=[12,13,14],semantic_keywords=['универсальный','минимализм','монохром'],vector_slide_policy={},notes='Белый фон, строгая геометрия, Poppins Light/SemiBold. Слайды25–26 — редактируемая библиотека иконок. Макеты21–22 с устройствами сохраняются в raw, но не используются без контекста приложения/сайта.'),
 'commemorate-take-your-puppy-to-the-office-day.pptx':dict(id='native-puppy',name='Тёплый коллаж',service_slides=[2,*range(36,57)],exclude_slides=[19,21,22,23,24,27,28,29,31],cover_slide=1,closing_slide=35,data_slides=[19,27,28,29,31],semantic_keywords=['животные','собаки','питомцы','офис','иллюстрация'],vector_slide_policy={'1':'animal-specific decorative artwork; retain only for pets/dogs topic, otherwise replace illustration in its original frame','24':'fixed world map; excluded from generic runtime','27':'fixed office plan/table; excluded from generic runtime','28':'chart image and sample data; excluded','29':'percentage chart image; excluded','36':'dog-themed icon pack, service only','43-56':'generic and domain-specific vector libraries; service only, choose individual semantic matches'},notes='Libre Baskerville + Anek Devanagari, тёплая бумага и терракотовый акцент. Служебные36–56 содержат стили, лицензии, исходники и наборы векторных ресурсов. Собачьи иллюстрации не являются нейтральными украшениями.'),
 'contest-of-ideas.pptx':dict(id='native-debate',name='Клуб идей',service_slides=[2,23,24],exclude_slides=[15,21],cover_slide=1,closing_slide=22,data_slides=[15,21],semantic_keywords=['универсальный','обсуждение','образование','коллаж'],vector_slide_policy={'21':'plotted chart with sample values; excluded until chart data is rebound'},notes='Coustard + Inter; бумажные/фотоколлажные блоки. Слайд23 — resource page,24 — credits. Все фотографии/портреты в рабочих макетах должны заменяться по смыслу.'),
 'coronavirus-covid-19.pptx':dict(id='native-medical',name='Контрастный обзор',service_slides=[2,21,22,23,24],exclude_slides=[15,16,17,18,19],cover_slide=1,closing_slide=20,data_slides=[15,16,17],semantic_keywords=['медицина','здоровье','вирус','биология'],vector_slide_policy={'1':'virus-specific graphics, not generic; replace/hide on unrelated topic','7':'symptom pictograms; retain only matching medical meaning','8':'transmission pictograms; retain only matching medical meaning','12':'hygiene pictograms; retain only matching medical meaning','17':'editable geographic map with fake source data: excluded from generic output','18':'video-loop/media demo: excluded','19':'break/timer demo: excluded','21-23':'medical and generic vector icon libraries: service only'},notes='Ubuntu, бело-красно-чёрная схема. Служебные21–24 содержат иконки и источники. Примерные данные2020 и карта17 не должны попадать в выдачу. Вирусы/медицинские пиктограммы условны по смыслу, не сохранять для произвольных тем.'),
 'gron-climate-change.pptx':dict(id='native-climate',name='Зелёный акцент',service_slides=[2,25,26,27],exclude_slides=[6,24],cover_slide=1,closing_slide=23,data_slides=[6,9],semantic_keywords=['экология','природа','климат','устойчивое развитие'],vector_slide_policy={'6':'four source-era climate numbers, excluded from generic rotation','9':'photo collage; replace each content photo, do not preserve old year/statistical prose','16':'portrait of Greta Thunberg and quotation; replace the portrait/text unless the slide really concerns her','25':'ecology icon library, service only','26':'general vector library, service only'},notes='Oswald + Century Gothic; контрастные зелёные/тёмные поля.24 — альтернативная обложка, сохранена в raw, не включается в контентную ротацию. Экологические пиктограммы использовать только при совпадении темы.'),
 'journalistic-layout.pptx':dict(id='native-newspaper',name='Газетная полоса',service_slides=[19,20,21],exclude_slides=[11,16,17],cover_slide=1,closing_slide=18,data_slides=[11],semantic_keywords=['универсальный','газета','исследование','гуманитарный'],vector_slide_policy={'11':'hand-built bar chart with sample percentages; excluded','16':'device mockup: only useful for app/web topic, not generic rotation','17':'device mockup: only useful for app/web topic, not generic rotation','20-21':'vector icon library, service only'},notes='Newsreader Regular/SemiBold; газетные рамки, линии и колонки. Повторяющиеся Title of your presentation/section labels являются динамическими слотами, не новым содержанием. Структурные номера и шапку нужно обновлять последовательно.'),
 'шаблон1.pptx':dict(id='native-future',name='Будущее связи',service_slides=[],exclude_slides=[],cover_slide=1,closing_slide=15,data_slides=[],semantic_keywords=['универсальный','технологии','коммуникация'],vector_slide_policy={},notes='Vollkorn + HK Grotesk, открытие и завершение крупной мыслью. Слайды1/15 — полноценные типографические макеты, не служебные. Полноценные изображения зачастую находятся в a:blipFill у обычных фигур, а не в p:pic.'),
 'шаблон2.pptx':dict(id='native-office',name='Рабочая встреча',service_slides=[],exclude_slides=[],cover_slide=1,closing_slide=13,data_slides=[],semantic_keywords=['универсальный','деловой','совещание'],vector_slide_policy={},notes='HK Grotesk, спокойная деловая сетка. ТН/название компании/дата/контакт в футерах — образцы идентичности, а не часть новой темы. Слайды3 и11 содержат текст внутри групп: не считать пустыми.'),
 'шаблон3.pptx':dict(id='native-war',name='Сдержанная история',service_slides=[],exclude_slides=[12],cover_slide=1,closing_slide=15,data_slides=[12],semantic_keywords=['универсальный','история','аналитика'],vector_slide_policy={'12':'native table with source casualty data; excluded until native table values are rebound'},notes='Droid Serif + Lato. Фотографии внутри заливок фигур, почти нет p:pic. Исходная военная тематика заменяется содержимым заказа, а не остаётся нейтральным фоном. Контакт/сайт на15 — sample footer.'),
 'шаблон4.pptx':dict(id='native-pitch',name='Смелый питч',service_slides=[],exclude_slides=[4,5,7,9,15],cover_slide=1,closing_slide=16,data_slides=[7,9],semantic_keywords=['универсальный','питч','проект'],vector_slide_policy={'4':'device mockup, not in generic rotation','5':'device mockup, not in generic rotation','7':'bar chart image with stale source values, excluded','9':'donut chart image with stale source values, excluded','6':'timeline labels are dynamic; do not retain sample years as facts','14':'timeline labels are dynamic; do not retain sample years as facts'},notes='Horizon + Montserrat, крупные разорванные слова/плашки и графическая иерархия.15 — образцы контактов, исключён. Повторяющиеся Product/Traction и похожие строки могут быть намеренными дубликатами с разным оформлением, заменять согласованно, не удалять как водяной знак.'),
 'шаблон5.pptx':dict(id='native-corporate',name='Корпоративный ритм',service_slides=[],exclude_slides=[8],cover_slide=1,closing_slide=10,data_slides=[8],semantic_keywords=['универсальный','компания','проект'],vector_slide_policy={'8':'chart/raster plot with sample series, excluded until data is rebound'},notes='Cy Grotesk V3 Grand + Garet + Horizon, корпоративная типографика и контрастные формы.8 — графики/образцы серий. СайтыReallyGreatSite и образцы имён/компаний не должны оставаться в новой работе.'),
 'шаблон6.pptx':dict(id='native-venture',name='Новая перспектива',service_slides=[],exclude_slides=[11],cover_slide=1,closing_slide=14,data_slides=[11],semantic_keywords=['универсальный','проект','бизнес','стартап'],vector_slide_policy={'11':'financial forecast chart image, excluded until data is rebound'},notes='Agrandir + Palm Club; свободная композиция и крупные выразительные слова. ПовторяющиесяINGOUDE COMPANY, дата12JUNE2030, контакты и @reallygreatsite — образцы идентичности/служебные подписи. Фото в заливках фигур.'),
 'шаблон7.pptx':dict(id='native-milk',name='Мягкая редакция',service_slides=[],exclude_slides=[9],cover_slide=1,closing_slide=10,data_slides=[],semantic_keywords=['продукты','питание','молоко','ферма','редакционный'],vector_slide_policy={'1':'milk-themed illustrations; retain only if new slide concerns dairy/food; otherwise replace in same bounds','3':'farm/dairy process imagery is topic-specific','4':'milk varieties and product imagery is topic-specific','6':'plant-based milk imagery is topic-specific','7':'source percentage must be replaced with provided number or a structural count, never kept'},notes='Bugaki + The Youngest Serif + Work Sans. Town & Co. и контакты повторяются в группах.9 — контакты, исключён. Декоративные фигуры сохраняются, но молочная продукция/ферма не должна сохраняться на посторонних темах.'),
 'шаблон8.pptx':dict(id='native-thesis',name='Академический контраст',service_slides=[],exclude_slides=[6,8],cover_slide=1,closing_slide=10,data_slides=[6,8],semantic_keywords=['универсальный','защита','исследование','аналитика'],vector_slide_policy={'6':'sample87%/42% metrics with source geometry; excluded until data is rebound','8':'comparative table with sample data, excluded until native table values are rebound'},notes='Archivo Black + Poppins, академическая геометрия. Presented by James Porter/Northline Group/2026 повторяются на каждом слайде как sample footer. Слайд2 agenda содержит8 пунктов: заполнять смысловыми разделами, а не считать фиксированным общим количеством слайдов.'),
}


DECORATIVE_MEDIA={
 # Stationery, anonymous illustrated speakers/readers and presentation tools
 # are visual framing, not subject-matter photographs. Never turn these blue
 # line motifs into paid raster photos. Geographic/political icons stay gated.
 'contest-of-ideas.pptx':[
  'image1.png','image2.png','image3.png','image4.png','image5.png','image8.png','image9.png',
  'image13.png','image15.png','image16.png','image18.png','image19.png','image20.png',
  'image22.png','image23.png','image25.png','image26.png','image27.png','image29.png',
  'image36.png','image37.png','image38.png','image39.png','image40.png','image41.png','image44.png','image45.png',
  'image49.png','image51.png','image57.png','image59.png','image65.png','image69.png','image72.png',
  'image77.png','image78.png','image79.png','image80.png','image82.png','image83.png','image85.png'],
 'шаблон1.pptx':['image1.png','image2.png','image3.png','image4.png','image5.png'],
 'шаблон2.pptx':['image1.png','image3.png','image5.png','image15.png','image18.png','image21.png','image23.png'],
 'шаблон4.pptx':['image1.jpeg','image2.png','image3.png','image4.png','image6.png','image7.png','image8.png','image11.jpeg'],
 'шаблон5.pptx':['image2.jpeg','image18.png'],
 'шаблон6.pptx':['image1.png','image3.png','image23.png'],
 'шаблон7.pptx':['image1.png','image5.png','image16.png'],
 'шаблон8.pptx':['image3.png','image5.png','image9.png'],
 'journalistic-layout.pptx':['image9.jpg'],
}
BRANDING_SHAPE_IDS={
 'clean-and-elegant-black-and-white-design.pptx':{'ppt/slideMasters/slideMaster1.xml':[9]},
 'journalistic-layout.pptx':{'ppt/slideMasters/slideMaster1.xml':[10]},
}
BRANDING_MEDIA={
 'clean-and-elegant-black-and-white-design.pptx':['image1.png','image2.png','image3.png','image4.png','image5.png'],
 'journalistic-layout.pptx':['image1.png','image2.png','image3.png','image4.png','image5.png'],
 'commemorate-take-your-puppy-to-the-office-day.pptx':['image29.png'],
 'contest-of-ideas.pptx':['image81.png'],
 'coronavirus-covid-19.pptx':['image70.png'],
 'gron-climate-change.pptx':['image67.png'],
 'шаблон8.pptx':['image1.png'],
}
SEMANTIC_MEDIA={
 'contest-of-ideas.pptx':{
  'image28.png':['географ','планет','земл','глобал','международ','климат','эколог','geograph','global','planet'],
  'image24.png':['запуск','развит','рост','будущ','инновац','старт','продвижен','стратег','перспектив','launch','growth'],
  'image46.png':['дискус','дебат','защит','право','солидар','активизм','обществен','debate','solidar'],
  'image60.png':['дискус','дебат','защит','право','солидар','активизм','обществен','debate','solidar'],
  'image17.png':['команд','люд','аудитор','участник','коллектив','сотрудник','team','people'],
  'image70.png':['команд','люд','аудитор','участник','коллектив','сотрудник','team','people'],
  'image71.png':['связ','систем','взаимодейств','пересечен','объедин','структур','connect','system'],
 },
 'coronavirus-covid-19.pptx':{
  **{f'image{n}.png':['вирус','инфекц','коронавирус','covid','virus','эпидем','пандем'] for n in (2,3,17,29,30)},
  'image6.png':['дых','легк','лёгк','пневмон','breath','lung'],
  'image8.png':['температур','лихорад','жар','fever','симптом'],
  'image11.png':['каш','капель','передач','респиратор','cough','droplet'],
  'image13.png':['симптом','насмор','выделен','nose'],
  'image15.png':['маск','защит','профилакти','предотвращ','mask','protect'],
  'image19.png':['маск','защит','профилакти','предотвращ','mask','protect'],
  'image21.png':['мыл','рук','гигиен','wash','soap'],
  'image31.png':['смерт','леталь','death','mortality'],
  'image33.png':['пандем','глобал','распростран','эпидем','pandemic'],
  'image36.png':['симптом','инфекц','заболев','illness'],
  'image38.png':['больниц','медицин','госпитал','hospital'],
  'image40.png':['безопас','защит','предотвращ','risk','профилакти'],
  'image42.png':['госпитал','стационар','терап','лечен','patient'],
  'image44.png':['контакт','прикоснов','гигиен','face','touch'],
  'image46.png':['дезинф','санитар','поверхност','disinfect'],
  'image48.png':['диагност','выявлен','тестир','исследован','test','diagnos'],
  'image50.png':['каш','капель','респиратор','cough'],
  'image52.png':['медсестр','врач','медицин','помощь','персонал'],
  'image54.png':['скор','неотлож','транспорт','ambulance'],
  'image56.png':['карантин','изоляц','quarant'],
  'image58.png':['мыть','рук','гигиен','wash'],
  'image60.png':['животн','летуч','зооноз','animal','bat'],
  'image62.png':['гигиен','бумаг','санитар','toilet'],
  'image64.png':['протокол','анамнез','запис','медицин','record'],
  'image66.png':['лекар','медикамент','терап','лечен','medicine'],
  'image68.png':['насмор','чих','симптом','sneez'],
 },
 'gron-climate-change.pptx':{
  **{f'image{n}.png':['географ','планет','земл','глобал','международ','климат','эколог','geograph','global','planet'] for n in (1,36)},
  **{f'image{n}.png':['эколог','природ','биоразно','лес','дерев','растен','сохране','nature','plant','forest'] for n in (24,27,28,34)},
  'image37.png':['атом','ядер','физик','nuclear','atom'],
  'image39.png':['аккумулят','батар','накопител','battery','storage'],
  'image41.png':['биотоплив','топлив','бензин','заправ','fuel'],
  'image43.png':['насеком','биоразно','экосистем','insect'],
  'image45.png':['биоразно','природ','эколог','сохране','nature'],
  'image47.png':['энерг','солн','возобнов','переход','solar','energy'],
  'image49.png':['электромоб','автомоб','транспорт','заряд','electric','vehicle'],
  'image51.png':['растен','лес','дерев','биоразно','plant','forest'],
  'image53.png':['иде','решен','инновац','солн','энерг','idea'],
  'image55.png':['вод','океан','мор','water','ocean'],
  'image57.png':['лед','лёд','ледник','тая','потеплен','ice','glacier'],
  'image59.png':['ветр','турбин','возобнов','wind'],
  'image61.png':['географ','глобал','планет','земл','климат','planet','earth'],
  'image63.png':['дом','энергоэффектив','здан','солн','home','building'],
  'image65.png':['погод','шторм','гроз','потеплен','климат','weather','storm'],
 },
 'шаблон2.pptx':{'image9.png':['документ','сертификат','достижен','результат','качество','document','certificate'],
  'image11.png':['почт','сообщен','коммуникац','обратн','связ','mail','message'],
  'image13.png':['сайт','браузер','интерфейс','цифров','систем','информац','website','browser']},
 'шаблон6.pptx':{'image5.png':['анализ','исследован','данн','оценк','показател','изучен','analytics','research'],
  'image7.png':['рост','развит','динамик','прогресс','увелич','перспектив','growth'],
  'image9.png':['иде','команд','совмест','участник','ideas','teamwork'],
  'image11.png':['команд','люд','участник','коллектив','сотрудник','team'],
  'image32.png':['прогресс','этап','развит','будущ','стратег','план','progress','roadmap']},
}
FONT_FALLBACKS={
 'Poppins':'Manrope','Poppins Light':'Manrope','Poppins SemiBold':'Manrope','Poppins Bold':'Manrope',
 'Coustard':'Prata','Libre Baskerville':'Prata','Newsreader':'Prata','Newsreader SemiBold':'Prata',
 'Anek Devanagari':'Golos Text','Horizon':'Manrope','Agrandir':'Manrope','Agrandir Bold':'Manrope',
 'Agrandir Grand Bold':'Manrope','Agrandir Grand Heavy':'Manrope','Palm Club':'Prata',
 'Bugaki':'Prata','The Youngest Serif':'Prata','Work Sans':'Golos Text','Archivo Black':'Manrope',
}

BRANDING=[r'slidesmania(?:\.com)?',r'slidesgo(?:\.com)?',r'slidecore(?:templates)?(?:\.com)?',r'(?:www\.)?reallygreat(?:web)?site\.com',r'@reallygreatsite',r'\+123[- ]456[- ]7890',r'hello@(?:mail\.com|reallygreatsite\.com)',r'helllo@reallygreatsite\.com',r'youremail@freepik\.com',r'yourwebsite\.com',r'mydomain\.com',r'Town\s*&\s*Co\.',r'INGOUDE COMPANY',r'Presented by James Porter',r'Northline Group',r'privyet@super-website\.ru']

def walk(shapes):
    for shape in shapes:
        if shape.shape_type==6:yield from walk(shape.shapes)
        yield shape

def inspect_file(path):
    presentation=Presentation(path);slides=[];fonts=set();colors=Counter();master_text=[];branding_nodes=[]
    with ZipFile(path) as archive:
        embedded_fonts=[n for n in archive.namelist() if n.startswith('ppt/fonts/')]
        for name in archive.namelist():
            if not name.startswith('ppt/') or not name.endswith('.xml'):continue
            root=etree.fromstring(archive.read(name))
            colors.update(root.xpath('//a:srgbClr/@val',namespaces=NS))
            texts=root.xpath('//a:t/text()',namespaces=NS)
            if name.startswith(('ppt/slideMasters/slideMaster','ppt/slideLayouts/slideLayout')) and any(t.strip() for t in texts):
                master_text.append({'part':name,'texts':texts})
            hits=[t for t in texts if any(re.search(p,t,re.I) for p in BRANDING)]
            if hits:branding_nodes.append({'part':name,'texts':hits})
        for number,slide in enumerate(presentation.slides,1):
            shapes=[]
            for shape in walk(slide.shapes):
                text=shape.text if shape.has_text_frame else ''
                if shape.has_text_frame:
                    for paragraph in shape.text_frame.paragraphs:
                        for run in paragraph.runs:
                            if run.font.name:fonts.add(run.font.name)
                shapes.append({'id':shape.shape_id,'name':shape.name,'type':int(shape.shape_type),'text':text,
                    'group':shape.shape_type==6,'picture':shape.shape_type==13,'chart':shape.has_chart,'table':shape.has_table,
                    'blips':len(shape._element.xpath('.//a:blip'))})
            slides.append({'slide':number,'texts':[s['text'] for s in shapes if s['text'].strip()],
                'pictures':sum(s['picture'] for s in shapes),'image_refs':len(slide._element.xpath('.//a:blip')),
                'charts':sum(s['chart'] for s in shapes),'tables':sum(s['table'] for s in shapes),'shapes':shapes})
    return {'filename':path.name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'slide_count':len(presentation.slides),
        'width_emu':presentation.slide_width,'height_emu':presentation.slide_height,'fonts':sorted(fonts),
        'colors':[color for color,count in colors.most_common(12)],'embedded_font_parts':embedded_fonts,
        'master_text':master_text,'branding_nodes':branding_nodes,'slides':slides}

def main():
    AUDIT.mkdir(parents=True,exist_ok=True);inventory={};overrides={}
    for path in sorted(SOURCE.glob('*.pptx')):
        data=inspect_file(path);inventory[path.name]=data
        review=dict(REVIEW[path.name]);review['fonts']=data['fonts'];review['colors']=data['colors']
        omitted=set(review['service_slides']+review['exclude_slides']+[review['cover_slide'],review['closing_slide']])
        review['body_slides']=[n for n in range(1,data['slide_count']+1) if n not in omitted]
        review['branding_patterns']=BRANDING
        review['decorative_media']=['ppt/media/'+name for name in DECORATIVE_MEDIA.get(path.name,[])]
        review['branding_shape_ids']=BRANDING_SHAPE_IDS.get(path.name,{})
        review['branding_media']=['ppt/media/'+name for name in BRANDING_MEDIA.get(path.name,[])]
        review['semantic_media']={'ppt/media/'+name:tags for name,tags in SEMANTIC_MEDIA.get(path.name,{}).items()}
        review['font_fallbacks']={family:FONT_FALLBACKS[family] for family in data['fonts'] if family in FONT_FALLBACKS}
        review['font_policy']='Preserve original embedded font when glyph coverage is verified. For Cyrillic missing from source font, apply nearest licensed Cyrillic family at the same size, weight, alignment and bounds; never leave missing glyphs. Fallback declarations are conditional, not permission to change supported fonts.'
        review['visually_reviewed']=True
        review['embedded_fonts']=True;review['source_sha256']=data['sha256'];review['slide_count']=data['slide_count']
        review['service_context_policy']='Keep original service/library slides in raw source/internal assets; never include them in generated customer decks.'
        review['image_policy']='Inspect every a:blip, including shape-fill and group images. Preserve frame geometry, srcRect crop, masks and z-order. Replace content imagery by slide meaning; retain neutral textures/decorations.'
        review['vector_policy']='Retain neutral geometry. Reuse semantic icons/maps/illustrations only when their original meaning matches the requested slide; otherwise hide or replace in the same bounds. Never reinterpret a fixed map/chart as generic decoration.'
        review['license_notes']=[]
        if path.name in ('journalistic-layout.pptx','clean-and-elegant-black-and-white-design.pptx'):
            review['license_notes'].append('Embedded instructions in a service layout state not to remove slidesmania.com side attribution and not to sell the template as-is/modified. Attribution/redistribution terms require operator review; this audit preserves exact source instructions internally.')
        if path.name.startswith('commemorate-'):
            review['license_notes'].append('Source slides39/40 distinguish free (keep attribution/Thanks) and premium (may remove attribution) use. Source restrictions also mention templates/database/redistribution. Retain source terms internally and confirm operator rights before public distribution.')
        if path.name in ('coronavirus-covid-19.pptx','gron-climate-change.pptx'):
            review['license_notes'].append('Source instruction slide references Creative Commons Attribution4.0/Slidecore. Keep original terms and resource credits in raw/internal source metadata.')
        overrides[path.name]=review
    (AUDIT/'inventory.json').write_text(json.dumps(inventory,ensure_ascii=False,indent=2))
    OVERRIDES.parent.mkdir(parents=True,exist_ok=True);OVERRIDES.write_text(json.dumps(overrides,ensure_ascii=False,indent=2))
    report=['# Native PPTX template inventory','',f'{len(inventory)} originals; {sum(d["slide_count"] for d in inventory.values())} source slides. Originals unchanged.','']
    for filename,d in overrides.items():
        report.extend([f'## {filename}',f'- Runtime ID: `{d["id"]}`; display: {d["name"]}.',f'- Cover {d["cover_slide"]}; closing {d["closing_slide"]}; body {d["body_slides"]}.',f'- Service: {d["service_slides"]}; excluded unsafe/demo: {d["exclude_slides"]}.',f'- Fonts: {", ".join(d["fonts"])}. Embeddedfontparts: {len(inventory[filename]["embedded_font_parts"])}.',f'- {d["notes"]}',*[f'- Rights note: {n}' for n in d['license_notes']],''])
    (AUDIT/'AUDIT.md').write_text('\n'.join(report))
    print(f'Audited {len(inventory)} templates / {sum(d["slide_count"] for d in inventory.values())} slides. Wrote {OVERRIDES.relative_to(ROOT)}.')

if __name__=='__main__':main()
