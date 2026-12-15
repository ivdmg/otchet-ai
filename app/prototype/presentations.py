"""Presentation rendering and a bounded, server-only image adapter.

PPTX and PDF share layout geometry. All text stays editable in PowerPoint.
No generated file contains provider keys or external image links.
"""
from __future__ import annotations

import base64
import io
import ipaddress
import socket
from pathlib import Path
import math
from urllib.parse import urlparse

import httpx
from PIL import Image, ImageOps
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Pt
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

from .config import cfg
from .providers import ProviderError

WIDTH, HEIGHT = 960, 540
MAX_IMAGE_BYTES = 12 * 1024 * 1024
STYLES = {
    'realistic': 'Realistic editorial photograph, natural light, believable materials, clean composition.',
    'cartoon': 'Friendly contemporary cartoon illustration, coherent shapes, soft lighting, restrained palette.',
    'graphic': 'Clean flat graphic illustration, geometric shapes, restrained blue and teal palette, strong visual hierarchy.',
    'vector': '2D flat vector line-art illustration, clean uniform thin strokes, minimal iconic shapes, high contrast, no gradients, no photo textures.',
}


def image_capacity(count, *, transport=None):
    """Free NeiroPoint quota check. Never probe availability with an image POST.

    A key quota and the shared wallet are separate constraints. Pricing and quota
    units come from the provider, so no RUB exchange rate is hardcoded here.
    """
    if not cfg.IMAGE_API_KEY:
        raise ProviderError('image_key_missing')
    if cfg.IMAGE_BASE_URL.rstrip('/') != 'https://neiropoint.ru/v1':
        raise ProviderError('image_preflight_unavailable')
    try:
        with httpx.Client(transport=transport,timeout=5,follow_redirects=False) as client:
            def read(path, authenticated=False):
                response=client.get('https://cabinet.neiropoint.ru'+path,
                    headers={'Authorization':'Bearer '+cfg.IMAGE_API_KEY} if authenticated else {})
                if response.status_code in (401,403):
                    raise ProviderError('image_access_denied')
                if response.status_code!=200 or len(response.content)>2_000_000:
                    raise ProviderError('image_preflight_unavailable')
                return response.json()
            quota=read('/api/usage/token/',True)['data']
            status=read('/api/status')['data']
            pricing=read('/api/pricing')
        def number(value):
            if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or value<0:
                raise ValueError('invalid_quota_number')
            return value
        from .models import now
        if quota.get('expires_at',-1)>0 and quota['expires_at']<=now():
            raise ProviderError('image_access_denied')
        if quota.get('model_limits_enabled') and not quota.get('model_limits',{}).get(cfg.IMAGE_MODEL):
            raise ProviderError('image_access_denied')
        model=next(m for m in pricing['data'] if m['model_name']==cfg.IMAGE_MODEL)
        if model['quota_type']!=1:
            raise ValueError('image_price_not_per_request')
        ratios=pricing['group_ratio']
        ratio=max(number(ratios[g]) for g in model['enable_groups'] if g in ratios)
        unit_cost=number(model['model_price'])*number(status['quota_per_unit'])*ratio
        if unit_cost<=0 or ratio<=0:
            raise ValueError('missing_image_price')
        # 20% pricing cushion; this is admission control, not a provider-side hold.
        required=math.ceil(unit_cost*1.2*count)
        available=number(quota['user_quota']['total_available'])
        if not quota['unlimited_quota']:
            available=min(available,number(quota['total_available']))
        if available<required:
            raise ProviderError('image_credits_required',diagnostics={'required':required,'available':available,'count':count})
        return {'required_units':required,'available_units':available}
    except ProviderError:
        raise
    except (httpx.HTTPError,ValueError,TypeError,KeyError,StopIteration,AttributeError):
        raise ProviderError('image_preflight_unavailable') from None


