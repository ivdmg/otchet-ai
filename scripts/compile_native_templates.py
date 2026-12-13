"""Prepare uploaded PPTX files without changing originals or calling any AI API.

Produces per-template clean.pptx,service-library.pptx, manifest and compactguide.
The runtime clones clean slides and replaces only manifest slots.
"""
from __future__ import annotations
import copy,hashlib,io,json,math,posixpath,re,sys,zipfile,shutil
from pathlib import Path
from collections import Counter
from lxml import etree as ET
from PIL import Image
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(Path(__file__).parent))
from app.prototype import native_presentations as n
from app.prototype.presentation_templates import FONT_DIR
from native_template_assets import clean_source_parts
NS=n.NS;A=n.A;P=n.P;R=n.R
OVERRIDES=ROOT/'app/prototype/assets/native-template-overrides.json'

def zip_bytes(parts):
 out=io.BytesIO()
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for name,data in parts.items():z.writestr(name,data)
 return out.getvalue()

def shape_id(shape):
 element=shape.find('.//{'+P+'}cNvPr')
 return 's'+element.get('id') if element is not None else None

def geometry(shape):
 transform=shape.find('{'+P+'}spPr/{'+A+'}xfrm')
 if transform is None:transform=shape.find('{'+P+'}grpSpPr/{'+A+'}xfrm')
 if transform is None:return None
 off=transform.find('{'+A+'}off');ext=transform.find('{'+A+'}ext')
 if off is None or ext is None:return None
 box=[float(off.get('x')),float(off.get('y')),float(ext.get('cx')),float(ext.get('cy'))]
 parent=shape.getparent()
 while parent is not None:
  if ET.QName(parent).localname=='grpSp':
   transform=parent.find('{'+P+'}grpSpPr/{'+A+'}xfrm')
   if transform is not None:
    po=transform.find('{'+A+'}off');pe=transform.find('{'+A+'}ext');co=transform.find('{'+A+'}chOff');ce=transform.find('{'+A+'}chExt')
    if all(e is not None for e in (po,pe,co,ce)) and float(ce.get('cx')) and float(ce.get('cy')):
     sx=float(pe.get('cx'))/float(ce.get('cx'));sy=float(pe.get('cy'))/float(ce.get('cy'))
     box=[(box[0]-float(co.get('x')))*sx+float(po.get('x')),(box[1]-float(co.get('y')))*sy+float(po.get('y')),box[2]*sx,box[3]*sy]
  parent=parent.getparent()
 return box

def text_style(shape):
 attrs=shape.xpath('./p:txBody/a:p/a:r/a:rPr|./p:txBody/a:p/a:pPr/a:defRPr|./p:txBody/a:p/a:endParaRPr',namespaces=NS)
 sized=[e for e in attrs if e.get('sz')]
 primary=max(sized,key=lambda e:float(e.get('sz'))) if sized else (attrs[0] if attrs else None)
 size=float(primary.get('sz','1800'))/100 if primary is not None else 18
 fonts=primary.findall('{'+A+'}latin') if primary is not None else []
 if not fonts:fonts=shape.xpath('./p:txBody//a:latin',namespaces=NS)
 font=fonts[0].get('typeface','Arial') if fonts else 'Arial'
 bold=primary is not None and primary.get('b')=='1'
 return font,size,bold

def aspect(width,height,mask):
 ratio=width/height
 if mask in ('ellipse','flowChartDelay') and .8<ratio<1.25:return '1:1','1024x1024'
 ratios={'16:9':16/9,'3:2':1.5,'4:3':4/3,'1:1':1,'3:4':.75,'2:3':2/3,'9:16':9/16}
 closest=min(ratios,key=lambda key:abs(math.log(ratio/ratios[key])))
 dims={'16:9':'1536x864','3:2':'1536x1024','4:3':'1368x1024','1:1':'1024x1024','3:4':'1024x1368','2:3':'1024x1536','9:16':'864x1536'}
 return closest,dims[closest]

