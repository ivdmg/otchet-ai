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

def _image_budget(settings=None):
    from .config import cfg
    configured=max(0,int(cfg.PRESENTATION_IMAGE_BUDGET))
    limit=(settings or {}).get('image_limit')
    if isinstance(limit,int) and limit>=0:return min(configured,limit)
    return configured

def _apply_image_budget(layouts,budget):
    """Keep the paid-image cost inside the margin target without leaving demo photos.

    One "main" frame per slide is kept first and spread evenly across the deck, so a
    long presentation never looks like images stop halfway. Extra frames are kept in
    reading order until the budget is exhausted. Remaining frames stay in the design
    but receive a neutral palette panel instead of a generated photo.
    """
    frames=sum(len(l['image_slots']) for l in layouts)
    if frames<=budget:
        for layout in layouts:
            for slot in layout['image_slots']:slot['neutral']=False
        return
    if budget<=0:
        for layout in layouts:
            for slot in layout['image_slots']:slot['neutral']=True
        return
    mains=[]
    for index,layout in enumerate(layouts):
        if layout['image_slots']:
            mains.append((index,max(layout['image_slots'],key=lambda s:s['box'][2]*s['box'][3])))
    keep=set()
    if budget and len(mains)>=budget:
        picks={round(j*(len(mains)-1)/max(1,budget-1)) for j in range(budget)}
        for position in sorted(picks):keep.add((mains[position][0],mains[position][1]['id']))
    else:
        for index,slot in mains:keep.add((index,slot['id']))
        extras=sorted(((index,slot) for index,layout in enumerate(layouts) for slot in layout['image_slots']
                       if (index,slot['id']) not in keep),key=lambda item:(item[0],-item[1]['box'][2]*item[1]['box'][3]))
        for index,slot in extras[:budget-len(keep)]:keep.add((index,slot['id']))
    for index,layout in enumerate(layouts):
        for slot in layout['image_slots']:slot['neutral']=(index,slot['id']) not in keep

def _def_size(shape,lvl):
    if shape is None:return None
    values=shape.xpath(f'./p:txBody/a:lstStyle/a:lvl{lvl+1}pPr/a:defRPr/@sz',namespaces=NS)
    return int(values[0])/100 if values else None


def _tx_style_size(root,group,lvl):
    if root is None:return None
    values=root.xpath(f'./p:txStyles/p:{group}Style/a:lvl{lvl+1}pPr/a:defRPr/@sz',namespaces=NS)
    return int(values[0])/100 if values else None


def _placeholder_size(container,kind,idx,lvl):
    if container is None:return None
    for shape in container.iter(f'{{{P}}}sp'):
        placeholder=shape.find(f'{{{P}}}nvSpPr/{{{P}}}nvPr/{{{P}}}ph')
        if placeholder is None:continue
        if (placeholder.get('type') or 'body')!=kind:continue
        if idx is not None and placeholder.get('idx') not in (None,idx):continue
        value=_def_size(shape,lvl)
        if value:return value
    return None


def _style_group(kind):
    return 'title' if kind=='title' else 'other' if kind in ('dt','ftr','sldNum') else 'body'


def _clear_of_rules(box,order,obstacles):
    """Decorative horizontal rules must not strike through copy."""
    x,y,w,h=box
    if not h:return box
    for _, (ox,oy,ow,oh) in obstacles:
        if oh>int(EMU*3) or ow<w*.5:continue
        if oy<=y+int(EMU*2) or oy>=y+h-int(EMU*2):continue
        if x+w<ox or x>ox+ow:continue
        # Rule crosses the block: end the block above it.
        new_bottom=oy-int(EMU*4)
        if new_bottom-y>=h*.35:h=new_bottom-y
    return x,y,w,h


def _clear_of_covers(box,order,obstacles):
    """Shrink a text frame that runs under a picture or shape drawn on top of it.

    Generated photos are opaque, so any copy hidden behind them is simply lost. The
    frame is clipped to the free part of the slide instead.
    """
    x,y,w,h=box
    for other_order,(ox,oy,ow,oh) in obstacles:
        if other_order<=order or ow<=0 or oh<=0:continue
        left=max(x,ox);right=min(x+w,ox+ow);top=max(y,oy);bottom=min(y+h,oy+oh)
        if right-left<=0 or bottom-top<=0:continue
        if (right-left)*(bottom-top)<w*h*.12:continue
        if ox>=x and ox<x+w:
            candidate=ox-x
            if candidate>=w*.35:w=min(w,candidate)
        elif ox+ow<=x+w and ox+ow>x:
            candidate=x+w-(ox+ow)
            if candidate>=w*.35:
                x=ox+ow;w=candidate
    return x,y,w,h


def _clear_of_text(box,shape_id,text_boxes):
    """Keep a text frame inside its own band: never print over another text block."""
    x,y,w,h=box
    if not w or not h:return box
    for other_id,(ox,oy,ow,oh) in text_boxes:
        if other_id==shape_id or not ow or not oh:continue
        if ox+ow<=x+w*.10 or ox>=x+w*.90:continue
        if oy+oh<=y+int(EMU*2) or oy>=y+h-int(EMU*2):continue
        if oy<=y+2:
            new_top=oy+oh+int(EMU*6)
            if y+h-new_top>=h*.4:y,h=new_top,y+h-new_top
        elif oy<y+h:
            new_bottom=oy-int(EMU*6)
            if new_bottom-y>=h*.4:h=new_bottom-y
    return x,y,w,h


def _container_rect(shape_id,order,box,containers):
    """The coloured card a text frame visually sits on, if any."""
    x,y,w,h=box
    if not w or not h:return None
    best=None
    for other_order,other_id,(cx,cy,cw,ch) in containers:
        if other_id==shape_id or not cw or not ch or other_order>order:continue
        ox=min(x+w,cx+cw)-max(x,cx);oy=min(y+h,cy+ch)-max(y,cy)
        if ox<=0 or oy<=0 or ox*oy<w*h*.5:continue
        if cw*ch>=w*h*3:continue
        if best is None or cw*ch<best[2]*best[3]:best=(cx,cy,cw,ch)
    return best