def check_image_capacity(db, count, exclude_document_id=None):
    """Serialize admissions and include the remaining images of queued orders."""
    from sqlalchemy import select,text
    from .models import Job,Document
    db.execute(text('SELECT pg_advisory_xact_lock(7140322)'))
    pending=0
    for job,doc in db.execute(select(Job,Document).join(Document,Job.document_id==Document.id).where(
            Document.doc_type=='presentation',Job.kind=='document',
            Job.state.in_(['queued','running','retry','paused']))):
        if doc.id==exclude_document_id:
            continue
        from . import native_presentations
        tasks=native_presentations.image_tasks(doc.settings,doc.approved_plan) if native_presentations.is_native(doc.settings) else [{'key':f'image_{i+1}'} for i in range(doc.settings['pages'])]
        pending+=sum(t['key'] not in job.steps for t in tasks)
    return image_capacity(count+pending) if count+pending else {'required_units':0,'available_units':0}


def reusable_steps(db, doc, *, copy_images=False):
    """Reuse confirmed checkpoints after an already-refunded legacy order.

    Only the server-created restart link, same owner, same plan/settings and
    same image provider qualify. Changed plans always get fresh content.
    """
    from sqlalchemy import select
    from .models import Job,Document,now
    from .schemas import SlideContent
    from . import native_presentations
    if native_presentations.is_native(doc.settings):return {}
    import hashlib
    import os
    root=(cfg.DATA_DIR/'documents').resolve()
    steps={}
    cursor=doc.id
    visited=set()
    for _ in range(32):
        source=db.scalar(select(Job).where(Job.kind=='document',
            Job.metrics['restart_document_id'].as_string()==cursor))
        if not source or source.id in visited or source.state not in ('failed','cancelled'):
            break
        visited.add(source.id)
        original=db.get(Document,source.document_id)
        if (original.user_id!=doc.user_id or original.topic!=doc.topic or original.settings!=doc.settings
                or original.approved_plan!=doc.approved_plan or original.doc_type!='presentation'
                or (original.expires and original.expires<=now())
                or source.metrics.get('image_provider')!={'model':cfg.IMAGE_MODEL,'base_url':cfg.IMAGE_BASE_URL.rstrip('/')}):
            break
        cursor=original.id
        for i in range(doc.settings['pages']):
            key=f'slide_{i+1}'
            try:
                content=SlideContent.model_validate(source.steps[key]).model_dump()
                approved=doc.approved_plan['slides'][i]
                if content['title']!=approved['title'] or content['subtitle']!=approved.get('subtitle',''):
                    continue
                if i and not content['bullets'] and not content['lead'] and not content['metrics']:
                    continue
                validate_slide_layout(content,i,doc.settings['pages'],doc.settings)
                steps.setdefault(key,content)
                image_key=f'image_{i+1}'
                if image_key in steps:
                    continue
                entry=source.steps[image_key]
                path=Path(entry['path']).resolve()
                if not path.is_relative_to(root) or not path.is_file() or path.stat().st_size>MAX_IMAGE_BYTES:
                    continue
                data=path.read_bytes()
                if hashlib.sha256(data).hexdigest()!=entry['sha256']:
                    continue
                _image(data)
                target=root/f'{doc.id}-image-{i+1}.png'
                if copy_images:
                    temp=target.with_suffix('.tmp');temp.write_bytes(data);os.replace(temp,target)
                steps[key]=content
                steps[image_key]={**entry,'path':str(target)}
            except (ValueError,TypeError,KeyError,OSError):
                continue
    return steps


def pipeline(plan, settings=None):
    n = len(plan['slides'])
    speech = bool((settings or {}).get('include_speech'))
    tail = [('validation', 'Проверка слайдов', 5), ('pptx', 'Сохранение PowerPoint', 7)]
    if speech:
        tail += [('speech', 'План рассказа', 4), ('pdf', 'Сохранение PDF', 4)]
    else:
        tail.append(('pdf', 'Сохранение PDF', 8))
    return ([(f'slide_{i+1}', f'Текст слайда {i+1}', 20/n) for i in range(n)] +
            [(f'image_{i+1}', f'Иллюстрация {i+1} из {n}', 60/n) for i in range(n)] +
            tail)


def _image(data):
    if not isinstance(data, bytes) or len(data) > MAX_IMAGE_BYTES:
        raise ValueError('image_size_limit')
    try:
        with Image.open(io.BytesIO(data)) as original:
            if original.width * original.height > 20_000_000 or min(original.size) < 128:
                raise ValueError('invalid_image_dimensions')
            original.load()
            result = ImageOps.exif_transpose(original).convert('RGB')
            result.thumbnail((2048, 2048))
            return result
    except (OSError, Image.DecompressionBombError) as exc:
        raise ValueError('invalid_image') from exc


