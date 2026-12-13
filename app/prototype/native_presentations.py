"""Native OOXML templates: duplicate existing slides and replace only mapped slots.

The original slide/master/theme/media/font parts are retained. Nothing rebuilds
or flattens the slide design. A separately generated manifest is the contract
between the LLM, exact text frames, image generation, previews and export.
"""
from __future__ import annotations
import copy,hashlib,io,json,math,re,posixpath,subprocess,tempfile,zipfile
from functools import lru_cache
from pathlib import Path
from lxml import etree as ET
from .config import cfg
from .providers import ProviderError

ROOT=Path(__file__).resolve().parents[2]
STORE=ROOT/'presentation-templates'/'processed'
CATALOG=Path(__file__).parent/'assets'/'native-template-catalog.json'
P='http://schemas.openxmlformats.org/presentationml/2006/main'
A='http://schemas.openxmlformats.org/drawingml/2006/main'
R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
REL='http://schemas.openxmlformats.org/package/2006/relationships'
CT='http://schemas.openxmlformats.org/package/2006/content-types'
NS={'p':P,'a':A,'r':R,'rel':REL}
EMU=12700

def xml(data):return ET.fromstring(data,ET.XMLParser(resolve_entities=False,no_network=True))
def serialize(root):return ET.tostring(root,encoding='UTF-8',xml_declaration=True,standalone=True)
def catalog():return json.loads(CATALOG.read_text()) if CATALOG.is_file() else []
def is_native(settings):return any(t['id']==settings.get('presentation_template') for t in catalog())

def manifest(settings):
    value=settings.get('presentation_template')
    if not any(t['id']==value for t in catalog()):raise ValueError('unknown_native_template')
    return json.loads((STORE/value/'manifest.json').read_text())

def _topic_words(settings,plan):
    text=' '.join(s.get('title','')+' '+s.get('subtitle','') for s in (plan or {}).get('slides',[]))
    return (text+' '+settings.get('subject','')).casefold()

def select_layouts(settings,plan=None):
    data=manifest(settings);count=settings['pages'];pool=[s for s in data['slides'] if s['role']=='body']
    if not pool:raise ValueError('native_template_has_no_body')
    cover=next(s for s in data['slides'] if s['role']=='cover')
    closing=next(s for s in data['slides'] if s['role']=='closing')
    selected=[cover];used={s['source_slide']:0 for s in pool}
    for i in range(count-2):
        previous=selected[-1]
        ranked=sorted(pool,key=lambda s:(used[s['source_slide']]*10+
                (100 if s['source_slide']==previous['source_slide'] else 0)+
                (3 if s['signature']==previous['signature'] else 0),
                (s['source_slide']+i*7)%len(data['slides'])))
        choice=ranked[0];selected.append(choice);used[choice['source_slide']]+=1
    selected.append(closing)
    results=[]
    for i,source in enumerate(selected):
        slide=copy.deepcopy(source);slide['template_id']=data['id'];slide['fingerprint']=data['fingerprint']
        slide['slide_index']=i;slide['total']=count
        context=_topic_words(settings,{'slides':[(plan or {}).get('slides',[{}]*count)[i]]} if plan and len(plan.get('slides',[]))==count else plan)
        images=[];reused=[]
        for image in slide['image_slots']:
            keywords=image.get('reuse_keywords',[])
            if keywords and any(word in context and not re.search(r'(?:не|без|исключ\w*)\s+(?:\w+\s+){0,3}'+re.escape(word),context) for word in keywords):reused.append(image['id'])
            else:images.append(image)
        slide['image_slots']=images;slide['reuse_vector_ids']=reused
        results.append(slide)
    return results

def image_tasks(settings,plan=None):
    return [{'key':f'image_{n+1}','slide_index':i,'slot_id':slot['id'],'size':slot['size'],
             'aspect_ratio':slot['aspect_ratio'],'prompt_hint':slot.get('prompt_hint','')}
            for n,(i,slot) in enumerate((i,s) for i,layout in enumerate(select_layouts(settings,plan)) for s in layout['image_slots'])]

def pipeline(plan,settings):
    count=settings['pages'];tasks=image_tasks(settings,plan)
    text_weight=20 if tasks else 75
    return ([(f'slide_{i+1}',f'Текст слайда {i+1}',text_weight/count) for i in range(count)]+
            [(t['key'],f'Изображение {n+1} из {len(tasks)}',55/len(tasks)) for n,t in enumerate(tasks)]+
            [('validation','Проверка слайдов',5),('pptx','Сохранение PowerPoint',10),('pdf','Сохранение PDF',10)])

