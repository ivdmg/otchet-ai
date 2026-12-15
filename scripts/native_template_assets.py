# DEPRECATED (deck engine v2): kept for archive only. The shipped engine composes
# themed layout cards in app/prototype/native_presentations.py; previews and catalogues
# are produced by scripts/render_deck_previews.py and scripts/native_catalog.py.
"""Build-time OOXML asset cleanup for the uploaded native PPTX templates.

This module never opens/saves source PPTX files. Call clean_source_parts with a
ZIP part dictionary and the reviewed per-file override. Geometry and formatting
remain untouched; unsupported Cyrillic faces get licensed bundled substitutes.
"""
from __future__ import annotations

import hashlib
import io
import posixpath
import re
import struct
from pathlib import Path
from lxml import etree
from fontTools.ttLib import TTFont

ROOT=Path(__file__).resolve().parents[1]
FONT_DIR=ROOT/'app/prototype/assets/presentation-fonts'
CACHE=ROOT/'.local/native-template-audit/font-cache'
NS={
 'a':'http://schemas.openxmlformats.org/drawingml/2006/main',
 'p':'http://schemas.openxmlformats.org/presentationml/2006/main',
 'r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
 'rel':'http://schemas.openxmlformats.org/package/2006/relationships',
 'ct':'http://schemas.openxmlformats.org/package/2006/content-types',
}
FONT_REL=NS['r']+'/font'
PARSER=etree.XMLParser(resolve_entities=False,no_network=True,remove_blank_text=False)
CYRILLIC=set(map(ord,'АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯабвгдеёжзийклмнопрстуфхцчшщъыьэюя'))


def _xml(data):return etree.fromstring(data,parser=PARSER)
def _save(root):return etree.tostring(root,encoding='UTF-8',xml_declaration=True,standalone=True)
def _q(prefix,name):return '{'+NS[prefix]+'}'+name


def _rel_part(owner):
 return posixpath.join(posixpath.dirname(owner),'_rels',posixpath.basename(owner)+'.rels')


def _resolve(owner,target):
 return posixpath.normpath(target.lstrip('/') if target.startswith('/') else posixpath.join(posixpath.dirname(owner),target))


def _font_details(data):
 """Only uncompressed EOT is extracted; compressed EOT stays byte-identical."""
 try:
  if data[:4] in (b'\x00\x01\x00\x00',b'OTTO',b'true'):
   raw=data
  else:
   if len(data)<82 or data[34:36]!=b'LP':return None
   size=struct.unpack_from('<I',data,4)[0];flags=struct.unpack_from('<I',data,12)[0]
   if flags&4 or not 0<size<=len(data):return None
   raw=data[-size:]
  font=TTFont(io.BytesIO(raw),lazy=True)
  cmap=font.getBestCmap() or {}
  cyrillic=CYRILLIC.issubset(cmap)
  family=font['name'].getDebugName(1) or ''
  style=font['name'].getDebugName(2) or ''
  font.close()
  CACHE.mkdir(parents=True,exist_ok=True)
  path=CACHE/(hashlib.sha256(raw).hexdigest()+'.ttf')
  if not path.exists():path.write_bytes(raw)
  return {'file':str(path),'cyrillic':cyrillic,'family':family,'style':style}
 except Exception:
  # A malformed or proprietary font never invalidates the artwork package.
  return None


def _metric_fallback(family,bold=False):
 lower=family.casefold()
 display='Prata' if any(s in lower for s in ('serif','vollkorn','prata','newsreader','baskerville','coustard')) else 'IBM Plex Mono' if 'mono' in lower else 'Golos Text'
 stem={'Prata':'Prata','IBM Plex Mono':'IBMPlexMono','Golos Text':'GolosText'}[display]
 weight='Bold' if bold and stem!='Prata' else 'Regular'
 return display,str(FONT_DIR/(stem+'-'+weight+'.ttf'))


def _brand_patterns(override):
 patterns=list(override.get('branding_patterns',[]))
 patterns.extend([r'slidescarnival(?:\.com)?',r'\bmade\s+by\b',r'\bdesigned\s+by\b',r'\btemplate\s+by\b'])
 return [re.compile(pattern,re.I) for pattern in patterns]