def _clip_to(box,rect):
    """Intersection of a text frame and its card, or None when that is too small."""
    x,y,w,h=box;cx,cy,cw,ch=rect
    left=max(x,cx);top=max(y,cy);right=min(x+w,cx+cw);bottom=min(y+h,cy+ch)
    if right-left<w*0.45 or bottom-top<h*0.45:return None
    return left,top,right-left,bottom-top


def _grow_room(shape_id,box,boxes,slide_h):
    """Free vertical space under a text frame before it reaches another shape.

    A block that receives more text than the demo copy may grow downwards instead of
    losing words, but only into space the design keeps empty.
    """
    x,y,w,h=box
    bottom=y+h
    limit=slide_h if slide_h else bottom+int(EMU*40)
    for other,(ox,oy,ow,oh) in boxes:
        if other==shape_id or oy<y+2:continue
        if ox+ow<=x+2 or ox>=x+w-2:continue
        if oy<limit:limit=oy
    room=max(0,limit-bottom-int(EMU*4))
    return min(room,int(h*2.5),int(EMU*240))


@lru_cache(maxsize=32)
def _slide_font_sizes(template_id,fingerprint):
    """Effective run size per (clean slide, shape id), read from the real slide XML.

    Sizes are usually inherited from the slide layout or master placeholder, not
    stored on the shape. Rendering uses that inherited size, so the fit check and the
    model budget must use exactly the same number.
    """
    sizes={}
    try:
        package=zipfile.ZipFile(STORE/template_id/'clean.pptx')
    except (FileNotFoundError,zipfile.BadZipFile,OSError):
        return sizes
    with package:
        names=set(package.namelist());roots={}
        def root_of(name):
            if name not in roots:
                roots[name]=xml(package.read(name)) if name in names else None
            return roots[name]
        slide_w=slide_h=0
        if 'ppt/presentation.xml' in names:
            size_node=root_of('ppt/presentation.xml').find(f'{{{P}}}sldSz')
            if size_node is not None:
                slide_w=int(size_node.get('cx'));slide_h=int(size_node.get('cy'))
        for name in sorted(names):
            match=re.fullmatch(r'ppt/slides/slide(\d+)\.xml',name)
            if not match:continue
            position=int(match.group(1))
            slide=root_of(name)
            if slide is None:continue
            relname=f'ppt/slides/_rels/slide{position}.xml.rels'
            layout=master=None;layout_root=master_root=None
            if relname in names:
                for relation in xml(package.read(relname)):
                    target=relation.get('Target','')
                    if relation.get('Type','').endswith('/slideLayout'):
                        layout=posixpath.normpath(posixpath.join('ppt/slides',target))
            if layout:
                layout_root=root_of(layout)
                layout_rels=posixpath.join(posixpath.dirname(layout),'_rels',posixpath.basename(layout)+'.rels')
                if layout_rels in names:
                    for relation in xml(package.read(layout_rels)):
                        if relation.get('Type','').endswith('/slideMaster'):
                            master=posixpath.normpath(posixpath.join(posixpath.dirname(layout),relation.get('Target','')))
                master_root=root_of(master) if master else None
            else:
                layout_root=master_root=None
            boxes=[];containers=[];orders={};obstacles=[];text_boxes=[]
            order=0
            for element in slide.iter():
                tag=ET.QName(element).localname
                if tag not in ('sp','pic','graphicFrame','cxnSp'):continue
                order+=1
                holder=element.find(f'{{{P}}}nvSpPr/{{{P}}}cNvPr')
                if holder is None:holder=element.find(f'{{{P}}}nvPicPr/{{{P}}}cNvPr')
                if holder is None:
                    holder=element.find(f'{{{P}}}nvCxnSpPr/{{{P}}}cNvPr')
                    if holder is None:holder=element.find(f'{{{P}}}nvGraphicFramePr/{{{P}}}cNvPr')
                try:box=_abs_box(element)
                except Exception:continue
                if holder is not None:
                    boxes.append((str(holder.get('id')),box));orders[str(holder.get('id'))]=order
                obstacles.append((order,box))
                if tag=='sp' and element.find(f'{{{P}}}txBody') is not None and holder is not None:
                    text_boxes.append((str(holder.get('id')),box))
                filled=element.find(f'{{{P}}}spPr/{{{A}}}solidFill')
                outlined=element.find(f'{{{P}}}spPr/{{{A}}}ln')
                has_text=any((node.text or '').strip() for node in element.iter(f'{{{A}}}t'))
                if (filled is not None or outlined is not None) and tag=='sp' and not has_text and holder is not None:
                    containers.append((order,str(holder.get('id')),box))
            if layout_root is not None:
                # Rules and frames live in the slide layout; copy still must not cross them.
                for element in layout_root.iter():
                    if ET.QName(element).localname not in ('sp','pic','cxnSp'):continue
                    if element.find(f'{{{P}}}nvSpPr/{{{P}}}nvPr/{{{P}}}ph') is not None:continue
                    try:box=_abs_box(element)
                    except Exception:continue
                    if box[2]:
                        obstacles.append((0,box));boxes.append((f'layout-{len(boxes)}',box))
            for shape in slide.iter(f'{{{P}}}sp'):
                holder=shape.find(f'{{{P}}}nvSpPr/{{{P}}}cNvPr')
                if holder is None:continue
                paragraph=shape.find(f'{{{P}}}txBody/{{{A}}}p/{{{A}}}pPr')
                lvl=int(paragraph.get('lvl',0)) if paragraph is not None and paragraph.get('lvl') else 0
                value=None
                for run in shape.iter(f'{{{A}}}rPr'):
                    if run.get('sz'):value=int(run.get('sz'))/100;break
                if value is None:
                    for element in shape.iter():
                        if ET.QName(element).localname in ('defRPr','endParaRPr') and element.get('sz'):
                            value=int(element.get('sz'))/100;break
                placeholder=shape.find(f'{{{P}}}nvSpPr/{{{P}}}nvPr/{{{P}}}ph')
                if value is None and placeholder is not None:
                    kind=placeholder.get('type') or 'body';idx=placeholder.get('idx')
                    value=_placeholder_size(layout_root,kind,idx,lvl) or _tx_style_size(layout_root,_style_group(kind),lvl)
                    if value is None:
                        value=_placeholder_size(master_root,kind,idx,lvl) or _tx_style_size(master_root,_style_group(kind),lvl)
                autofit=shape.find(f'{{{P}}}txBody/{{{A}}}bodyPr/{{{A}}}normAutofit')
                if value and autofit is not None and autofit.get('fontScale'):
                    try:value=value*int(autofit.get('fontScale'))/100000
                    except ValueError:pass
                x,y,w,h=_abs_box(shape);left,top,right,bottom=_insets(shape)
                own_order=orders.get(str(holder.get('id')),0)
                card=_container_rect(str(holder.get('id')),own_order,(x,y,w,h),containers)
                anchor='';single=False
                if card:
                    ox=min(x+w,card[0]+card[2])-max(x,card[0]);oy=min(y+h,card[1]+card[3])-max(y,card[1])
                    inside=(ox>0 and oy>0 and ox*oy>=w*h*.9)
                    clipped=_clip_to((x,y,w,h),card)
                    if inside:
                        # Centred like the demo caption, but the frame keeps its own size:
                        # several text blocks can share one card (title + paragraph).
                        anchor='ctr'
                        if card[3]/EMU<110:single=True
                    if clipped:x,y,w,h=clipped
                x,y,w,h=_clear_of_covers((x,y,w,h),own_order,obstacles)
                x,y,w,h=_clear_of_rules((x,y,w,h),own_order,obstacles)
                cleared=_clear_of_text((x,y,w,h),str(holder.get('id')),text_boxes)
                hide=False
                if cleared is None:hide=True
                else:x,y,w,h=cleared
                room=_grow_room(str(holder.get('id')),(x,y,w,h),boxes,slide_h)
                if card:room=0
                grow=room/EMU if shape.find(f'{{{P}}}spPr/{{{A}}}xfrm') is not None else 0
                if slide_w and slide_h:
                    # Text that runs off the slide is clipped by the renderer: only the
                    # visible part of the frame may be used for wrapping.
                    visible_w=max(1,min(x+w,slide_w)-max(x,0))
                    visible_h=max(1,min(y+h,slide_h)-max(y,0))
                    w=min(w,visible_w+left+right);h=min(h,visible_h+top+bottom)
                sizes[(position,holder.get('id'))]={'size':value,
                    'w':max(1,(w-left-right)/EMU),'h':max(1,(h-top-bottom)/EMU),
                    'pad':(top+bottom)/EMU,'line':_line_factor(shape),
                    'grow':grow,'hide':hide,'anchor':anchor,'single':single}
    return sizes