def _font(font,bold=False):
    from . import presentations as p
    p._fonts()
    return p._font_name(font,bold)

def text_fits(value,slot):
    from reportlab.pdfbase import pdfmetrics
    words=str(value).replace('\r','').split('\n');lines=0
    width=slot['width_pt'];font=slot.get('metric_font') or _font(slot['font'],slot.get('bold',False))
    if font not in pdfmetrics.getRegisteredFontNames() and slot.get('metric_file'):
        from reportlab.pdfbase.ttfonts import TTFont
        path=STORE/slot['metric_file']
        if path.is_file():
            try:pdfmetrics.registerFont(TTFont(font,str(path)))
            except Exception:pass
    if font not in pdfmetrics.getRegisteredFontNames():font=_font(slot['font'],slot.get('bold',False))
    size=slot['size_pt'];available=slot['height_pt']
    # The source typography/leading is retained. The model must shorten content.
    for paragraph in words:
        line='';local=1
        for word in paragraph.split():
            if pdfmetrics.stringWidth(word,font,size)>width*1.02:return False
            trial=(line+' '+word).strip()
            if line and pdfmetrics.stringWidth(trial,font,size)>width:
                local+=1;line=word
            else:line=trial
        lines+=local
    return lines*size*slot.get('line_height',1.14)<=available+size*.22

def prepare_slide_content(result,layout,approved,index,total):
    if not isinstance(result,dict) or not isinstance(result.get('slots'),dict) or not isinstance(result.get('images',{}),dict):
        raise ValueError('native_slide_schema')
    expected={s['id'] for s in layout['text_slots']};expected_images={s['id'] for s in layout['image_slots']}
    if set(result['slots'])!=expected or set(result.get('images',{}))!=expected_images:
        raise ValueError('native_slot_mismatch')
    slots={}
    for slot in layout['text_slots']:
        value=result['slots'][slot['id']]
        if not isinstance(value,str) or not value.strip() or len(value)>slot['max_chars']:
            raise ValueError('native_text_budget')
        if re.search(r'lorem ipsum|reallygreat|slidesgo|slidesmania|add your|your title',value,re.I):
            raise ValueError('native_placeholder_leak')
        if any(ord(c)<32 and c not in '\n\t' for c in value) or not text_fits(value,slot):
            raise ValueError('native_text_overflow')
        slots[slot['id']]=value.strip()
    images={}
    for slot in layout['image_slots']:
        prompt=result['images'][slot['id']]
        if not isinstance(prompt,str) or not 12<=len(prompt)<=900:raise ValueError('native_image_prompt')
        images[slot['id']]=prompt.strip()+' '+slot.get('prompt_hint','')
    if len(set(images.values()))<len(images):raise ValueError('native_duplicate_image_scene')
    notes=result.get('notes','')
    if not isinstance(notes,str) or len(notes)>1200:raise ValueError('native_notes')
    return {'slots':slots,'images':images,'notes':notes,'source_slide':layout['source_slide'],
            'template_id':layout['template_id'],'fingerprint':layout['fingerprint']}

def _find(root,shape_id):
    found=root.xpath('.//p:cNvPr[@id=$id]',namespaces=NS,id=str(shape_id).removeprefix('s'))
    return found[0].getparent().getparent() if found else None

def _replace_text(shape,value):
    body=shape.find(f'{{{P}}}txBody')
    if body is None:return
    originals=body.findall(f'{{{A}}}p')
    exemplar=originals[0] if originals else ET.Element(f'{{{A}}}p')
    style=next(iter(exemplar.xpath('./a:r/a:rPr|./a:fld/a:rPr|./a:endParaRPr',namespaces=NS)),None)
    for old in originals:body.remove(old)
    for line in value.split('\n'):
        paragraph=ET.SubElement(body,f'{{{A}}}p')
        ppr=exemplar.find(f'{{{A}}}pPr')
        if ppr is not None:paragraph.append(copy.deepcopy(ppr))
        run=ET.SubElement(paragraph,f'{{{A}}}r')
        if style is not None:
            rpr=copy.deepcopy(style);rpr.tag=f'{{{A}}}rPr';run.append(rpr)
        text=ET.SubElement(run,f'{{{A}}}t');text.text=line
    # Preserve source bodyPr/paragraph/run typography; no automatic font shrink.