def slide_details(root,slide_num,slide_size,rels,parts,override,font_info):
 width,height=slide_size;texts=[];images=[];page=[];mirrors=[]
 root_shapes=root.xpath('.//p:sp[p:txBody]',namespaces=NS)
 for shape in root_shapes:
  value='\n'.join(''.join(p.itertext()) for p in [])
  paragraphs=shape.xpath('./p:txBody/a:p',namespaces=NS)
  value='\n'.join(''.join(p.xpath('.//a:t/text()',namespaces=NS)) for p in paragraphs).strip()
  box=geometry(shape)
  if not value or not re.search(r'\w',value) or not box:continue
  if value.strip() in ('ТН','TN'):
   shape.getparent().remove(shape);continue
  font,size,bold=text_style(shape)
  if size<6:continue
  x,y,w,h=box
  body=shape.find('{'+P+'}txBody/{'+A+'}bodyPr')
  left=float(body.get('lIns','91440')) if body is not None else 91440
  right=float(body.get('rIns','91440')) if body is not None else 91440
  top=float(body.get('tIns','45720')) if body is not None else 45720
  bottom=float(body.get('bIns','45720')) if body is not None else 45720
  available_w=max(8,(w-left-right)/n.EMU);available_h=max(size,(h-top-bottom)/n.EMU)
  columns=math.floor(available_w/(size*.56));rows=max(1,math.floor((available_h+size*.22)/(size*1.14)))
  cap=max(1,min(320,math.floor(columns*rows*.9)))
  # Fonts oftenuseextreme letterspacing; native samplelength is a second bound.
  spc=shape.xpath('.//a:rPr/@spc',namespaces=NS)
  if spc and max(map(float,spc))>100:cap=max(1,int(cap*.8))
  title=size>=28 or (len(value)<60 and size>=20)
  kind='title' if title else 'number' if re.fullmatch(r'[\d,.+%$€₽ −–—]+',value) else 'label' if cap<45 else 'body'
  if re.fullmatch(r'\d{1,2}',value) and (y>height*.87 or (x<width*.1 and y<height*.12)):
   page.append({'id':shape_id(shape)});continue
  if re.fullmatch(r'(?:0?\d|[12]\d|30)[.]?|[ABCАБВ]',value):continue
  # Repeatedfooteridentity and sampledates do not become fabricatedauthornames.
  if (len(value)<80 and (re.search(r'presented by|\b20\d\d\b|\bJUNE\b|Phone Number|Email Address|Website Address',value,re.I))
      and (y<height*.12 or y>height*.85)):
   shape.getparent().remove(shape);continue
  info=font_info.get(font,{})
  slot={'id':shape_id(shape),'kind':kind,'max_chars':cap,'sample':value[:65],
        'font':font,'size_pt':size,'bold':bold,'width_pt':round(available_w,2),'height_pt':round(available_h,2),
        'line_height':1.14,'box':[round(v) for v in box]}
  if info.get('metric_font'):slot['metric_font']=info['metric_font']
  if info.get('metric_file'):slot['metric_file']=info['metric_file']
  parent=shape.getparent()
  slot['group']=shape_id(parent) if parent is not None and ET.QName(parent).localname=='grpSp' else 'column-'+str(min(2,max(0,int(x/(width/3)))))
  # Only overlapping repeatedheadingcopiesare decorative mirror text.
  for earlier in texts:
   ex,ey,ew,eh=earlier['box']
   if earlier['sample']==value[:65] and title and abs(ex-x)<w*.1 and abs(ey-y)<h*.7:
    mirrors.append({'id':slot['id'],'mirror_of':earlier['id']});break
  else:texts.append(slot)
 # Everyimagefill counts, including Canva p:sp imageframes andcustomgeometry.
 blips=root.xpath('.//a:blip',namespaces=NS)
 neutral=set(override.get('decorative_media',[]));brand=set(override.get('branding_media',[]))
 semantic=override.get('semantic_media',{})
 seen=set()
 for blip in blips:
  rid=blip.get('{'+R+'}embed');media=rels.get(rid)
  if not media or media in neutral or media in brand:continue
  shape=blip
  while shape is not None and ET.QName(shape).localname not in ('sp','pic','grpSp','bg'):shape=shape.getparent()
  if shape is None:continue
  sid='background' if ET.QName(shape).localname=='bg' else shape_id(shape)
  if sid in seen:continue
  box=geometry(shape) if sid!='background' else [0,0,width,height]
  if not box:continue
  x,y,w,h=box
  if w<1 or h<1:continue
  seen.add(sid)
  geometry_node=shape.find('{'+P+'}spPr/{'+A+'}prstGeom')
  mask=geometry_node.get('prst') if geometry_node is not None else 'custom' if shape.find('{'+P+'}spPr/{'+A+'}custGeom') is not None else 'rect'
  ratio,size=aspect(w,h,mask)
  kind='photo';alpha=False
  try:
   im=Image.open(io.BytesIO(parts[media]));alpha=im.mode in ('RGBA','LA')
   if alpha and min(im.size)<512:kind='illustration'
  except Exception:kind='illustration'
  keywords=semantic.get(media,[])
  hint=('A clear standalone illustration of this slide, not a repeated cover scene. ' if kind=='illustration' else 'A contextual photograph explaining this slide. ')
  hint+=f'Compose for {ratio} frame; keep essential subject away from the edges.'
  if mask in ('ellipse','flowChartDelay','custom'):hint+=' Place the main subject in the center for the original shaped mask.'
  if alpha:hint+=' Isolated subject with a plain uniform background matching the template palette; no letters.'
  images.append({'id':sid,'kind':kind,'size':size,'aspect_ratio':ratio,'mask':mask,'box':[round(v) for v in box],
                 'prompt_hint':hint,'original_media':media,'reuse_keywords':keywords})
 # Native purevector illustrations (not text, photos, simpleframes or grids).
 # Matchsourcekeywordpolicy; otherwise replace in same bounds, not blindly reuse.
 topic_tags=[w for w in override.get('semantic_keywords',[]) if w not in ('универсальный','иллюстрация','редакционный','монохром','минимализм','проект','компания','бизнес','коллаж','обсуждение','образование','исследование','аналитика','защита','техника','будущее')]
 for group in root.xpath('.//p:grpSp',namespaces=NS):
  if group.xpath('.//a:t|.//a:blip',namespaces=NS):continue
  box=geometry(group)
  if not box or len(group.xpath('.//a:custGeom',namespaces=NS))<4:continue
  if group.getparent() is not None and ET.QName(group.getparent()).localname=='grpSp':continue
  x,y,w,h=box
  if w*h<width*height*.004 or not topic_tags:continue
  sid=shape_id(group)
  if not sid or sid in seen:continue
  ratio,size=aspect(w,h,'rect');seen.add(sid)
  images.append({'id':sid,'kind':'vector','size':size,'aspect_ratio':ratio,'mask':'rect','box':[round(v) for v in box],
                 'prompt_hint':f'Flat vector style illustration matching the source palette, {ratio} composition, showing this slide concept. No text.',
                 'reuse_keywords':topic_tags})
 if texts:
  # Thereisoneprimarytitleevenifnativefontsmall/implicitstyle.
  primary=max(texts,key=lambda s:(s['size_pt'],s['width_pt']))
  if not any(t['kind']=='title' for t in texts):primary['kind']='title'
 signature=('text' if not images else 'hero' if len(texts)<=2 else 'gallery' if len(images)>2 else 'split')+'-'+str(min(len(texts),5))
 return {'source_slide':slide_num,'text_slots':texts,'image_slots':images,'page_slots':page,'mirror_slots':mirrors,'signature':signature}