def _abs_ratio(box):
    return box[2]/box[3] if box[3] else 1.0


def _decorations(template_id,fingerprint):
    """Shapes that only make sense as pointers in the demo layout.

    Leader lines, arrow connectors and tiny dots exist to point at parts of the
    template's demo photo. With generated images they point at nothing, so the deck
    drops them and keeps a plain caption instead.
    """
    found={}
    try:
        package=zipfile.ZipFile(STORE/template_id/'clean.pptx')
    except (FileNotFoundError,zipfile.BadZipFile,OSError):
        return found
    with package:
        for name in package.namelist():
            match=re.fullmatch(r'ppt/slides/slide(\d+)\.xml',name)
            if not match:continue
            position=int(match.group(1));root=xml(package.read(name));ids=[]
            for connector in root.iter(f'{{{P}}}cxnSp'):
                holder=connector.find(f'{{{P}}}nvCxnSpPr/{{{P}}}cNvPr')
                if holder is not None and holder.get('id'):ids.append(holder.get('id'))
            for picture in root.iter(f'{{{P}}}pic'):
                holder=picture.find(f'{{{P}}}nvPicPr/{{{P}}}cNvPr')
                if holder is None or not holder.get('id'):continue
                box=_abs_box(picture);ratio=_abs_ratio(box)
                thin=min(box[2],box[3])/EMU<20 and (ratio>=5 or ratio<=1/5)
                dot=max(box[2],box[3])/EMU<26
                if thin or dot:ids.append(holder.get('id'))
            if ids:found[position]=ids
    return found


def select_layouts(settings,plan=None):
    data=manifest(settings);count=settings['pages'];pool=[s for s in data['slides'] if s['role']=='body']
    # Callout collages (many small pictures linked by leader lines to one photo) cannot
    # be filled with generated photos: the arrows would point at nothing.
    def collages(s):
        tiers=len([i for i in s['image_slots'] if not i.get('neutral')])
        labels=len([t for t in s['text_slots'] if t['kind']=='label'])
        if tiers>=3 and labels>=3:return True
        # Captions printed on top of a photo were meant to sit beside arrows.
        covered=0
        for text in s['text_slots']:
            if text['kind'] not in ('label','body') or not text.get('box'):continue
            tx,ty,tw,th=text['box']
            for image in s['image_slots']:
                box=image.get('box')
                if not box:continue
                ix,iy,iw,ih=box
                ox=min(tx+tw,ix+iw)-max(tx,ix);oy=min(ty+th,iy+ih)-max(ty,iy)
                if ox>0 and oy>0 and ox*oy>=tw*th*.35:covered+=1;break
        return covered>=2
    filtered=[s for s in pool if not collages(s)]
    if filtered:pool=filtered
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
        sizes=_slide_font_sizes(data['id'],data['fingerprint'])
        decorations=_decorations(data['id'],data['fingerprint']).get(slide.get('clean_slide'),[])
        # One meaningful photo per slide (two only when the layout really pairs them);
        # extra frames would be filler pictures the user never asked for.
        paid=[s for s in slide['image_slots'] if not s.get('neutral')]
        neutral=[s for s in slide['image_slots'] if s.get('neutral')]
        paid.sort(key=lambda s:-(s.get('box') or [0,0,1,1])[2]*(s.get('box') or [0,0,1,1])[3])
        kept=paid[:2]
        dropped=[s['id'] for s in paid if s not in kept]
        slide['image_slots']=neutral+kept
        slide['removals']=[str(i) for i in decorations if str(i) not in {s['id'].removeprefix('s') for s in slide['image_slots']}]+dropped
        keep_text=[];blanks=[]
        for slot in slide['text_slots']:
            measured=sizes.get((slide['clean_slide'],slot['id'].removeprefix('s')))
            if measured and measured.get('hide') and slot['kind']=='label':
                blanks.append(slot['id']);continue
            keep_text.append(slot)
            if measured:
                if measured.get('size'):slot['size_pt']=measured['size']
                slot['area_w_pt']=measured['w'];slot['area_h_pt']=measured['h']
                slot['pad_pt']=measured.get('pad',0);slot['line_height']=measured['line']
                slot['grow_pt']=measured.get('grow',0)
            budget=text_budget(slot)
            if slot['kind'] in ('body','heading'):budget=int(budget*1.12)
            slot['prompt_max_chars']=max(1,min(slot['max_chars'],budget))
            slot['single_line']=bool(measured.get('single')) if measured else False
            slot['anchor']=measured.get('anchor','') if measured else ''
            slot['text_hint']=_slot_hint(slot)
        deduped=[];dropped=set()
        for slot in keep_text:
            sample=' '.join(str(slot.get('sample','')).casefold().split())
            for other in keep_text:
                if other is slot or other['id'] in dropped:continue
                if ' '.join(str(other.get('sample','')).casefold().split())!=sample or not sample:continue
                ax,ay,aw,ah=slot.get('box') or [0,0,0,0];bx,by,bw,bh=other.get('box') or [0,0,0,0]
                ox=min(ax+aw,bx+bw)-max(ax,bx);oy=min(ay+ah,by+bh)-max(ay,by)
                if ox<=0 or oy<=0 or ox*oy<min(aw*ah,bw*bh)*.4:continue
                # Keep the display copy of a repeated line, drop the small ghost one.
                loser=slot if slot['size_pt']<other['size_pt'] else other
                dropped.add(loser['id'])
        for slot in keep_text:
            if slot['id'] in dropped:blanks.append(slot['id'])
            else:deduped.append(slot)
        keep_text=deduped
        slide['text_slots']=keep_text;slide['blanks']=blanks
        images=[];reused=[]
        for image in slide['image_slots']:
            keywords=image.get('reuse_keywords',[])
            if keywords and any(word in context and not re.search(r'(?:не|без|исключ\w*)\s+(?:\w+\s+){0,3}'+re.escape(word),context) for word in keywords):reused.append(image['id'])
            else:images.append(image)
        slide['image_slots']=images;slide['reuse_vector_ids']=reused
        slide['palette']=[str(color) for color in data.get('colors',[])[:3]]
        results.append(slide)
    _apply_image_budget(results,_image_budget(settings))
    return results