def _relationship_root(data=None):
    return xml(data) if data else ET.Element(f'{{{REL}}}Relationships',nsmap={None:REL})


def prune_parts(parts):
    """Keep the package graph, not unused sample photos, charts and guides."""
    parts=dict(parts)
    for owner,data in list(parts.items()):
        if not owner.endswith('.xml') or owner=='[Content_Types].xml':continue
        relname=posixpath.dirname(owner)+'/_rels/'+posixpath.basename(owner)+'.rels'
        if relname not in parts:continue
        try:
            root=xml(data);relations=xml(parts[relname])
            referenced={v for el in root.iter() for k,v in el.attrib.items() if k.startswith('{'+R+'}')}
            for rel in list(relations):
                if rel.get('Type','').endswith(('/image','/hyperlink')) and rel.get('Id') not in referenced:
                    relations.remove(rel)
            parts[relname]=serialize(relations)
        except ET.XMLSyntaxError:continue
    visited=set();queue=['']
    while queue:
        owner=queue.pop()
        if owner in visited:continue
        visited.add(owner)
        relname='_rels/.rels' if not owner else posixpath.dirname(owner)+'/_rels/'+posixpath.basename(owner)+'.rels'
        if relname not in parts:continue
        visited.add(relname)
        for relation in xml(parts[relname]):
            if relation.get('TargetMode')=='External':continue
            target=relation.get('Target','')
            target=posixpath.normpath(target.lstrip('/') if target.startswith('/') else posixpath.join(posixpath.dirname(owner),target))
            if target in parts:queue.append(target)
    result={name:data for name,data in parts.items() if name in visited or name=='[Content_Types].xml'}
    types=xml(result['[Content_Types].xml'])
    for entry in list(types):
        if entry.get('PartName') and entry.get('PartName').lstrip('/') not in result:types.remove(entry)
    result['[Content_Types].xml']=serialize(types)
    return result

def _notes(parts,number,notes,slide_rels):
    # Fresh notes prevent old source text, personal names and template guides leaking.
    root=ET.Element(f'{{{P}}}notes',nsmap={'p':P,'a':A,'r':R});common=ET.SubElement(root,f'{{{P}}}cSld')
    tree=ET.SubElement(common,f'{{{P}}}spTree')
    tree.append(xml(f'<p:nvGrpSpPr xmlns:p="{P}"><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'.encode()))
    ET.SubElement(tree,f'{{{P}}}grpSpPr')
    shape=ET.SubElement(tree,f'{{{P}}}sp');nv=ET.SubElement(shape,f'{{{P}}}nvSpPr')
    ET.SubElement(nv,f'{{{P}}}cNvPr',id='2',name='Speaker notes');ET.SubElement(nv,f'{{{P}}}cNvSpPr')
    nvpr=ET.SubElement(nv,f'{{{P}}}nvPr');ET.SubElement(nvpr,f'{{{P}}}ph',type='body',idx='1')
    ET.SubElement(shape,f'{{{P}}}spPr');body=ET.SubElement(shape,f'{{{P}}}txBody')
    ET.SubElement(body,f'{{{A}}}bodyPr');ET.SubElement(body,f'{{{A}}}lstStyle')
    paragraph=ET.SubElement(body,f'{{{A}}}p');run=ET.SubElement(paragraph,f'{{{A}}}r');ET.SubElement(run,f'{{{A}}}t').text=notes
    parts[f'ppt/notesSlides/notesSlide{number}.xml']=serialize(root)
    rels=_relationship_root();ET.SubElement(rels,f'{{{REL}}}Relationship',Id='rId1',Type=R+'/slide',Target=f'../slides/slide{number}.xml')
    # Source notes master, if available, is safe after the same cleaning pass.
    if 'ppt/notesMasters/notesMaster1.xml' in parts:ET.SubElement(rels,f'{{{REL}}}Relationship',Id='rId2',Type=R+'/notesMaster',Target='../notesMasters/notesMaster1.xml')
    parts[f'ppt/notesSlides/_rels/notesSlide{number}.xml.rels']=serialize(rels)
    ET.SubElement(slide_rels,f'{{{REL}}}Relationship',Id='nativeNotes',Type=R+'/notesSlide',Target=f'../notesSlides/notesSlide{number}.xml')