def _public_url(url):
    p = urlparse(url)
    if p.scheme != 'https' or not p.hostname or p.username or p.password or p.port not in (None, 443):
        raise ProviderError('image_url_rejected')
    try:
        addresses = socket.getaddrinfo(p.hostname, 443, type=socket.SOCK_STREAM)
        if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
            raise ProviderError('image_url_rejected')
    except (socket.gaierror, ValueError):
        raise ProviderError('image_url_rejected') from None
    return url


IMAGE_SIZE_RATIOS = {'1024x1024':'1:1','1536x864':'16:9','1536x1024':'3:2','1368x1024':'4:3',
                     '1024x1368':'3:4','1024x1536':'2:3','864x1536':'9:16'}


def generate_image(prompt, style='realistic', *, size='1024x1024',aspect_ratio=None,transport=None):
    """Exactly one billable POST, no fallback or automatic retry."""
    if not cfg.IMAGE_API_KEY:
        raise ProviderError('image_key_missing')
    if style not in STYLES or not isinstance(prompt, str) or not 5 <= len(prompt) <= 1600:
        raise ProviderError('image_prompt_invalid')
    timeout = min(120, max(10, cfg.IMAGE_TIMEOUT_SECONDS))
    sizes = IMAGE_SIZE_RATIOS
    if size not in sizes or (aspect_ratio is not None and aspect_ratio!=sizes[size]):raise ProviderError('image_prompt_invalid')
    body = {'model': cfg.IMAGE_MODEL, 'prompt': f'{prompt}\n{STYLES[style]} No text, letters, labels, watermarks or logos.',
            'size':size,'n': 1, 'response_format': 'b64_json'}
    if aspect_ratio is not None:body['aspect_ratio']=aspect_ratio
    try:
        with httpx.Client(transport=transport, timeout=timeout, follow_redirects=False) as client:
            with client.stream('POST', cfg.IMAGE_BASE_URL.rstrip('/') + '/images/generations',
                               headers={'Authorization': 'Bearer ' + cfg.IMAGE_API_KEY}, json=body) as response:
                if response.status_code != 200:
                    code={401:'image_access_denied',403:'image_access_denied',
                          402:'image_credits_required',429:'image_rate_limit'}.get(response.status_code,'image_provider_error')
                    raise ProviderError(code, diagnostics={'http_status': response.status_code})
                raw = bytearray()
                for chunk in response.iter_bytes():
                    raw.extend(chunk)
                    if len(raw) > MAX_IMAGE_BYTES * 2:
                        raise ProviderError('image_response_too_large')
                import json
                payload = json.loads(raw)
            item = payload['data'][0]
            if item.get('b64_json'):
                data = base64.b64decode(item['b64_json'], validate=True)
            elif item.get('url'):
                url = _public_url(item['url'])
                with client.stream('GET', url, timeout=30) as downloaded:
                    if downloaded.status_code != 200:
                        raise ProviderError('image_download_failed')
                    result = bytearray()
                    for chunk in downloaded.iter_bytes():
                        result.extend(chunk)
                        if len(result) > MAX_IMAGE_BYTES:
                            raise ProviderError('image_response_too_large')
                    data = bytes(result)
            else:
                raise ProviderError('image_response_invalid')
        image = _image(data)
        output = io.BytesIO()
        image.save(output, 'JPEG', quality=90)
        return output.getvalue()
    except ProviderError:
        raise
    except httpx.TimeoutException:
        # The provider may already have billed this request: never automatically repeat it.
        raise ProviderError('image_request_uncertain') from None
    except httpx.HTTPError:
        raise ProviderError('image_request_uncertain') from None
    except (ValueError, KeyError, TypeError, IndexError, OSError):
        raise ProviderError('image_response_invalid') from None