def image_tasks(settings,plan=None):
    return [{'key':f'image_{n+1}','slide_index':i,'slot_id':slot['id'],'size':slot['size'],
             'aspect_ratio':slot['aspect_ratio'],'prompt_hint':slot.get('prompt_hint','')}
            for n,(i,slot) in enumerate((i,s) for i,layout in enumerate(select_layouts(settings,plan))
                                        for s in layout['image_slots'] if not s.get('neutral'))]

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

def _metric_font(slot):
    """Resolve the measuring font once for both the budget and the overflow check."""
    from reportlab.pdfbase import pdfmetrics
    font=slot.get('metric_font') or _font(slot['font'],slot.get('bold',False))
    if font not in pdfmetrics.getRegisteredFontNames() and slot.get('metric_file'):
        from reportlab.pdfbase.ttfonts import TTFont
        path=STORE/slot['metric_file']
        if path.is_file():
            try:pdfmetrics.registerFont(TTFont(font,str(path)))
            except Exception:pass
    if font not in pdfmetrics.getRegisteredFontNames():font=_font(slot['font'],slot.get('bold',False))
    return font


def _slot_hint(slot):
    limit=slot.get('prompt_max_chars',slot['max_chars'])
    if slot['kind'] in ('number','metric') or limit<=3:return 'число, только цифры'
    if limit<=6:return 'одно короткое слово или число'
    if limit<=12:return 'очень короткая подпись'
    if slot['kind'] in ('title','heading'):return 'заголовок'
    if limit>=50:return 'текст блока: 2–3 законченных предложения по теме слайда'
    return 'текст блока: одно законченное предложение'


def fit_text(value,slot):
    """Shorten copy to the physical frame instead of failing the whole deck.

    The model is told the exact budget, but a single oversized word must never turn a
    paid order into an error. Word dropping first, then a character prefix.
    """
    original=' '.join(str(value).replace('\r','').split())
    limit=slot['max_chars']
    def ok(text):
        return bool(text and text.strip()) and len(text)<=limit and text_fits(text,slot)
    if ok(original):return original
    words=original.split()
    for count in range(len(words)-1,0,-1):
        trial=' '.join(words[:count])
        if ok(trial):return trial
    digits=re.search(r'\d+',original)
    if digits:
        trial=digits.group(0)[:limit]
        if ok(trial):return trial
    upper=min(len(original),limit)
    for cut in range(upper,0,-1):
        trial=original[:cut].rstrip(' ,.;:—–-')
        if not trial:continue
        if ok(trial):return trial
        if cut<len(original) and len(trial)<limit and ok(trial+'…'):return trial+'…'
    return ''


def _line_factor_for(slot):
    """Leading that renderers actually use (XML value is often optimistic)."""
    return max(slot.get('line_height',1.0) or 1.0,1.4)


def text_budget(slot):
    """Characters the model can safely use in this exact frame.

    Word wrapping wastes part of every line, so the manifest's optimistic limit is
    tightened with the real embedded font metrics before it reaches the prompt.
    """
    from reportlab.pdfbase import pdfmetrics
    font=_metric_font(slot);size=slot['size_pt']
    width=slot.get('area_w_pt') or slot['width_pt']
    height=slot.get('area_h_pt') or slot['height_pt']
    unit=pdfmetrics.stringWidth('н',font,size) or size*.55
    per_line=max(1,int(width/unit))
    lines=max(1,int((height+size*.22)/(size*_line_factor_for(slot))))
    return max(1,min(int(slot['max_chars']),int(per_line*lines*.92)))


def _word_pieces(word,font,size,width):
    """PowerPoint breaks an over-long word at character boundaries, not by rejecting it."""
    from reportlab.pdfbase import pdfmetrics
    pieces=[];part=''
    for char in word:
        if part and pdfmetrics.stringWidth(part+char,font,size)>width:
            pieces.append(part);part=char
        else:part+=char
    if part:pieces.append(part)
    return pieces


