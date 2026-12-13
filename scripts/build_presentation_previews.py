"""Build static previews using the real slide layout, offline and without AI.

Run with a Python with fontTools+brotli available; renderer dependencies from
project .venv must be accessible. No dependency is needed by the running app.
"""
import base64,io,json,sys,zipfile
from pathlib import Path
from xml.sax.saxutils import escape
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.prototype import presentations as p
from app.prototype.presentation_templates import TEMPLATES,layout,catalog,FONT_DIR
from PIL import Image

TITLE='Энергия нового времени'
SAMPLES=[
 dict(title=TITLE,subtitle='Как технологии меняют привычный мир',bullets=[],image_prompt='Sample photo',notes=''),
 dict(title='Идеи, которые работают',subtitle='Одна ясная мысль — в основе каждого решения',lead='От наблюдения к пониманию: замечать изменения и находить новые возможности.',bullets=['Понять контекст и сформулировать задачу','Выбрать подход, который подходит людям','Проверить результат на практике'],image_prompt='Sample photo',notes=''),
 dict(title='От идеи к действию',subtitle='Последовательность, которая помогает двигаться вперёд',lead='Хорошие решения складываются из понятных шагов.',bullets=['Исследование: понять задачу и ограничения','Решение: выбрать подход и проверить гипотезу','Результат: оценить эффект и сделать выводы'],image_prompt='Sample photo',notes=''),
 dict(title='В центре — главное',subtitle='Меньше лишнего. Больше ясности.',lead='Большая идея начинается с точного вопроса.',bullets=['Ясная цель направляет работу','Практика превращает идею в результат','Обратная связь помогает расти'],metrics=[{'value':'3','label':'шага: исследование, решение и проверка'},{'value':'1','label':'цель объединяет все действия'}],image_prompt='Sample photo',notes=''),
 dict(title='Что стоит запомнить',subtitle='Мыслить системно. Объяснять просто. Действовать осознанно.',lead='Сильная идея понятна без лишних слов.',bullets=['Начните с главного вопроса','Проверьте решение на практике','Сохраните выводы и следующий шаг'],image_prompt='Sample photo',notes=''),
]

def photos():
    source=ROOT/'.local/presentation-review/live/presentation.pptx'
    with zipfile.ZipFile(source) as z:
        names=[n for n in z.namelist() if n.startswith('ppt/media/')][:5]
        results=[]
        for name in names:
            im=Image.open(io.BytesIO(z.read(name))).convert('RGB');im.thumbnail((800,600))
            b=io.BytesIO();im.save(b,'JPEG',quality=78);results.append(b.getvalue())
    return results

FONT_CACHE={}
def embedded_font(name):
    if name not in FONT_CACHE:
        # FontTools is a build-only tool. Subset is enough for all Russian preview copy.
        from fontTools import subset
        from fontTools.ttLib import TTFont
        options=subset.Options();options.flavor='woff2';options.recalc_timestamp=False
        font=TTFont(FONT_DIR/(name+'.ttf'));sub=subset.Subsetter(options=options)
        sub.populate(text=''.join(chr(c) for c in range(32,127))+''.join(chr(c) for c in range(0x400,0x500))+'—–•·№«»')
        sub.subset(font);font.flavor='woff2';out=io.BytesIO();font.save(out)
        FONT_CACHE[name]=base64.b64encode(out.getvalue()).decode()
    return FONT_CACHE[name]

def svg(objects):
    defs=[];parts=[];fonts=set()
    for i,o in enumerate(objects):
        x,y,w,h=(o[k] for k in ('x','y','w','h'));color='#'+o.get('color','000000')
        if o['kind']=='rect':parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{o.get("radius",0)}" fill="{color}" opacity="{o.get("opacity",1)}"/>')
        elif o['kind']=='ellipse':parts.append(f'<ellipse cx="{x+w/2}" cy="{y+h/2}" rx="{w/2}" ry="{h/2}" fill="{color}"/>')
        elif o['kind']=='line':parts.append(f'<path d="M{x},{y} l{w},{h}" fill="none" stroke="{color}" stroke-width="{o["stroke"]}"/>')
        elif o['kind']=='icon':
            for path in p._icon_paths(o['name']):
                coords=' '.join(('M' if n==0 else 'L')+f'{px:.3f},{py:.3f}' for n,(px,py) in enumerate(path))
                parts.append(f'<path d="{coords}" transform="translate({x} {y}) scale({w/24})" fill="none" stroke="{color}" stroke-width="{o["stroke"]*24/w}" stroke-linecap="round" stroke-linejoin="round"/>')
        elif o['kind']=='image':
            img=base64.b64encode(o['data']).decode();clip=''
            if o.get('mask'):
                if o['mask']=='circle':shape=f'<ellipse cx="{x+w/2}" cy="{y+h/2}" rx="{w/2}" ry="{h/2}"/>'
                else:shape=f'<path d="M{x},{y+h} V{y+w/2} A{w/2},{w/2} 0 0 1 {x+w},{y+w/2} V{y+h} Z"/>'
                defs.append(f'<defs><clipPath id="crop{i}">{shape}</clipPath></defs>');clip=f' clip-path="url(#crop{i})"'
            parts.append(f'<image x="{x}" y="{y}" width="{w}" height="{h}" preserveAspectRatio="xMidYMid slice"{clip} href="data:image/jpeg;base64,{img}"/>')
        else:
            font=o['pdf_font'];fonts.add(font)
            for n,line in enumerate(o['lines']):
                parts.append(f'<text x="{x}" y="{y+o["size"]+n*o["leading"]}" font-family="{font}" font-size="{o["size"]}" fill="{color}">{escape(line)}</text>')
    css=''.join('@font-face{font-family:"'+font+'";src:url(data:font/woff2;base64,'+embedded_font(font)+') format("woff2");}' for font in sorted(fonts))
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 540" width="960" height="540"><metadata>Fonts: Manrope, Golos Text, Prata, IBM Plex Mono (SIL OFL 1.1). Lucide icons (ISC). See LICENSES.txt.</metadata><style>'+css+'</style>'+''.join(defs+parts)+'</svg>'

def main():
    output=ROOT/'public/presentation-templates';output.mkdir(exist_ok=True,parents=True)
    images=photos();p._fonts()
    for theme in TEMPLATES:
        settings={'pages':10,'presentation_template':theme['id']}
        # Same fixed layout sequence and typography used by the actual exports.
        indices=[0,1,2,4,9]
        for page,(index,copy) in enumerate(zip(indices,SAMPLES),1):
            objects=layout(copy,index,10,images[(page-1)%len(images)],settings)
            (output/f'{theme["id"]}-{page}.svg').write_text(svg(objects))
    (output/'catalog.json').write_text(json.dumps(catalog(),ensure_ascii=False,indent=2))
    notices=[]
    for path in sorted(FONT_DIR.glob('*OFL.txt')):
        notices.append(path.name+'\n'+path.read_text())
    icons=FONT_DIR.parent/'presentation-icons'
    for path in sorted(icons.glob('*LICENSE*')):
        notices.append('Lucide '+path.name+'\n'+path.read_text())
    (output/'LICENSES.txt').write_text('\n\n'.join(notices))
    print('Built 50 previews without API calls.')
if __name__=='__main__':main()
