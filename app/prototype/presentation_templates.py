"""Ten art directions and fixed slide compositions, shared by SVG/PPTX/PDF.

Original designs informed by Gamma's public template gallery. No Gamma assets
are shipped. Geometry, fonts, icons and copy budgets have a single source.
"""
from __future__ import annotations
import json
from pathlib import Path

ASSETS=Path(__file__).parent/'assets'
FONT_DIR=ASSETS/'presentation-fonts'
TEMPLATES=[
 dict(id='editorial',name='Редакция',description='Журнальная типографика, кремовая бумага и крупная фотография.',tags=['Доклад','Гуманитарные'],colors=['F4EEE4','242720','A84C36'],display='Prata',body='Golos Text',cover='editorial',layouts=['editorial','cards','timeline','metrics','statement','comparison','grid','panorama']),
 dict(id='noir',name='Нуар',description='Кинематографичный тёмный фон, светлая типографика и кадры во весь слайд.',tags=['Выступление','Акцент'],colors=['131519','F5F1E9','D7EA75'],display='Manrope',body='Golos Text',cover='poster',layouts=['statement','metrics','panorama','cards','editorial','timeline','grid','comparison']),
 dict(id='aurora',name='Аврора',description='Лавандовые плоскости, округлые формы и свободная композиция.',tags=['Креатив','Идеи'],colors=['EDE7F6','2C2144','7144BC'],display='Manrope',body='Golos Text',cover='orbit',layouts=['grid','quote','cards','metrics','panorama','comparison','timeline','editorial']),
 dict(id='atlas',name='Атлас',description='Красный акцент, крупные номера и строгая информационная сетка.',tags=['Исследование','Отчёт'],colors=['F0F0E9','18222B','C44236'],display='Golos Text',body='Golos Text',cover='grid',layouts=['metrics','comparison','timeline','grid','editorial','cards','panorama','statement']),
 dict(id='terra',name='Терра',description='Тёплый терракотовый фон, спокойные засечки и архитектурные пропорции.',tags=['История','Культура'],colors=['F1DDCD','432C28','AF492F'],display='Prata',body='Golos Text',cover='window',layouts=['quote','editorial','panorama','cards','comparison','metrics','grid','timeline']),
 dict(id='cobalt',name='Кобальт',description='Контраст синего и сливочного, смелые полосы и выразительные заголовки.',tags=['Бизнес','Проекты'],colors=['F5F0DC','183EA8','C24C2B'],display='Manrope',body='Golos Text',cover='band',layouts=['cards','panorama','metrics','comparison','timeline','statement','grid','editorial']),
 dict(id='studio',name='Студия',description='Лайм, графит и обложки в духе современного плаката.',tags=['Технологии','Питч'],colors=['E5EF73','1F2420','424C38'],display='Manrope',body='Golos Text',cover='type',layouts=['comparison','statement','metrics','grid','cards','panorama','editorial','timeline']),
 dict(id='botanical',name='Ботаника',description='Глубокий зелёный, природные формы и воздушная композиция.',tags=['Природа','Образование'],colors=['EAF0E3','183E2D','7B572D'],display='Prata',body='Golos Text',cover='frame',layouts=['editorial','timeline','quote','cards','grid','metrics','comparison','panorama']),
 dict(id='blueprint',name='Чертёж',description='Тёмный индиго, моноширинные подписи и инженерная геометрия.',tags=['Наука','Техника'],colors=['122443','EDF4FC','6DD7EE'],display='Manrope',body='Golos Text',cover='split',layouts=['timeline','metrics','grid','comparison','cards','editorial','panorama','statement']),
 dict(id='prism',name='Призма',description='Геометричный коллаж, коралловые акценты и блоки разного масштаба.',tags=['Маркетинг','Творчество'],colors=['F3ECE6','29213D','BB493E'],display='Golos Text',body='Golos Text',cover='collage',layouts=['grid','cards','comparison','quote','metrics','timeline','statement','panorama']),
]
BY_ID={t['id']:t for t in TEMPLATES}
DEFAULT='editorial'