def _scene_words(text):
    stop={'photo','photograph','image','scene','composition','frame','background','palette','no','letters',
          'text','watermark','logo','style','isolated','subject','plain','uniform','edges','essential','keep',
          'wide','close','view','shot','illustration','realistic','editorial','natural','light','contextual',
          'explaining','slide','compose','matching','template','away','composed','shown','mood','tone',
          'place','main','center','original','shaped','mask','clear','standalone','repeated','cover','flat',
          'vector','source','showing','concept','this','with','from','near','for','the','and'}
    return {word for word in re.findall(r'[a-zа-яё]{4,}',str(text).casefold()) if word not in stop}


def scene_conflict(prompt,previous,limit=0.8):
    """Near-identical scene descriptions across the deck ('ten solar panels').

    Containment (not plain Jaccard) is used: a replaced verb or an added adjective
    must not hide the fact that the same object is reused on every slide.
    """
    current=_scene_words(prompt)
    if len(current)<3:return False
    for other in previous or []:
        words=_scene_words(other)
        if len(words)<3:continue
        overlap=len(current&words)
        if overlap>=3 and overlap/min(len(current),len(words))>=limit:return True
    return False


def text_fits(value,slot):
    from reportlab.pdfbase import pdfmetrics
    paragraphs=str(value).replace('\r','').split('\n');lines=0
    width=slot.get('area_w_pt') or slot['width_pt'];font=_metric_font(slot)
    size=slot['size_pt'];available=slot.get('area_h_pt') or slot['height_pt']
    # The source typography/leading is retained. The model must shorten content.
    for paragraph in paragraphs:
        line='';local=1
        for word in paragraph.split():
            for piece in _word_pieces(word,font,size,width):
                trial=(line+' '+piece).strip()
                if line and pdfmetrics.stringWidth(trial,font,size)>width:
                    local+=1;line=piece
                else:line=trial
        lines+=local
    # Single-line frames are drawn tight around display type: the glyph box is allowed
    # to exceed the frame, only the width matters. Multi-line blocks must fit.
    if lines<=1:return True
    return lines*size*_line_factor_for(slot)<=available+size*.22

def prepare_slide_content(result,layout,approved,index,total):
    if not isinstance(result,dict) or not isinstance(result.get('slots'),dict) or not isinstance(result.get('images',{}),dict):
        raise ValueError('native_slide_schema')
    expected={s['id'] for s in layout['text_slots']}
    expected_images={s['id'] for s in layout['image_slots'] if not s.get('neutral')}
    if set(result['slots'])!=expected or set(result.get('images',{}))!=expected_images:
        raise ValueError('native_slot_mismatch')
    slots={};typography={};shortened=[];cuts=[];seen_headings=set()
    for slot in layout['text_slots']:
        value=result['slots'][slot['id']]
        if not isinstance(value,str) or not value.strip():
            # A model may leave a decorative or very narrow slot empty. The design and the
            # rest of the slide must survive: fall back to one word of the slide title.
            fallback=(approved or {}).get('title') or (approved or {}).get('subtitle') or ''
            words=str(fallback).split()
            limit=slot.get('max_chars') or 0
            value=(words[0] if words else '')[:limit].rstrip(' ,.;:—–-') if limit else (words[0] if words else '')
            if not value:
                slots[slot['id']]=''
                typography[slot['id']]={'lines':[''],'size':slot['size_pt'],'cut':''}
                continue
        if re.search(r'lorem ipsum|reallygreat|slidesgo|slidesmania|add your|your title',value,re.I):
            raise ValueError('native_placeholder_leak')
        if any(ord(c)<32 and c not in '\n\t' for c in value):
            raise ValueError('native_text_overflow')
        plan=plan_typography(value,slot)
        if not plan['lines'] or not ''.join(plan['lines']).strip():
            raise ValueError('native_text_overflow')
        # The same heading twice on one slide reads as a broken template.
        key=' '.join(plan['lines']).casefold().strip()
        if slot['kind'] in ('title','label') and key in seen_headings:
            slots[slot['id']]=''
            typography[slot['id']]={'lines':[''],'size':plan['size'],'cut':'','grow':0.0}
            continue
        if slot['kind'] in ('title','label'):seen_headings.add(key)
        if plan['cut']:cuts.append(plan['cut'])
        if plan['size']<slot['size_pt']-1e-6:shortened.append(slot['id'])
        slots[slot['id']]=' '.join(plan['lines'])
        typography[slot['id']]=plan
    images={}
    palette=' '.join('#'+str(color).lstrip('#') for color in layout.get('palette',[])[:3])
    for slot in layout['image_slots']:
        if slot.get('neutral'):continue
        prompt=result['images'][slot['id']]
        if not isinstance(prompt,str) or not 12<=len(prompt)<=900:raise ValueError('native_image_prompt')
        hint=slot.get('prompt_hint','')
        if palette:hint=f'{hint} Palette: {palette}.'
        images[slot['id']]=(prompt.strip()+' '+hint)[:1600]
    if len(set(images.values()))<len(images):raise ValueError('native_duplicate_image_scene')
    notes=result.get('notes','')
    if not isinstance(notes,str) or len(notes)>1200:raise ValueError('native_notes')
    if cuts:
        # Nothing is lost: text that could not fit the frame goes to the speaker notes.
        notes=('Продолжение: '+' '.join(cuts)+'\n\n'+notes).strip()[:1200]
    return {'slots':slots,'images':images,'notes':notes,'shortened':shortened,
            'typography':typography,'source_slide':layout['source_slide'],
            'template_id':layout['template_id'],'fingerprint':layout['fingerprint']}

def _find(root,shape_id):
    found=root.xpath('.//p:cNvPr[@id=$id]',namespaces=NS,id=str(shape_id).removeprefix('s'))
    return found[0].getparent().getparent() if found else None