def package_slides(source_bytes,sequence,contents=None,images=None,layouts=None):
    """Duplicate selected source parts without reserializing any design objects."""
    with zipfile.ZipFile(io.BytesIO(source_bytes)) as z:original={n:z.read(n) for n in z.namelist()}
    parts=dict(original);pres=xml(parts['ppt/presentation.xml']);rels=xml(parts['ppt/_rels/presentation.xml.rels'])
    ids=pres.find(f'{{{P}}}sldIdLst');old_ids=list(ids)
    targets={r.get('Id'):posixpath.normpath('ppt/'+r.get('Target')) for r in rels if r.get('Type','').endswith('/slide')}
    source_names=[targets[e.get(f'{{{R}}}id')] for e in old_ids]
    for e in list(ids):ids.remove(e)
    for e in list(rels):
        if e.get('Type','').endswith('/slide'):rels.remove(e)
    for key in list(parts):
        if key.startswith(('ppt/slides/','ppt/notesSlides/')):del parts[key]
    types=xml(parts['[Content_Types].xml'])
    for entry in list(types):
        if entry.get('PartName','').startswith(('/ppt/slides/','/ppt/notesSlides/')):types.remove(entry)
    for tag in ('sectionLst','custShowLst'):
        for node in pres.xpath('.//*[local-name()=$tag]',tag=tag):node.getparent().remove(node)
    for position,source_index in enumerate(sequence,1):
        name=source_names[source_index-1];root=xml(original[name])
        for node in root.xpath('.//a:hlinkClick|.//a:hlinkMouseOver',namespaces=NS):node.getparent().remove(node)
        relname=posixpath.dirname(name)+'/_rels/'+posixpath.basename(name)+'.rels'
        slide_rels=_relationship_root(original.get(relname))
        for relation in list(slide_rels):
            if relation.get('Type','').endswith(('/notesSlide','/slide')) or relation.get('TargetMode')=='External':slide_rels.remove(relation)
        if contents is not None:
            layout=layouts[position-1];content=contents[position-1]
            for key,value in content['slots'].items():
                shape=_find(root,key)
                if shape is None:raise ValueError('native_slot_missing_in_source')
                _replace_text(shape,value)
            for slot in layout.get('mirror_slots',[]):
                shape=_find(root,slot['id'])
                if shape is not None:_replace_text(shape,content['slots'][slot['mirror_of']])
            for slot in layout.get('page_slots',[]):
                shape=_find(root,slot['id'])
                if shape is not None:_replace_text(shape,f'{position:02d}')
            for slot in layout['image_slots']:
                data=images[(position-1,slot['id'])];shape=_find(root,slot['id']) if slot['id']!='background' else root.find(f'{{{P}}}cSld/{{{P}}}bg')
                if shape is None:raise ValueError('native_image_frame_missing')
                if slot.get('kind')=='vector':
                    shape=_vector_picture(shape,slot);parent=shape.getparent() if shape.getparent() is not None else None
                blips=shape.xpath('.//a:blip',namespaces=NS)
                if not blips:raise ValueError('native_image_fill_missing')
                from .presentations import _image
                im=_image(data);output=io.BytesIO();im.save(output,'PNG');data=output.getvalue()
                target=f'native-{position}-{slot["id"]}.png';rid=f'nativeImage{slot["id"]}'
                ET.SubElement(slide_rels,f'{{{REL}}}Relationship',Id=rid,Type=R+'/image',Target='../media/'+target)
                parts['ppt/media/'+target]=data
                for blip in blips:
                    blip.set(f'{{{R}}}embed',rid)
                    for ext in list(blip):
                        if ET.QName(ext).localname=='extLst':blip.remove(ext)
                    fill=blip.getparent()
                    for crop in fill.findall(f'{{{A}}}srcRect'):fill.remove(crop)
            _notes(parts,position,content.get('notes',''),slide_rels)
        name=f'ppt/slides/slide{position}.xml';parts[name]=serialize(root)
        parts[f'ppt/slides/_rels/slide{position}.xml.rels']=serialize(slide_rels)
        rid=f'nativeSlide{position}';ET.SubElement(rels,f'{{{REL}}}Relationship',Id=rid,Type=R+'/slide',Target=f'slides/slide{position}.xml')
        ET.SubElement(ids,f'{{{P}}}sldId',id=str(256+position),**{f'{{{R}}}id':rid})
        ET.SubElement(types,f'{{{CT}}}Override',PartName='/'+name,ContentType='application/vnd.openxmlformats-officedocument.presentationml.slide+xml')
        if contents is not None:ET.SubElement(types,f'{{{CT}}}Override',PartName=f'/ppt/notesSlides/notesSlide{position}.xml',ContentType='application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml')
    if not any(e.get('Extension')=='png' for e in types):ET.SubElement(types,f'{{{CT}}}Default',Extension='png',ContentType='image/png')
    parts['ppt/presentation.xml']=serialize(pres);parts['ppt/_rels/presentation.xml.rels']=serialize(rels);parts['[Content_Types].xml']=serialize(types)
    parts=prune_parts(parts)
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for name,data in parts.items():z.writestr(name,data)
    return out.getvalue()