def template_id(settings=None):
    value=(settings or {}).get('presentation_template',DEFAULT)
    if value=='auto':value=DEFAULT
    if value not in BY_ID:raise ValueError('unknown_presentation_template')
    return value

def role_for(index,total,settings=None):
    theme=BY_ID[template_id(settings)]
    return 'cover' if index==0 else 'closing' if index==total-1 else theme['layouts'][(index-1)%len(theme['layouts'])]

def bullet_capacity(role):
    return 0 if role=='cover' else 3 if role in ('cards','grid','timeline','closing') else 2

def catalog():
    return [{**{k:t[k] for k in ('id','name','description','tags','colors')},'preview_count':5} for t in TEMPLATES]

def layout(slide,index,total,image_bytes,settings=None):
    from .presentations import _text
    theme=BY_ID[template_id(settings)]
    bg,fg,accent=theme['colors'];dark=theme['id'] in ('noir','blueprint')
    muted='BBC5CB' if dark else fg
    panel='24344C' if dark else 'FFFFFF'
    display,body=theme['display'],theme['body']
    title=str(slide.get('title','')).strip();subtitle=str(slide.get('subtitle','')).strip()
    bullets=slide.get('bullets',[])[:4];lead=slide.get('lead','').strip();metrics=slide.get('metrics',[])
    if not title or len(title)>160 or len(subtitle)>280 or len(bullets)>4:
        raise ValueError('presentation_invalid_copy')
    role=role_for(index,total,settings)
    objects=[]
    def rect(x,y,w,h,color,r=0,opacity=1):objects.append(dict(kind='rect',x=x,y=y,w=w,h=h,color=color,radius=r,opacity=opacity))
    def ellipse(x,y,w,h,color):objects.append(dict(kind='ellipse',x=x,y=y,w=w,h=h,color=color))
    def line(x,y,w,h,color=accent,stroke=1):objects.append(dict(kind='line',x=x,y=y,w=w,h=h,color=color,stroke=stroke))
    def text(value,x,y,w,h,size=22,minimum=16,color=fg,font=body,bold=False):
        if str(value).strip():objects.append(_text(value,x,y,w,h,size,minimum,color,bold,font=font))
    def photo(x,y,w,h,mask=None):objects.append(dict(kind='image',x=x,y=y,w=w,h=h,data=image_bytes,mask=mask))
    def icon(name,x,y,size=26,color=accent):objects.append(dict(kind='icon',x=x,y=y,w=size,h=size,name=name,color=color,stroke=1.6))
    def label(value,x=42,y=29,color=muted):text(value.upper(),x,y,650,18,10,9,color,font='IBM Plex Mono')
    def header(width=876):text(title,42,63,width,96,34,23,font=display,bold=display!='Prata')
    def rows(items,x,y,w,size=20,gap=83):
        for n,value in enumerate(items):
            icon(['target','layers','compass','leaf'][n%4],x,y+n*gap+2,23)
            text(value,x+39,y+n*gap,w-39,gap-12,size,16)
    def kicker():
        label(slide.get('eyebrow') or ('Ключевые идеи' if role!='closing' else 'Главное из выступления'))
    rect(0,0,960,540,bg)
    if role=='cover':
        cover=theme['cover']
        if cover=='editorial':
            photo(527,0,433,540);rect(0,0,527,540,bg);line(42,70,441,0,fg)
            label('ТЕМА / ВЫСТУПЛЕНИЕ');text(title,42,108,435,249,42,27,font=display)
            text(subtitle,42,392,416,90,18,15);icon('arrow-up-right',459,455,28)
        elif cover=='poster':
            photo(0,0,960,540);rect(0,0,630,540,bg,opacity=.92);rect(630,0,330,540,bg,opacity=.20)
            label('В центре внимания',color=accent);text(title,42,131,570,239,48,29,fg,display,True)
            text(subtitle,44,405,500,78,19,15,fg);line(44,91,92,0,accent,4)
        elif cover=='orbit':
            ellipse(478,-101,597,646,'D9CBF0');photo(535,86,352,352,'circle')
            label('Идея, которая меняет взгляд');text(title,46,130,460,233,43,27,font=display,bold=True)
            text(subtitle,46,399,420,82,18,15);ellipse(850,34,34,34,accent);icon('sparkles',864,461,35)
        elif cover=='grid':
            line(42,73,876,0,fg);line(632,29,0,450,fg)
            label('Исследование / Обзор');text('01',42,94,160,119,94,70,accent,'IBM Plex Mono')
            text(title,42,238,552,162,36,25,font=display,bold=True);text(subtitle,42,432,548,62,18,15)
            photo(662,110,256,302);icon('globe',854,445,46)
        elif cover=='window':
            rect(547,0,413,540,accent);photo(577,50,341,440,'arch')
            label('Открываем новые смыслы');text(title,42,117,470,240,41,26,font=display)
            text(subtitle,42,401,455,88,18,15);line(42,82,58,0,fg,2)
        elif cover=='band':
            photo(422,0,538,540);rect(0,0,460,540,fg);rect(0,349,960,191,bg)
            label('Точка зрения',color=bg);text(title,42,99,407,238,39,26,bg,display,True)
            text(subtitle,44,388,609,101,22,17,fg);icon('arrow-up-right',834,394,61,fg)
        elif cover=='type':
            text('НОВЫЙ ВЗГЛЯД',42,34,770,30,16,14,font='IBM Plex Mono')
            text(title,42,103,663,227,49,29,font=display,bold=True)
            photo(667,298,293,242);rect(0,358,630,182,fg)
            text(subtitle,42,397,528,94,21,17,bg);icon('move-up-right',837,50,63)
        elif cover=='frame':
            rect(492,0,468,540,fg);photo(524,38,404,464,'arch')
            label('Природа идей');text(title,42,117,414,246,39,25,font=display)
            text(subtitle,42,404,402,87,18,15);icon('leaf',426,37,29)
        elif cover=='split':
            for x in range(0,961,40):line(x,0,0,540,'263A57',.4)
            for y in range(0,541,40):line(0,y,960,0,'263A57',.4)
            photo(564,101,354,354);line(544,80,0,398,accent)
            label('Система / Идеи / Решения',color=accent);text(title,42,120,474,247,40,26,font=display,bold=True)
            text(subtitle,42,409,466,81,18,15);icon('workflow',860,39,31)
        else:
            photo(568,0,392,310);rect(568,310,392,230,accent);ellipse(678,356,135,135,bg)
            rect(0,0,528,540,bg);label('Дизайн мысли');text(title,42,119,476,247,42,27,font=display,bold=True)
            text(subtitle,42,407,468,84,18,15);icon('sparkles',725,401,45,fg)
    elif role=='closing':
        photo(633,0,327,540);rect(0,0,633,540,fg if not dark else '08152A')
        closing_fg=bg if not dark else fg
        label('Выводы / Что запомнить',color=closing_fg)
        text(title,42,86,546,108,42,27,closing_fg,display,display!='Prata')
        text(lead or subtitle,42,209,538,95,21,17,closing_fg)
        for n,item in enumerate(bullets[:3]):
            icon('check',42,332+n*48,22,closing_fg);text(item,78,330+n*48,505,43,17,14,closing_fg)
    elif role=='statement':
        photo(0,0,960,540);rect(0,0,655,540,'10191B',opacity=.94);rect(655,0,305,540,'10191B',opacity=.22)
        label('Ключевая мысль',color='E9EDD5')
        text(title,42,96,566,165,42,26,'FFFFFF',display,display!='Prata')
        text(lead or subtitle,42,285,545,89,23,17,'F3F4EC')
        text(' / '.join(bullets[:2]),42,408,548,72,17,14,'FFFFFF');icon('arrow-up-right',849,53,43,'FFFFFF')
    elif role=='editorial':
        photo(0,0,379,540);rect(347,0,32,540,accent)
        label('Объясняем главное',418);text(title,418,84,497,136,35,23,font=display,bold=display!='Prata')
        text(lead or subtitle,418,238,493,91,20,16)
        rows(bullets[:2],418,361,491,18,65)
    elif role=='cards':
        photo(0,0,960,238);rect(0,0,960,238,'091519',opacity=.46)
        text(title,42,55,854,118,36,24,'FFFFFF',display,display!='Prata')
        rect(0,238,960,302,bg)
        values=bullets[:3] or [lead or subtitle]
        count=len(values);gap=16;w=(876-gap*(count-1))/count
        for n,value in enumerate(values):
            x=42+n*(w+gap);rect(x,215,w,263,panel,12);icon(['lightbulb','target','layers'][n],x+22,242,30)
            label(f'{n+1:02d}',x+22,298);text(value,x+22,335,w-44,119,23,16)
    elif role=='timeline':
        kicker();header();text(lead or subtitle,42,164,855,70,18,15)
        values=bullets[:3] or [lead or subtitle];count=len(values);w=876/count
        line(60,271,824,0,accent,2)
        for n,value in enumerate(values):
            x=42+n*w;ellipse(x,254,34,34,accent);text(str(n+1),x+10,261,20,20,13,12,bg,font='IBM Plex Mono')
            text(value,x,309,w-34,94,20,16)
        photo(42,426,876,68)
    elif role=='metrics':
        kicker();header(582);photo(674,0,286,540);rect(652,0,22,540,accent)
        values=metrics[:2]
        if values:
            for n,m in enumerate(values):
                x=42+n*294;text(m['value'],x,219,272,103,76,38,accent,display,True)
                text(m['label'],x,337,259,92,20,16)
            text(lead or subtitle,42,444,571,51,17,14)
        else:
            # Numbered ideas are structural, never fabricated statistical claims.
            values=bullets[:2] or [lead or subtitle]
            for n,value in enumerate(values):
                x=42+n*294;text(f'{n+1:02d}',x,214,260,116,91,70,accent,display,True)
                text(value,x,350,260,121,22,16)
    elif role=='comparison':
        kicker();header();photo(400,187,190,260,'arch')
        values=bullets[:2] or [lead or subtitle]
        for n,value in enumerate(values):
            x=42 if n==0 else 630
            label(f'АСПЕКТ {n+1:02d}',x,217,accent);line(x,259,280,0,accent,2)
            text(value,x,288,280,152,25,17)
        text(lead or subtitle,42,463,876,37,16,14)
    elif role=='grid':
        kicker();header(552);photo(641,42,277,446)
        values=bullets[:3] or [lead or subtitle]
        for n,value in enumerate(values):
            y=191+n*98;rect(42,y,563,86,panel,10);icon(['layers','globe','zap'][n],60,y+20,26)
            text(value,105,y+17,473,58,21,16)
    elif role=='quote':
        photo(591,118,327,327,'circle');label('Главная идея');icon('sparkles',851,42,33)
        text(title,42,81,490,114,34,23,font=display,bold=display!='Prata')
        line(42,225,66,0,accent,4);text(lead or subtitle,42,261,489,152,29,19,font=display)
        text(' · '.join(bullets[:2]),42,443,494,55,16,14)
    elif role=='panorama':
        photo(0,0,960,322);rect(0,283,960,257,bg);rect(42,264,69,39,accent)
        text(title,42,323,556,122,36,24,font=display,bold=display!='Prata')
        text(lead or subtitle,644,325,274,82,19,15)
        text(' · '.join(bullets[:2]),644,427,274,63,16,14)
    # Consistent footer; no text over unknown photo brightness.
    footer_bg=bg if role not in ('cover','closing','statement','editorial','metrics') else None
    if footer_bg:rect(0,506,960,34,footer_bg)
    if role not in ('cover','statement','editorial','metrics','closing'):
        label(theme['name'],42,513,fg);text(f'{index+1:02d} / {total:02d}',844,513,80,16,9,9,fg,font='IBM Plex Mono')
    return objects