def _clean_text(shape,patterns):
 """Remove matches across runs without changing any run/paragraph properties."""
 nodes=shape.xpath('.//a:t',namespaces=NS)
 values=[node.text or '' for node in nodes]
 text=''.join(values)
 spans=[match.span() for pattern in patterns for match in pattern.finditer(text)]
 if not spans:return False
 if len(text)<180 and re.search(r'(?:made|designed|presentation|template)\s+by',text,re.I):
  for node in nodes:node.text=''
  return True
 offset=0
 for node,value in zip(nodes,values):
  node.text=''.join(char for index,char in enumerate(value,offset) if not any(start<=index<end for start,end in spans))
  offset+=len(value)
 return True


def _embed_fallbacks(parts,presentation,relationships,content_types,families):
 listing=presentation.find(_q('p','embeddedFontLst'))
 if listing is None:
  listing=etree.Element(_q('p','embeddedFontLst'))
  following={'custShowLst','photoAlbum','custDataLst','kinsoku','defaultTextStyle','modifyVerifier','extLst'}
  index=next((i for i,child in enumerate(presentation) if etree.QName(child).localname in following),len(presentation))
  presentation.insert(index,listing)
 ids={child.get('Id') for child in relationships}
 for family in sorted(families):
  embedded=next((node for node in listing if node.find(_q('p','font')) is not None and node.find(_q('p','font')).get('typeface')==family),None)
  if embedded is None:
   embedded=etree.SubElement(listing,_q('p','embeddedFont'));etree.SubElement(embedded,_q('p','font'),typeface=family)
  for weight in ('Regular','Bold'):
   if family=='Prata' and weight=='Bold':continue
   stem={'Manrope':'Manrope','Golos Text':'GolosText','Prata':'Prata','IBM Plex Mono':'IBMPlexMono'}[family]+'-'+weight
   data=(FONT_DIR/(stem+'.eot')).read_bytes()
   path='ppt/fonts/native-fallback-'+stem+'.fntdata';parts[path]=data
   rid_number=1
   while 'rIdNativeFont'+str(rid_number) in ids:rid_number+=1
   rid='rIdNativeFont'+str(rid_number);ids.add(rid)
   etree.SubElement(relationships,_q('rel','Relationship'),Id=rid,Type=FONT_REL,Target='fonts/'+posixpath.basename(path))
   old=embedded.find(_q('p',weight.lower()))
   if old is not None:embedded.remove(old)
   style=etree.SubElement(embedded,_q('p',weight.lower()));style.set(_q('r','id'),rid)
   if not any(child.get('PartName')=='/'+path for child in content_types):
    etree.SubElement(content_types,_q('ct','Override'),PartName='/'+path,ContentType='application/x-fontdata')
 presentation.set('embedTrueTypeFonts','1');presentation.set('saveSubsetFonts','0')