def main():
 overrides=json.loads(OVERRIDES.read_text());catalog=[]
 for filename,override in overrides.items():
  source=ROOT/'presentation-templates'/filename;original=source.read_bytes()
  with zipfile.ZipFile(io.BytesIO(original)) as z:parts={name:z.read(name) for name in z.namelist()}
  parts,font_info=clean_source_parts(parts,override)
  folder=n.STORE/override['id'];folder.mkdir(parents=True,exist_ok=True)
  fontfolder=folder/'fonts';fontfolder.mkdir(exist_ok=True)
  for family,info in font_info.items():
   if info.get('file') and Path(info['file']).is_file():
    fontdata=Path(info['file']).read_bytes();name=hashlib.sha256(fontdata).hexdigest()+'.ttf'
    target=fontfolder/name
    if not target.is_file():target.write_bytes(fontdata)
    info['metric_file']=override['id']+'/fonts/'+name
    info['file']='fonts/'+name
  # Personal/source identity is not part of the presentation design.
  if 'docProps/core.xml' in parts:
   core=n.xml(parts['docProps/core.xml'])
   for element in core.iter():
    if ET.QName(element).localname in ('creator','lastModifiedBy'):element.text=''
   parts['docProps/core.xml']=n.serialize(core)
  pres=n.xml(parts['ppt/presentation.xml']);size=pres.find('{'+P+'}sldSz');dimensions=[int(size.get('cx')),int(size.get('cy'))]
  prsrels=n.xml(parts['ppt/_rels/presentation.xml.rels']);targets={r.get('Id'):posixpath.normpath('ppt/'+r.get('Target')) for r in prsrels}
  source_names=[targets[e.get('{'+R+'}id')] for e in pres.find('{'+P+'}sldIdLst')]
  excluded=set(override['service_slides']+override['exclude_slides']);working=[];slides=[]
  for number,name in enumerate(source_names,1):
   if number in excluded:continue
   root=n.xml(parts[name]);relname=posixpath.dirname(name)+'/_rels/'+posixpath.basename(name)+'.rels'
   relroot=n.xml(parts[relname]) if relname in parts else []
   rels={r.get('Id'):posixpath.normpath(posixpath.dirname(name)+'/'+r.get('Target')) for r in relroot if r.get('TargetMode')!='External'}
   detail=slide_details(root,number,dimensions,rels,parts,override,font_info)
   if not detail['text_slots'] and not detail['image_slots']:continue
   parts[name]=n.serialize(root);working.append(number)
   detail['clean_slide']=len(working);detail['role']='cover' if number==override['cover_slide'] else 'closing' if number==override['closing_slide'] else 'body'
   slides.append(detail)
  if not any(s['role']=='cover' for s in slides):slides[0]['role']='cover'
  if not any(s['role']=='closing' for s in slides):slides[-1]['role']='closing'
  clean=n.package_slides(zip_bytes(parts),working)
  (folder/'clean.pptx').write_bytes(clean)
  if override['service_slides']:(folder/'service-library.pptx').write_bytes(n.package_slides(original,override['service_slides']))
  descriptor={**override,'source_file':filename,'fingerprint':hashlib.sha256(clean).hexdigest(),'dimensions':dimensions,'working_source_slides':working,'slides':slides,'font_info':font_info}
  (folder/'manifest.json').write_text(json.dumps(descriptor,ensure_ascii=False,indent=2))
  guide=(f'# {override["name"]}\n\nИсходник: `{filename}`. Оригинал не изменён.\n\n'
         f'Рабочие слайды: {", ".join(map(str,working))}. Служебные: {", ".join(map(str,override["service_slides"])) or "нет"}.\n\n'
         f'{override["notes"]}\n\n'
         '## Правила подстановки\n\nСохранять существующие формы, координаты, маски, слои, размеры шрифтов и палитру. '
         'Заполнять только slots по id, строго до max_chars; при нехватке места сокращать мысль, подробности — в заметки. '
         'Не копировать образцы имён, дат, чисел и контактов. Изображения только в предусмотренных рамках; каждый промпт объясняет свой слайд. '
         'Не добавлять картинки в текстовые макеты. Смысловую векторную графику сохранять только при совпадении темы. '
         'На 10–30 слайдов повторять подходящие body-макеты с балансом использования и сменой композиции; обложка и выводы закреплены.\n\n'
         '## Экономный контекст LLM\n\nВ API передаётся только compact native_layout текущего слайда (id, роль, лимиты текста, размеры кадров), '
         'утверждённый тезис, список заголовков и до трёх предыдущих визуальных сцен. Полный PPTX, инструкции и библиотеки не передаются.\n\n'
         '## Шрифты\n\nОригинальные встроенные шрифты сохранены. Только гарнитуры без кириллицы заменены ближайшими кириллическими; размеры и начертания сохранены. '
         'Точная карта находится в manifest.json/font_info.\n\n'
         '## Условия исходника\n\n'+'\n'.join(override.get('license_notes',[])))
  (folder/'GUIDE.md').write_text(guide)
  # Instructive context is kept inside the system, not in customer slide lists.
  (folder/'llm-guide.txt').write_text('Заполни только существующие блоки по теме слайда. Сохрани композицию. max_chars — жёсткий предел. Картинки только по image_slots; разные смысловые сцены. Подробности в notes. Не выдумывай данные. Не копируй образцы и контакты. '+override['notes'][:240])
  colors=override.get('colors',[])[:3]
  catalog.append({'id':override['id'],'name':override['name'],'description':override['notes'].split('. ')[0][:160],
                  'tags':['PPTX-шаблон',str(len(working))+' макетов'],'colors':colors,'preview_count':len(working),'preview_format':'png',
                  'preview_width':round(dimensions[0]/9525),'preview_height':round(dimensions[1]/9525)})
  print(override['id'],len(working),'working,',sum(len(s['image_slots']) for s in slides),'imageframes')
 n.CATALOG.write_text(json.dumps(catalog,ensure_ascii=False,indent=2))
 public=ROOT/'public/presentation-templates';public.mkdir(exist_ok=True)
 auto={'id':'auto','name':'Без шаблона','description':'Свободная композиция с крупной типографикой, карточками и изображениями по смыслу.','tags':['Автоматическое оформление'],'colors':['F4EEE4','242720','A84C36'],'preview_count':5,'preview_format':'svg'}
 for page in range(1,6):
  src=public/f'editorial-{page}.svg'
  if src.exists():(public/f'auto-{page}.svg').write_bytes(src.read_bytes())
 (public/'catalog.json').write_text(json.dumps([auto]+catalog,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