def _fonts():
    if 'PresentationSans' in pdfmetrics.getRegisteredFontNames():
        return
    from .presentation_templates import FONT_DIR
    for stem in ('Manrope','GolosText','IBMPlexMono'):
        for weight in ('Regular','Bold'):
            pdfmetrics.registerFont(TTFont(stem+'-'+weight,str(FONT_DIR/(stem+'-'+weight+'.ttf'))))
    pdfmetrics.registerFont(TTFont('Prata-Regular',str(FONT_DIR/'Prata-Regular.ttf')))
    pdfmetrics.registerFont(TTFont('PresentationSans',str(FONT_DIR/'GolosText-Regular.ttf')))
    pdfmetrics.registerFont(TTFont('PresentationBold',str(FONT_DIR/'GolosText-Bold.ttf')))


def _font_name(font,bold=False):
    stem={'Manrope':'Manrope','Golos Text':'GolosText','Prata':'Prata','IBM Plex Mono':'IBMPlexMono',
          'Old Standard TT':'OldStandard','PT Serif':'PTSerif','Oswald':'Oswald','Unbounded':'Unbounded',
          'Yeseva One':'YesevaOne','Bad Script':'BadScript'}.get(font,'GolosText')
    name=stem+('-Bold' if bold and stem!='Prata' else '-Regular')
    from .presentation_templates import FONT_DIR
    if not (FONT_DIR/(name+'.ttf')).is_file():name=stem+'-Regular'
    return name


def _wrap(text,size,width,bold=False,font='Golos Text'):
    font_name=_font_name(font,bold)
    lines=[]
    for paragraph in str(text).split('\n'):
        current=''
        for word in paragraph.split():
            pieces=[];part=''
            for char in word:
                if pdfmetrics.stringWidth(part+char,font_name,size)>width and part:
                    pieces.append(part);part=char
                else:part+=char
            pieces.append(part)
            for piece in pieces:
                trial=(current+' '+piece).strip()
                if current and pdfmetrics.stringWidth(trial,font_name,size)>width:
                    lines.append(current);current=piece
                else:current=trial
        lines.append(current)
    return lines


def _text(text,x,y,w,h,size,minimum,color,bold=False,font='Golos Text'):
    for fs in range(size,minimum-1,-1):
        lines=_wrap(text,fs,w,bold,font)
        if len(lines)*fs*1.22<=h:
            return dict(kind='text',x=x,y=y,w=w,h=h,lines=lines,size=fs,color=color,bold=bold,
                        font=font,pdf_font=_font_name(font,bold),leading=fs*1.22)
    raise ValueError('presentation_text_overflow')


def _layout(slide,index,total,image_bytes,settings=None):
    from .presentation_templates import layout
    return layout(slide,index,total,image_bytes,settings)


def validate_slide_layout(slide,index,total,settings=None):
    _fonts()
    _layout(slide,index,total,b'',settings)


def _validated(doc, content, images):
    _fonts()
    slides = content['slides']
    n = len(slides)
    expected = getattr(doc, 'settings', {}).get('pages', n)
    if not 10 <= n <= 30 or n != expected or len(images) != n:
        raise ValueError('presentation_slide_count_mismatch')
    return [_layout(slide,i,n,_image_bytes(data),getattr(doc,'settings',{})) for i,(slide,data) in enumerate(zip(slides,images))]


def _image_bytes(data):
    im = _image(data)
    out = io.BytesIO()
    im.save(out,'JPEG',quality=90)
    return out.getvalue()