def clean_source_parts(parts:dict[str,bytes],override:dict)->tuple[dict[str,bytes],dict]:
 """Return a cleaned *copy* of an OOXML package plus usable metric-font data.

 `font_info` maps every referenced family to metric_font/file/cyrillic and
 replacement fields. `file` is an absolute static TTF path. Unextractable EOTs
 use an explicitly marked metric approximation while their original EOT bytes
 remain in the package. Display faces only change for reviewed unsupported
 Cyrillic families, never just because compressed EOT cannot be measured.
 """
 cleaned=dict(parts);patterns=_brand_patterns(override)
 branding_media={path.lstrip('/') for path in override.get('branding_media',[])}
 exact_ids={part:{str(value) for value in values} for part,values in override.get('branding_shape_ids',{}).items()}
 roots={}
 for name,data in parts.items():
  if name.endswith('.xml') and name.startswith('ppt/'):
   try:roots[name]=_xml(data)
   except etree.XMLSyntaxError:continue
 # Inventory source embedded font faces before changing any references.
 presentation=roots.get('ppt/presentation.xml')
 relationships=_xml(parts.get('ppt/_rels/presentation.xml.rels',b'<Relationships xmlns="'+NS['rel'].encode()+b'"/>'))
 rel_targets={child.get('Id'):_resolve('ppt/presentation.xml',child.get('Target','')) for child in relationships}
 embedded={}
 if presentation is not None:
  for node in presentation.findall('.//'+_q('p','embeddedFont')):
   family_node=node.find(_q('p','font'))
   if family_node is None:continue
   family=family_node.get('typeface','');variants={}
   for weight in ('regular','bold','italic','boldItalic'):
    style=node.find(_q('p',weight))
    if style is None:continue
    target=rel_targets.get(style.get(_q('r','id')))
    if target in parts:
     details=_font_details(parts[target])
     variants[weight]=details or {'file':None,'cyrillic':None,'compressed_or_unreadable':True}
   embedded[family]=variants
 referenced={node.get('typeface') for root in roots.values() for node in root.iter() if node.get('typeface')}
 declared=override.get('font_fallbacks',{})
 replacements={}
 font_info={}
 for family in sorted(referenced|set(embedded)):
  variants=embedded.get(family,{})
  regular=variants.get('regular') or next(iter(variants.values()),{})
  verified=regular.get('cyrillic')
  replacement=declared.get(family) if verified is not True else None
  if replacement:
   stem={'Manrope':'Manrope','Golos Text':'GolosText','Prata':'Prata','IBM Plex Mono':'IBMPlexMono'}[replacement]
   bold=bool(re.search(r'bold|heavy|black|semibold',family,re.I)) and replacement!='Prata'
   file=str(FONT_DIR/(stem+('-Bold' if bold else '-Regular')+'.ttf'))
   replacements[family]=replacement;metric=replacement;cyrillic=True;approx=False
  elif regular.get('file') and verified:
   file=regular['file'];metric=family;cyrillic=True;approx=False
  else:
   metric,file=_metric_fallback(family,bool(re.search(r'bold|heavy|black',family,re.I)))
   cyrillic=verified;approx=True
  font_info[family]={'metric_font':metric,'file':file,'cyrillic':cyrillic,'replacement':replacement,
     'metric_approximation':approx,'source_cyrillic':verified,'original_embedded_preserved':family in embedded,'variants':variants}
 # Source assets/masters/layouts retain their structure. Remove only reviewed
 # branding objects and associated text/hyperlinks.
 for name,root in roots.items():
  rel_name=_rel_part(name)
  rel_map={}
  if rel_name in parts:
   rel_root=_xml(parts[rel_name]);rel_map={r.get('Id'):_resolve(name,r.get('Target','')) for r in rel_root}
  for shape in list(root.xpath('//p:sp|//p:pic|//p:graphicFrame|//p:cxnSp',namespaces=NS)):
   ids=shape.xpath('./p:nvSpPr/p:cNvPr/@id|./p:nvPicPr/p:cNvPr/@id|./p:nvGraphicFramePr/p:cNvPr/@id|./p:nvCxnSpPr/p:cNvPr/@id',namespaces=NS)
   if ids and ids[0] in exact_ids.get(name,set()):
    shape.getparent().remove(shape);continue
   blips=shape.xpath('.//a:blip',namespaces=NS)
   if any(rel_map.get(blip.get(_q('r','embed')) or blip.get(_q('r','link'))) in branding_media for blip in blips):
    shape.getparent().remove(shape);continue
   _clean_text(shape,patterns)
  for link in list(root.xpath('//a:hlinkClick|//a:hlinkMouseOver',namespaces=NS)):
   link.getparent().remove(link)
  for node in root.iter():
   family=node.get('typeface')
   if family in replacements and node.tag!=_q('p','font'):
    node.set('typeface',replacements[family])
  cleaned[name]=_save(root)
 # Dead external hyperlink relationships need not remain in distributed files.
 for name,data in list(cleaned.items()):
  if name.endswith('.rels'):
   root=_xml(data);changed=False
   for rel in list(root):
    if rel.get('Type','').endswith('/hyperlink'):
     root.remove(rel);changed=True
   if changed:cleaned[name]=_save(root)
 if presentation is not None and replacements:
  content_types=_xml(cleaned['[Content_Types].xml'])
  relationships=_xml(cleaned.get('ppt/_rels/presentation.xml.rels',_save(relationships)))
  _embed_fallbacks(cleaned,presentation,relationships,content_types,set(replacements.values()))
  cleaned['ppt/presentation.xml']=_save(presentation)
  cleaned['ppt/_rels/presentation.xml.rels']=_save(relationships)
  cleaned['[Content_Types].xml']=_save(content_types)
  for family in set(replacements.values()):
   stem={'Manrope':'Manrope','Golos Text':'GolosText','Prata':'Prata','IBM Plex Mono':'IBMPlexMono'}[family]
   font_info[family]={'metric_font':family,'file':str(FONT_DIR/(stem+'-Regular.ttf')),'cyrillic':True,
      'replacement':None,'metric_approximation':False,'original_embedded_preserved':False,'bundled_fallback':True}
 return cleaned,font_info