def _vector_picture(shape,slot):
    parent=shape.getparent();index=parent.index(shape)
    # Pure vector illustration groups are replaced at their exact source bounds;
    # neutral geometry and matching semantic vectors never take this path.
    pic=xml(f'<p:pic xmlns:p="{P}" xmlns:a="{A}" xmlns:r="{R}"><p:nvPicPr><p:cNvPr id="{slot["id"].removeprefix("s")}" name="Context illustration"/><p:cNvPicPr/><p:nvPr/></p:nvPicPr><p:blipFill><a:blip/><a:stretch><a:fillRect/></a:stretch></p:blipFill><p:spPr/></p:pic>'.encode())
    xfrm=shape.find(f'{{{P}}}grpSpPr/{{{A}}}xfrm')
    if xfrm is None:xfrm=shape.find(f'{{{P}}}spPr/{{{A}}}xfrm')
    if xfrm is not None:
        transform=copy.deepcopy(xfrm)
        for child in list(transform):
            if ET.QName(child).localname in ('chOff','chExt'):transform.remove(child)
        pic.find(f'{{{P}}}spPr').append(transform)
    geom=ET.SubElement(pic.find(f'{{{P}}}spPr'),f'{{{A}}}prstGeom',prst='rect');ET.SubElement(geom,f'{{{A}}}avLst')
    parent.remove(shape);parent.insert(index,pic);return pic

def build_pptx(doc,content,images):
    data=manifest(doc.settings);source=(STORE/data['id']/'clean.pptx').read_bytes()
    frozen=content.get('layouts') or select_layouts(doc.settings,doc.approved_plan)
    digest=hashlib.sha256(source).hexdigest()
    if any(s['fingerprint']!=digest for s in frozen):raise ProviderError('invalid_document_content',False,diagnostics={'category':'template_changed'})
    for index,(slide,layout) in enumerate(zip(content['slides'],frozen)):
        prepare_slide_content(slide,layout,{},index,len(frozen))
    return package_slides(source,[s['clean_slide'] for s in frozen],content['slides'],images,frozen)

def build_pdf_from_pptx(data):
    executable=cfg.SOFFICE
    if not Path(executable).is_file():
        import shutil
        executable=shutil.which('libreoffice') or shutil.which('soffice')
    if not executable:raise ValueError('presentation_pdf_converter_missing')
    with tempfile.TemporaryDirectory(prefix='gost-native-pptx-') as folder:
        folder=Path(folder);source=folder/'presentation.pptx';source.write_bytes(data)
        command=[str(executable),'-env:UserInstallation='+(folder/'profile').as_uri(),'--headless','--convert-to','pdf','--outdir',str(folder),str(source)]
        result=subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=120)
        target=folder/'presentation.pdf'
        if result.returncode or not target.is_file():raise ValueError('presentation_pdf_conversion_failed')
        return target.read_bytes()

def verify_pptx(data,count):
    from pptx import Presentation
    deck=Presentation(io.BytesIO(data))
    if len(deck.slides)!=count:raise ValueError('native_slide_count_mismatch')
    if not any(slide._element.xpath('.//a:t') for slide in deck.slides):raise ValueError('native_deck_text_missing')
    for slide in deck.slides:
        if not len(slide.shapes):raise ValueError('native_empty_slide')

def verify_pdf(data,count):
    from pypdf import PdfReader
    reader=PdfReader(io.BytesIO(data))
    if len(reader.pages)!=count or not any(p.extract_text().strip() for p in reader.pages):raise ValueError('native_pdf_invalid')
    if any(not p.get_contents() or len(p.get_contents().get_data())<20 for p in reader.pages):raise ValueError('native_pdf_empty_page')