def _picture(obj):
    from PIL import ImageDraw
    image=ImageOps.fit(_image(obj['data']),(round(obj['w']*2),round(obj['h']*2)),method=Image.Resampling.LANCZOS)
    if obj.get('mask'):
        image=image.convert('RGBA');mask=Image.new('L',image.size,0);draw=ImageDraw.Draw(mask)
        if obj['mask']=='circle':draw.ellipse((0,0,image.width-1,image.height-1),fill=255)
        elif obj['mask']=='arch':
            draw.ellipse((0,0,image.width-1,image.width-1),fill=255)
            draw.rectangle((0,image.width//2,image.width,image.height),fill=255)
        image.putalpha(mask)
    buffer=io.BytesIO()
    image.save(buffer,'PNG' if obj.get('mask') else 'JPEG',**({} if obj.get('mask') else {'quality':90}))
    return buffer.getvalue()


def _icon_paths(name):
    return _icons()[name]


from functools import lru_cache
@lru_cache(maxsize=1)
def _icons():
    import json
    from .presentation_templates import ASSETS
    return json.loads((ASSETS/'presentation-icons'/'polylines.json').read_text())


def _embed_fonts(presentation,layouts):
    from pptx.opc.package import Part
    from pptx.opc.packuri import PackURI
    from pptx.opc.constants import RELATIONSHIP_TYPE as RT
    from pptx.oxml.xmlchemy import OxmlElement
    from .presentation_templates import FONT_DIR
    stems={'Manrope':'Manrope','Golos Text':'GolosText','Prata':'Prata','IBM Plex Mono':'IBMPlexMono',
           'Old Standard TT':'OldStandard','PT Serif':'PTSerif','Oswald':'Oswald','Unbounded':'Unbounded',
           'Yeseva One':'YesevaOne','Bad Script':'BadScript'}
    regular_only={'Prata','Yeseva One','Bad Script'}
    root=presentation._element
    root.set('embedTrueTypeFonts','1');root.set('saveSubsetFonts','0')
    listing=OxmlElement('p:embeddedFontLst')
    families={o['font'] for objects in layouts for o in objects if o['kind']=='text'}
    for family in sorted(families):
        stem=stems.get(family)
        if not stem:continue
        embedded=OxmlElement('p:embeddedFont');font=OxmlElement('p:font');font.set('typeface',family);embedded.append(font)
        for weight in ('Regular','Bold'):
            if weight=='Bold' and family in regular_only:continue
            eot=FONT_DIR/(stem+'-'+weight+'.eot')
            if not eot.is_file():continue
            part=Part(PackURI('/ppt/fonts/'+stem+'-'+weight+'.fntdata'),'application/x-fontdata',presentation.part.package,eot.read_bytes())
            rid=presentation.part.relate_to(part,RT.FONT)
            node=OxmlElement('p:'+weight.lower());node.set('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id',rid);embedded.append(node)
        listing.append(embedded)
    # Schema places embedded fonts before defaultTextStyle/extLst.
    root.insert_element_before(listing,'p:custShowLst','p:photoAlbum','p:custDataLst','p:kinsoku','p:defaultTextStyle','p:modifyVerifier','p:extLst')


def build_pptx(doc,content,images):
    from pptx.enum.shapes import MSO_CONNECTOR
    from pptx.oxml.xmlchemy import OxmlElement
    layouts=_validated(doc,content,images)
    presentation=Presentation();presentation.slide_width,presentation.slide_height=Pt(WIDTH),Pt(HEIGHT)
    presentation.core_properties.title=doc.topic;presentation.core_properties.subject='Презентация'
    for i,objects in enumerate(layouts):
        slide=presentation.slides.add_slide(presentation.slide_layouts[6])
        for obj in objects:
            x,y,w,h=(Pt(obj[k]) for k in ('x','y','w','h'))
            if obj['kind'] in ('rect','ellipse'):
                shape_type=MSO_SHAPE.OVAL if obj['kind']=='ellipse' else MSO_SHAPE.ROUNDED_RECTANGLE if obj.get('radius') else MSO_SHAPE.RECTANGLE
                shape=slide.shapes.add_shape(shape_type,x,y,w,h);shape.fill.solid();shape.fill.fore_color.rgb=RGBColor.from_string(obj['color']);shape.line.fill.background()
                shape._element.spPr.append(OxmlElement('a:effectLst'))
                if obj.get('radius'):shape.adjustments[0]=min(.5,obj['radius']/min(obj['w'],obj['h']))
                if obj.get('opacity',1)<1:
                    alpha=OxmlElement('a:alpha');alpha.set('val',str(round(obj['opacity']*100000)))
                    shape._element.xpath('./p:spPr/a:solidFill/a:srgbClr')[0].append(alpha)
            elif obj['kind']=='line':
                shape=slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,x,y,x+w,y+h)
                shape._element.spPr.append(OxmlElement('a:effectLst'))
                shape.line.color.rgb=RGBColor.from_string(obj['color']);shape.line.width=Pt(obj['stroke'])
            elif obj['kind']=='icon':
                for path in _icon_paths(obj['name']):
                    builder=slide.shapes.build_freeform(path[0][0],path[0][1],scale=Pt(obj['w'])/24)
                    builder.add_line_segments(path[1:],close=False)
                    shape=builder.convert_to_shape(origin_x=x,origin_y=y)
                    shape._element.spPr.append(OxmlElement('a:effectLst'))
                    shape.fill.background();shape.line.color.rgb=RGBColor.from_string(obj['color']);shape.line.width=Pt(obj['stroke'])
            elif obj['kind']=='image':slide.shapes.add_picture(io.BytesIO(_picture(obj)),x,y,w,h)
            else:
                frame=slide.shapes.add_textbox(x,y,w,h).text_frame;frame.word_wrap=False
                frame.margin_left=frame.margin_right=frame.margin_top=frame.margin_bottom=0
                for n,line in enumerate(obj['lines']):
                    p=frame.paragraphs[0] if n==0 else frame.add_paragraph();p.text=line
                    p.font.name=obj['font'];p.font.size=Pt(obj['size']);p.font.bold=obj['bold'] and obj['font']!='Prata'
                    p.font.color.rgb=RGBColor.from_string(obj['color']);p.line_spacing=Pt(obj['leading']);p.space_before=p.space_after=Pt(0)
    _embed_fonts(presentation,layouts)
    out=io.BytesIO();presentation.save(out);return out.getvalue()


def build_pdf(doc,content,images):
    layouts=_validated(doc,content,images);out=io.BytesIO()
    pdf=canvas.Canvas(out,pagesize=(WIDTH,HEIGHT),pageCompression=1);pdf.setTitle(doc.topic)
    for objects in layouts:
        for obj in objects:
            x,y,w,h=(obj[k] for k in ('x','y','w','h'))
            pdf.saveState()
            if obj['kind'] in ('rect','ellipse'):
                pdf.setFillColor('#'+obj['color']);pdf.setFillAlpha(obj.get('opacity',1))
                if obj['kind']=='ellipse':pdf.ellipse(x,HEIGHT-y-h,x+w,HEIGHT-y,fill=1,stroke=0)
                elif obj.get('radius'):pdf.roundRect(x,HEIGHT-y-h,w,h,obj['radius'],fill=1,stroke=0)
                else:pdf.rect(x,HEIGHT-y-h,w,h,fill=1,stroke=0)
            elif obj['kind']=='line':
                pdf.setStrokeColor('#'+obj['color']);pdf.setLineWidth(obj['stroke']);pdf.line(x,HEIGHT-y,x+w,HEIGHT-y-h)
            elif obj['kind']=='icon':
                pdf.setStrokeColor('#'+obj['color']);pdf.setLineWidth(obj['stroke']);pdf.setLineCap(1);pdf.setLineJoin(1)
                for path in _icon_paths(obj['name']):
                    p=pdf.beginPath();p.moveTo(x+path[0][0]*w/24,HEIGHT-y-path[0][1]*h/24)
                    for px,py in path[1:]:p.lineTo(x+px*w/24,HEIGHT-y-py*h/24)
                    pdf.drawPath(p,stroke=1,fill=0)
            elif obj['kind']=='image':pdf.drawImage(ImageReader(io.BytesIO(_picture(obj))),x,HEIGHT-y-h,w,h,mask='auto')
            else:
                pdf.setFillColor('#'+obj['color']);pdf.setFont(obj['pdf_font'],obj['size'])
                for n,line in enumerate(obj['lines']):pdf.drawString(x,HEIGHT-y-obj['size']-n*obj['leading'],line)
            pdf.restoreState()
        pdf.showPage()
    pdf.save();return out.getvalue()


def verify_pptx(data,count):
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    p = Presentation(io.BytesIO(data))
    if len(p.slides) != count or any(not any(s.shape_type == MSO_SHAPE_TYPE.PICTURE for s in slide.shapes) for slide in p.slides):
        raise ValueError('presentation_missing_slide_or_image')
    if any(not any(s.has_text_frame and s.text.strip() for s in slide.shapes) for slide in p.slides):
        raise ValueError('presentation_text_missing')


def verify_pdf(data,count):
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(data))
    if len(reader.pages) != count or any(not p.extract_text().strip() for p in reader.pages):
        raise ValueError('presentation_pdf_invalid')
    if any(not p.images for p in reader.pages):
        raise ValueError('presentation_pdf_image_missing')