def _abs_box(shape):
    """Absolute (x,y,w,h) in EMU: compose group transforms from the inside out."""
    tag=ET.QName(shape).localname
    xfrm=shape.find(f'{{{P}}}spPr/{{{A}}}xfrm')
    if xfrm is None:return 0,0,0,0
    off=xfrm.find(f'{{{A}}}off');ext=xfrm.find(f'{{{A}}}ext')
    if None in (off,ext):return 0,0,0,0
    x,y,w,h=int(off.get('x')),int(off.get('y')),int(ext.get('cx')),int(ext.get('cy'))
    node=shape.getparent()
    while node is not None:
        if ET.QName(node).localname=='grpSp':
            transform=node.find(f'{{{P}}}grpSpPr/{{{A}}}xfrm')
            if transform is not None:
                goff=transform.find(f'{{{A}}}off');gext=transform.find(f'{{{A}}}ext')
                chOff=transform.find(f'{{{A}}}chOff');chExt=transform.find(f'{{{A}}}chExt')
                if None not in (goff,gext,chOff,chExt):
                    cx,cy=max(1,int(chExt.get('cx'))),max(1,int(chExt.get('cy')))
                    sx=int(gext.get('cx'))/cx;sy=int(gext.get('cy'))/cy
                    x=int(goff.get('x'))+(x-int(chOff.get('x')))*sx
                    y=int(goff.get('y'))+(y-int(chOff.get('y')))*sy
                    w*=sx;h*=sy
        node=node.getparent()
    return x,y,w,h


def _insets(shape):
    body=shape.find(f'{{{P}}}txBody/{{{A}}}bodyPr')
    if body is None:return 91440,45720,91440,45720
    def value(name,default):
        raw=body.get(name)
        try:return int(raw) if raw is not None else default
        except ValueError:return default
    return value('lIns',91440),value('tIns',45720),value('rIns',91440),value('bIns',45720)


def _line_factor(shape):
    spacing=shape.find(f'{{{P}}}txBody/{{{A}}}p/{{{A}}}pPr/{{{A}}}lnSpc/{{{A}}}spcPct')
    if spacing is not None and spacing.get('val'):
        try:return max(0.85,min(2.0,int(spacing.get('val'))/100000))
        except ValueError:pass
    # PowerPoint's default is single spacing; 1.18 was pushing display type to shrink.
    return 1.0


def slot_area(shape,slot):
    """Text area in points and the real typography of the frame."""
    x,y,w,h=_abs_box(shape)
    left,top,right,bottom=_insets(shape)
    slot['area_w_pt']=max(1,(w-left-right)/EMU)
    slot['area_h_pt']=max(1,(h-top-bottom)/EMU)
    slot['pad_pt']=(top+bottom)/EMU
    slot['line_height']=_line_factor(shape)
    return slot


def _measure(text,font,size):
    from reportlab.pdfbase import pdfmetrics
    return pdfmetrics.stringWidth(text,font,size)


def _break_long(word,font,size,width):
    from reportlab.pdfbase import pdfmetrics
    pieces=[];part=''
    for char in word:
        candidate=part+char
        if part and pdfmetrics.stringWidth(candidate+'-',font,size)>width:
            pieces.append(part+'-');part=char
        else:part=candidate
    if part:pieces.append(part)
    return pieces


def wrap_paragraph(text,font,size,width,break_long=True):
    """Greedy wrap with PowerPoint-like behaviour and orphan control."""
    words=text.split()
    if not words:return ['']
    lines=[];current=''
    for word in words:
        too_wide=_measure(word,font,size)>width
        pieces=_break_long(word,font,size,width) if too_wide and break_long else [word]
        for index,piece in enumerate(pieces):
            if index==0:
                trial=(current+' '+piece).strip()
                if current and _measure(trial,font,size)>width:
                    lines.append(current);current=piece
                else:current=trial
            else:
                # Continuation of a hyphenated word: never add a space.
                trial=current+piece
                if current and _measure(trial,font,size)>width:
                    lines.append(current);current=piece
                else:current=trial
    if current:lines.append(current)
    # A last line of one or two short characters reads as a typo; pull a word down.
    if len(lines)>1 and len(lines[-1].strip())<=2:
        parts=lines[-2].split()
        if len(parts)>1:
            candidate=parts[-1]+' '+lines[-1]
            if _measure(candidate,font,size)<=width:
                lines[-2]=' '.join(parts[:-1]);lines[-1]=candidate
    return lines


SENTENCE=re.compile(r'(?<=[.!?…])\s+')


def _shrink_floor(slot):
    """Smallest size that still reads; below 7 pt text is unreadable on a slide."""
    design=slot['size_pt']
    if slot['kind'] in ('number','metric'):return max(5.0,min(design,design*.35))
    if design<=14:return max(6.0,design*.65)
    return max(7.5,min(design,design*.30))


def plan_typography(value,slot):
    """Explicit lines and font size that fit the frame. Never truncates.

    The frame keeps its design geometry: a block that receives more text shrinks the
    type instead of growing over a neighbouring shape. Hyphenation is a last resort
    at the smallest allowed size, so titles never break into "Архитекту-ра".
    """
    font=_metric_font(slot)
    width=max(1.0,(slot.get('area_w_pt') or slot['width_pt'])*.92)
    height=slot.get('area_h_pt') or slot['height_pt']
    grow=max(0.0,float(slot.get('grow_pt') or 0))
    # Renderers use a little more leading than the XML states: keep a safety margin.
    factor=max(slot.get('line_height',1.0) or 1.0,1.4)
    text=' '.join(str(value).replace('\r','').split())
    if not text:return {'lines':[''],'size':slot['size_pt'],'cut':'','grow':0.0}
    if slot['kind'] in ('number','metric'):
        text=text.split()[0] if text.split() else text
    design=slot['size_pt'];floor=_shrink_floor(slot)
    def attempt(size,break_long):
        lines=wrap_paragraph(text,font,size,width,break_long)
        tall=len(lines)*size*factor
        widest=max((_measure(word,font,size) for word in text.split()),default=0)
        # One-line frames in these templates are drawn tight around big type: the
        # glyph box may exceed the frame without touching anything.
        slack=size*.75 if len(lines)<=1 else size*.04
        fits=tall<=height+grow+slack and widest<=width*0.985
        if len(lines)<=1 and size*1.15>height+grow:
            # Display type in a tight frame still has to keep its descenders inside.
            fits=False
        if slot.get('single_line') and len(lines)>1:fits=False
        return lines,tall,fits
    size=design
    lines,tall,ok=attempt(size,False)
    for _ in range(120):
        if ok or size<=floor+1e-6:break
        nxt=max(floor,round(size*.96,2))
        if nxt>=size-1e-6:nxt=floor
        size=nxt
        lines,tall,ok=attempt(size,False)
    if not ok:
        # Impossible word: shrink below the usual minimum rather than split it.
        hard=6.0
        while not ok and size>hard+1e-6:
            size=round(max(hard,size*.94),2)
            lines,tall,ok=attempt(size,False)
        if not ok:
            lines,tall,ok=attempt(size,True)
    extra=max(0.0,round(tall-height,2))
    return {'lines':lines,'size':round(size,2),'cut':'','grow':min(extra,grow),
            'anchor':slot.get('anchor','')}


def apply_typography(shape,plan):
    """Write planned lines with an explicit size and a fixed (no-autofit) frame."""
    body=shape.find(f'{{{P}}}txBody')
    if body is None:return
    # Grow into free space instead of dropping words when the block needs more room.
    extra=float(plan.get('grow') or 0)
    if extra>0.5:
        xfrm=shape.find(f'{{{P}}}spPr/{{{A}}}xfrm')
        if xfrm is None:xfrm=shape.find(f'{{{P}}}grpSpPr/{{{A}}}xfrm')
        ext=xfrm.find(f'{{{A}}}ext') if xfrm is not None else None
        if ext is not None:
            ext.set('cy',str(int(ext.get('cy',0))+int(extra*EMU)))
    bodyPr=body.find(f'{{{A}}}bodyPr')
    if bodyPr is not None:
        for child in list(bodyPr):
            if ET.QName(child).localname in ('spAutoFit','normAutofit'):bodyPr.remove(child)
        if bodyPr.find(f'{{{A}}}noAutofit') is None:ET.SubElement(bodyPr,f'{{{A}}}noAutofit')
        bodyPr.set('wrap','square')
        if plan.get('anchor'):bodyPr.set('anchor',plan['anchor'])
    originals=body.findall(f'{{{A}}}p')
    style=next(iter(originals[0].xpath('./a:r/a:rPr|./a:fld/a:rPr|./a:endParaRPr',namespaces=NS)),None) if originals else None
    ppr=originals[0].find(f'{{{A}}}pPr') if originals else None
    for old in originals:body.remove(old)
    paragraph=ET.SubElement(body,f'{{{A}}}p')
    if ppr is not None:
        ppr=copy.deepcopy(ppr)
        for tag in ('spcBef','spcAft'):
            node=ppr.find(f'{{{A}}}{tag}')
            if node is not None:ppr.remove(node)
        ln=ppr.find(f'{{{A}}}lnSpc')
        if ln is not None:ppr.remove(ln)
        paragraph.append(ppr)
    size=str(int(round(plan['size']*100)))
    for index,line in enumerate(plan['lines']):
        if index:ET.SubElement(paragraph,f'{{{A}}}br')
        run=ET.SubElement(paragraph,f'{{{A}}}r')
        if style is not None:
            rpr=copy.deepcopy(style);rpr.tag=f'{{{A}}}rPr'
        else:rpr=ET.Element(f'{{{A}}}rPr')
        rpr.set('sz',size)
        run.append(rpr)
        ET.SubElement(run,f'{{{A}}}t').text=line


def strip_icons(root,keep=()):
    """Icons from the source design (social marks, tiny glyphs) are not content."""
    removed=0
    keep={str(value).removeprefix('s') for value in keep}
    for node in list(root.iter(f'{{{P}}}sp'))+list(root.iter(f'{{{P}}}grpSp')):
        if node.getparent() is None:continue
        holder=node.find(f'{{{P}}}nvSpPr/{{{P}}}cNvPr')
        if holder is None:holder=node.find(f'{{{P}}}nvGrpSpPr/{{{P}}}cNvPr')
        if holder is not None and str(holder.get('id')) in keep:continue
        if [t for t in node.iter(f'{{{A}}}t') if (t.text or '').strip()]:continue
        if node.xpath('.//a:blip',namespaces=NS):continue
        if not node.xpath('.//a:custGeom',namespaces=NS):continue
        try:x,y,w,h=_abs_box(node)
        except Exception:continue
        if max(w,h)/EMU>70:continue
        node.getparent().remove(node);removed+=1
    return removed


def _blank_text(shape):
    """Remove copy from a frame that cannot be placed without covering a neighbour."""
    body=shape.find(f'{{{P}}}txBody')
    if body is None:return
    paragraphs=body.findall(f'{{{A}}}p')
    for paragraph in paragraphs[1:]:body.remove(paragraph)
    if paragraphs:
        first=paragraphs[0]
        for node in list(first):
            if ET.QName(node).localname in ('r','br','fld'):first.remove(node)


def _replace_text(shape,value):
    """Simple path for page numbers and mirrors: fit with the same planner."""
    slot={'kind':'body','max_chars':200,'width_pt':_abs_box(shape)[2]/EMU,
          'height_pt':_abs_box(shape)[3]/EMU,'size_pt':18,'font':'Golos Text','line_height':1.0}
    left,top,right,bottom=_insets(shape)
    slot['area_w_pt']=max(1,slot['width_pt']-(left+right)/EMU)
    slot['area_h_pt']=max(1,slot['height_pt']-(top+bottom)/EMU)
    slot['pad_pt']=(top+bottom)/EMU
    for run in shape.iter(f'{{{A}}}rPr'):
        if run.get('sz'):slot['size_pt']=int(run.get('sz'))/100;break
    apply_typography(shape,plan_typography(value,slot))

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

SERVICE_TEXT=re.compile(r'thank you|your presentation title|add your title|your text here|lorem ipsum|click to edit',re.I)
BRAND_TEXT=re.compile('|'.join((
    r'slidesmania(?:\.com)?',r'slidesgo(?:\.com)?',r'slidecore(?:templates)?(?:\.com)?',
    r'(?:www\.)?reallygreat(?:web)?site\.com',r'@reallygreatsite',r'youremail@freepik\.com',
    r'yourwebsite\.com',r'mydomain\.com',r'INGOUDE COMPANY',r'Presented by James Porter',
    r'Northline Group',r'do not remove',r'free themes and templates',r'not to be sold',
)),re.I)
NAME_ATTRIBUTE=re.compile(r'((?:name|matchingName)=")([^"]*)(")')
TEXT_RUN=re.compile(r'(<a:t>)([^<]*)(</a:t>)')


def scrub_branding(parts):
    """Branding also hides in slide-layout names and in service instruction text."""
    def clean(match):
        value=match.group(2)
        if BRAND_TEXT.search(value):return match.group(1)+'Presentation'+match.group(3)
        return match.group(0)
    for name,data in list(parts.items()):
        if not name.endswith(('.xml','.rels')):continue
        text=data.decode('utf-8','surrogateescape')
        cleaned=NAME_ATTRIBUTE.sub(clean,text)
        if '/slideLayouts/' in name or '/slideMasters/' in name:
            cleaned=TEXT_RUN.sub(lambda match:match.group(1)+match.group(3)
                                 if BRAND_TEXT.search(match.group(2)) or SERVICE_TEXT.search(match.group(2))
                                 else match.group(0),cleaned)
        if cleaned!=text:parts[name]=cleaned.encode('utf-8','surrogateescape')
    return parts


def package_slides(source_bytes,sequence,contents=None,images=None,layouts=None):
    """Duplicate selected source parts without reserializing any design objects."""
    with zipfile.ZipFile(io.BytesIO(source_bytes)) as z:original={n:z.read(n) for n in z.namelist()}
    parts=dict(original);pres=xml(parts['ppt/presentation.xml']);rels=xml(parts['ppt/_rels/presentation.xml.rels'])
    size_node=pres.find(f'{{{P}}}sldSz')
    slide_width=int(size_node.get('cx')) if size_node is not None else 12192000
    slide_height=int(size_node.get('cy')) if size_node is not None else 6858000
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
            slot_ids=[t['id'] for t in layout.get('text_slots',[])]+[i['id'] for i in layout.get('image_slots',[])] \
                      +[p['id'] for p in layout.get('page_slots',[])]+[m['id'] for m in layout.get('mirror_slots',[])]
            strip_icons(root,slot_ids)
            for shape_id in layout.get('removals',[]):
                node=_find(root,shape_id)
                if node is not None and node.getparent() is not None:node.getparent().remove(node)
            typography=content.get('typography') or {}
            for key,value in content['slots'].items():
                shape=_find(root,key)
                if shape is None:raise ValueError('native_slot_missing_in_source')
                plan=typography.get(key)
                if plan:apply_typography(shape,plan)
                else:_replace_text(shape,value)
            for key in layout.get('blanks',[]):
                shape=_find(root,key)
                if shape is not None:_blank_text(shape)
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
                if slot['id']=='background':
                    ratio=slide_width/max(1,slide_height)
                else:
                    box=_abs_box(shape)
                    ratio=box[2]/box[3] if box[3] else 1.0
                image=_cover_image(data,ratio)
                output=io.BytesIO();image.save(output,'JPEG',quality=93,optimize=True);data=output.getvalue()
                target=f'native-{position}-{slot["id"]}.jpg';rid=f'nativeImage{slot["id"]}'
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
    if not any(e.get('Extension')=='jpg' for e in types):ET.SubElement(types,f'{{{CT}}}Default',Extension='jpg',ContentType='image/jpeg')
    if not any(e.get('Extension')=='jpeg' for e in types):ET.SubElement(types,f'{{{CT}}}Default',Extension='jpeg',ContentType='image/jpeg')
    parts['ppt/presentation.xml']=serialize(pres);parts['ppt/_rels/presentation.xml.rels']=serialize(rels);parts['[Content_Types].xml']=serialize(types)
    parts=prune_parts(parts)
    parts=scrub_branding(parts)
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

def _cover_image(data,ratio):
    """Center-crop to the frame ratio: never squeeze or stretch a photo."""
    from .presentations import _image
    image=_image(data);w,h=image.size
    if w<=0 or h<=0 or ratio<=0:return image
    if abs(w/h-ratio)>0.01:
        if w/h>ratio:
            new_w=max(1,round(h*ratio));left=(w-new_w)//2
            image=image.crop((left,0,left+new_w,h))
        else:
            new_h=max(1,round(w/ratio));top=(h-new_h)//2
            image=image.crop((0,top,w,top+new_h))
    return image


def _neutral_image(colors):
    """Free palette panel for frames that are kept for design but not generated."""
    from PIL import Image, ImageDraw
    tints=[]
    for value in colors or []:
        digits=str(value).lstrip('#')
        if len(digits)!=6:continue
        try:rgb=tuple(int(digits[i:i+2],16) for i in (0,2,4))
        except ValueError:continue
        tints.append(((0.2126*rgb[0]+0.7152*rgb[1]+0.0722*rgb[2])/255,rgb))
    base=tuple(round(255-(255-c)*.30) for c in sorted(tints)[len(tints)//2][1]) if tints else (228,228,228)
    top=tuple(min(255,c+16) for c in base)
    image=Image.new('RGB',(256,256),top);draw=ImageDraw.Draw(image)
    for y in range(256):
        ratio=y/255
        draw.line([(0,y),(255,y)],fill=tuple(round(top[i]+(base[i]-top[i])*ratio) for i in range(3)))
    out=io.BytesIO();image.save(out,'PNG');return out.getvalue()

def build_pptx(doc,content,images):
    data=manifest(doc.settings);source=(STORE/data['id']/'clean.pptx').read_bytes()
    frozen=content.get('layouts') or select_layouts(doc.settings,doc.approved_plan)
    digest=hashlib.sha256(source).hexdigest()
    if any(s['fingerprint']!=digest for s in frozen):raise ProviderError('invalid_document_content',False,diagnostics={'category':'template_changed'})
    for index,(slide,layout) in enumerate(zip(content['slides'],frozen)):
        prepare_slide_content(slide,layout,{},index,len(frozen))
    panel=None
    for index,layout in enumerate(frozen):
        for slot in layout['image_slots']:
            if not slot.get('neutral'):continue
            panel=panel or _neutral_image(data.get('colors',[]))
            images[(index,slot['id'])]=panel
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
    if len(reader.pages)!=count:raise ValueError('native_pdf_invalid')
    texts=[page.extract_text().strip() for page in reader.pages]
    if not any(texts):raise ValueError('native_pdf_invalid')
    # LibreOffice writes a normal /Contents stream; pypdf's get_contents() can still
    # return None for cross-reference streams, so judge emptiness by text or images.
    for text,page in zip(texts,reader.pages):
        if text or page.get('/Contents') is None:continue
        try:has_images=bool(len(page.images))
        except (KeyError,TypeError,ValueError):has_images=False
        if not has_images:raise ValueError('native_pdf_empty_page')
