"""Themed deck engine: Gamma-style layout cards built from primitives.

A template is a *design system* (palette, type pair, decor, image frame style), not an
uploaded PPTX. Every slide is one of a fixed set of layout cards (cover, split photo,
cards, stats, steps, quote, compare, bullets, statement, section, closing) composed on
a 960x540 pt grid:

* text is wrapped against the real TTF metrics and auto-fitted to its box -- it is
  never truncated and two text blocks can never overlap because boxes are disjoint by
  construction;
* images are centre-cropped to the frame ratio and clipped by the frame geometry
  (full-height panel, full-bleed background, circle or rounded-square mask);
* icons are vector polylines from the bundled Lucide subset.

The LLM only produces content for the card it is given (title, text, items, one image
description); layout selection, typography and geometry stay deterministic on the
server.
"""
from __future__ import annotations
import io, json, math, re, subprocess, tempfile
from functools import lru_cache
from pathlib import Path
from lxml import etree as ET
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Pt
from .config import cfg
from .providers import ProviderError

ROOT = Path(__file__).resolve().parents[2]
ASSETS = Path(__file__).parent / 'assets'
FONT_DIR = ASSETS / 'presentation-fonts'
ICONS_FILE = ASSETS / 'presentation-icons' / 'polylines.json'
W, H = 960.0, 540.0
MAX_IMAGE_BYTES = 12 * 1024 * 1024
HARD_FLOOR = 7.5

# --------------------------------------------------------------------------- fonts
FONT_STEMS = {
    'Manrope': 'Manrope', 'Golos Text': 'GolosText', 'Prata': 'Prata', 'IBM Plex Mono': 'IBMPlexMono',
    'Old Standard TT': 'OldStandard', 'PT Serif': 'PTSerif', 'Oswald': 'Oswald',
    'Unbounded': 'Unbounded', 'Yeseva One': 'YesevaOne', 'Bad Script': 'BadScript',
}
REGULAR_ONLY = {'Prata', 'Yeseva One', 'Bad Script'}


@lru_cache(maxsize=64)
def _pil_font(family, bold):
    from PIL import ImageFont
    stem = FONT_STEMS.get(family, 'GolosText')
    weight = 'Bold' if bold and family not in REGULAR_ONLY else 'Regular'
    path = FONT_DIR / f'{stem}-{weight}.ttf'
    if not path.is_file():
        path = FONT_DIR / f'{stem}-Regular.ttf'
    return ImageFont.truetype(str(path), 100)


def natural_height(family, bold):
    """Line-box height / font size; PIL metrics match the rendered span height in LO."""
    ascent, descent = _pil_font(family, bold).getmetrics()
    return round((ascent + descent) / 100.0, 3)


def text_width(value, family, bold, size):
    return _pil_font(family, bold).getlength(str(value)) * size / 100.0


def wrap_text(value, family, bold, size, width):
    """Word wrap with the real advance widths; only an over-long single word is split."""
    lines = []
    for paragraph in str(value).replace('\r', '').split('\n'):
        current = ''
        for word in paragraph.split():
            trial = word if not current else current + ' ' + word
            if text_width(trial, family, bold, size) <= width:
                current = trial
                continue
            if current:
                lines.append(current)
                current = ''
            if text_width(word, family, bold, size) <= width:
                current = word
                continue
            piece = ''
            for char in word:
                if piece and text_width(piece + char, family, bold, size) > width:
                    lines.append(piece)
                    piece = char
                else:
                    piece += char
            current = piece
        if current or not lines:
            lines.append(current)
    return lines


def _candidate_sizes(size_max, size_min):
    sizes = [float(size_max)]
    size = math.floor(size_max * 2) / 2.0
    while size > size_min + 1e-6:
        if size < size_max - 0.01:
            sizes.append(float(size))
        size -= 0.5
    if sizes[-1] > size_min + 1e-6:
        sizes.append(float(size_min))
    size = sizes[-1] - 0.5
    while size >= HARD_FLOOR:
        sizes.append(size)
        size -= 0.5
    return sizes


def fit_block(value, width, height, family, bold, size_max, size_min, pitch, anchor='t'):
    """Largest size (from size_max down to HARD_FLOOR) whose wrapped block fits the box.

    Returns (size, lines, bleed_top, needed_height). `bleed_top` is how far the first
    line box sticks above a top-anchored frame when the pitch is tighter than the
    font's natural line height; the caller shifts the frame down by it.
    """
    natural = natural_height(family, bold)
    for size in _candidate_sizes(size_max, size_min):
        lines = wrap_text(value, family, bold, size, width * 0.97)
        if not lines or any(not line for line in lines):
            continue
        needed = (len(lines) - 1) * pitch * size + natural * size
        bleed = max(0.0, (natural - pitch) * size / 2.0) if anchor == 't' else 0.0
        if bleed + needed <= height + 0.05:
            widest = max(text_width(line, family, bold, size) for line in lines)
            if widest <= width + 0.05:
                return size, lines, bleed, needed
    size = HARD_FLOOR
    lines = wrap_text(value, family, bold, size, width * 0.97)
    needed = (len(lines) - 1) * pitch * size + natural * size
    return size, lines, 0.0, needed


# -------------------------------------------------------------------------- themes
def _theme(**values):
    values.setdefault('colors', [values['bg'], values['accent'], values['accent2']])
    values.setdefault('fonts', [values['display'], values['body']])
    values.setdefault('display_bold', True)
    values.setdefault('radius', 0.0)
    values.setdefault('card_border', False)
    values.setdefault('frame', 'circle')
    values.setdefault('decor', 'none')
    values.setdefault('photo_bar', values['accent'])
    values.setdefault('mono', 'IBM Plex Mono')
    values.setdefault('variant', 'base')
    values.setdefault('surface_ink', values['ink'])
    values.setdefault('surface_muted', values['muted'])
    values.setdefault('background', None)
    values.setdefault('accent_font', None)
    values.setdefault('bg_alt', None)
    values.setdefault('on_bg_alt', None)
    return values


THEMES = [
    _theme(id='native-mono', name='Монохром', dark=False, variant='base',
           description='Универсальный строгий стиль для учёбы и защиты',
           bg='FFFFFF', surface='F3F3F1', ink='111214', muted='5B6068',
           accent='111214', accent2='8B8F96', accent_text='111214', on_accent='FFFFFF',
           line='E1E2E5', display='Manrope', body='Golos Text', radius=0, frame='circle',
           card_border=True, decor='lines', photo_bar='FFFFFF'),
    _theme(id='native-editorial', name='Редакция', dark=False, variant='editorial',
           description='Литературный стиль для гуманитарных докладов',
           bg='F5F1E8', surface='ECE5D6', ink='1F1B16', muted='6A6258',
           accent='B9482F', accent2='1F1B16', accent_text='A63F27', on_accent='FFFFFF',
           line='D8CFC0', display='Prata', body='Golos Text', display_bold=False,
           radius=0, frame='circle', decor='none', photo_bar='B9482F'),
    _theme(id='native-grid', name='Сетка', dark=False, variant='grid',
           description='Модульный стиль для инженерии и аналитики',
           bg='FFFFFF', surface='F0F4FF', ink='0D1220', muted='5A6478',
           accent='1B5BFF', accent2='0D1220', accent_text='1B5BFF', on_accent='FFFFFF',
           line='D9E0EE', display='Manrope', body='Golos Text', radius=8, frame='roundrect',
           decor='blocks', photo_bar='1B5BFF'),
    _theme(id='native-newspaper', name='Газета', dark=False, variant='newspaper',
           description='Газетная подача для истории и обществознания',
           bg='EFE6D2', surface='E6DBC2', ink='1B1610', muted='5A4E3C',
           accent='9E2B1E', accent2='1B1610', accent_text='8E2418', on_accent='F7F0DE',
           line='B3A488', display='Old Standard TT', body='PT Serif', mono='IBM Plex Mono',
           display_bold=True, radius=0, frame='rect', card_border=False, decor='none',
           photo_bar='9E2B1E', background='paper', colors=['EFE6D2', '9E2B1E', 'B3A488']),
    _theme(id='native-neon', name='Неон', dark=True, variant='neon',
           description='Яркий тёмный стиль для IT и креативных тем',
           bg='07080D', surface='10131F', ink='ECF1FF', muted='94A0C2',
           accent='FF2E88', accent2='22E1FF', accent_text='3BE8FF', on_accent='07080D',
           line='242B44', display='Unbounded', body='Manrope', mono='IBM Plex Mono',
           display_bold=True, radius=16, frame='roundrect', decor='none',
           photo_bar='FF2E88', background='neon', colors=['07080D', 'FF2E88', '22E1FF']),
    _theme(id='native-poster', name='Афиша', dark=False, variant='poster',
           description='Плакатный стиль для смелых публичных выступлений',
           bg='F2EFE6', surface='0E0E0E', surface_ink='F3F0E7', surface_muted='CFC9BB',
           ink='0E0E0E', muted='54514A', accent='FF3B00', accent2='0E0E0E',
           accent_text='C42B00', on_accent='0E0E0E', line='0E0E0E',
           display='Oswald', body='Manrope', mono='IBM Plex Mono', display_bold=True,
           radius=0, frame='rect', decor='none', photo_bar='FF3B00', background=None,
           bg_alt='0E0E0E', on_bg_alt='F2EFE6', colors=['F2EFE6', 'FF3B00', '0E0E0E']),
    _theme(id='native-magazine', name='Журнал', dark=False, variant='magazine',
           description='Журнальная подача для искусства и медиа',
           bg='FAF7F2', surface='F1ECE3', ink='1A1A1A', muted='6E6659',
           accent='0F4D3A', accent2='C7A15A', accent_text='0F4D3A', on_accent='F7F5F0',
           line='E0D9CC', display='Yeseva One', body='Manrope', accent_font='Bad Script',
           mono='IBM Plex Mono', display_bold=False, radius=0, frame='rect',
           decor='none', photo_bar='C7A15A', background=None, colors=['FAF7F2', '0F4D3A', 'C7A15A']),
    _theme(id='native-blueprint', name='Чертёж', dark=False, variant='blueprint',
           description='Чертёж для техники, архитектуры и науки',
           bg='F7F6F1', surface='EFEDE6', surface_ink='101010', surface_muted='4E4B44',
           ink='101010', muted='55514A', accent='D5372A', accent2='101010',
           accent_text='B7271C', on_accent='FFFFFF', line='CFCBC2',
           display='IBM Plex Mono', body='Golos Text', mono='IBM Plex Mono',
           display_bold=True, radius=0, frame='rect', decor='none',
           photo_bar='D5372A', background='grid', colors=['F7F6F1', 'D5372A', '101010']),
    _theme(id='native-cinema', name='Кино', dark=True, variant='cinema',
           description='Кинематографичный стиль для историй и защиты проекта',
           bg='0B0B0F', surface='16161C', surface_ink='F5F1E8', surface_muted='B7B0A2',
           ink='F5F1E8', muted='A9A294', accent='E8B04A', accent2='C9A25A',
           accent_text='E8B04A', on_accent='14100A', line='2A2820',
           display='Unbounded', body='Manrope', mono='IBM Plex Mono', display_bold=False,
           radius=2, frame='rect', decor='none', photo_bar='E8B04A', background=None,
           colors=['0B0B0F', 'E8B04A', 'F5F1E8']),
    _theme(id='native-swiss', name='Свисс', dark=False, variant='swiss',
           description='Строгая типографика для бизнеса и дизайна',
           bg='F2F2EE', surface='E6E6E0', surface_ink='0B0B0B', surface_muted='3D3D3A',
           ink='0B0B0B', muted='4F4F4A', accent='E5341F', accent2='0B0B0B',
           accent_text='C2280F', on_accent='FFFFFF', line='C9C9C1',
           display='Golos Text', body='Golos Text', mono='IBM Plex Mono', display_bold=True,
           radius=0, frame='rect', decor='none', photo_bar='E5341F', background=None,
           colors=['F2F2EE', 'E5341F', '0B0B0B']),
    _theme(id='native-atlas', name='Атлас', dark=False, variant='atlas',
           description='Мягкая геометрия для экологии и городских тем',
           bg='F4EFE3', surface='EAE3D2', surface_ink='12241D', surface_muted='4E5B52',
           ink='12241D', muted='4E5B52', accent='1E6A50', accent2='D9553A',
           accent_text='1A5C46', on_accent='F7F3E9', line='CFC5AE',
           display='PT Serif', body='Manrope', mono='IBM Plex Mono', display_bold=True,
           radius=24, frame='roundrect', decor='none', photo_bar='1E6A50', background=None,
           colors=['F4EFE3', '1E6A50', 'D9553A']),
]
BY_ID = {theme['id']: theme for theme in THEMES}


# ------------------------------------------------------------------- layout cards
BODY_CYCLE = ['split_photo', 'cards', 'photo_full', 'stats', 'photo_circle', 'steps',
              'compare', 'photo_bleed_left', 'quote', 'bullets', 'statement', 'section']
LAYOUT_IDS = ['cover'] + BODY_CYCLE + ['closing']
IMAGE_LAYOUTS = {'cover', 'split_photo', 'photo_bleed_left', 'photo_circle', 'photo_full', 'section'}
PREVIEW_SLIDES = len(LAYOUT_IDS)


def catalog():
    return [{
        'id': theme['id'], 'name': theme['name'], 'description': theme['description'],
        'tags': ['Готовый дизайн', f'{PREVIEW_SLIDES} макетов'],
        'colors': list(theme['colors']), 'fonts': list(theme['fonts']),
        'image_frames': len(IMAGE_LAYOUTS), 'preview_count': PREVIEW_SLIDES,
        'preview_format': 'webp', 'preview_width': 1280, 'preview_height': 720,
    } for theme in THEMES]


def is_native(settings):
    return settings.get('presentation_template') in BY_ID


def theme_for(settings):
    value = (settings or {}).get('presentation_template')
    if value not in BY_ID:
        raise ValueError('unknown_native_template')
    return BY_ID[value]


# ---------------------------------------------------------------------- color utils
def _rgb(value):
    value = str(value).lstrip('#')
    return RGBColor(int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))


def blend(foreground, background, amount):
    """Mix *amount* of foreground into background, both hex without '#'."""
    fg = [int(str(foreground).lstrip('#')[i:i + 2], 16) for i in (0, 2, 4)]
    bg = [int(str(background).lstrip('#')[i:i + 2], 16) for i in (0, 2, 4)]
    mixed = [round(b + (f - b) * amount) for f, b in zip(fg, bg)]
    return ''.join(f'{max(0, min(255, c)):02X}' for c in mixed)


# --------------------------------------------------------------------------- icons
@lru_cache(maxsize=1)
def _icons():
    return json.loads(ICONS_FILE.read_text())


ICON_CHOICES = ['target', 'sparkles', 'layers', 'circle-check', 'check', 'chart-no-axes-combined',
                'lightbulb', 'workflow', 'arrow-up-right', 'leaf', 'compass', 'zap', 'globe', 'move-up-right']
_CARD_ICONS = ['target', 'layers', 'compass', 'sparkles', 'workflow', 'lightbulb',
               'chart-no-axes-combined', 'circle-check']


# ------------------------------------------------------------------------- imagery
def _cover_jpeg(data, width_pt, height_pt, limit=1400):
    """Centre-crop to the frame ratio and re-encode: never stretch a picture."""
    from PIL import Image, ImageOps
    try:
        with Image.open(io.BytesIO(data)) as original:
            if original.width * original.height > 40_000_000 or min(original.size) < 64:
                raise ValueError('invalid_image_dimensions')
            original.load()
            image = ImageOps.exif_transpose(original).convert('RGB')
    except (OSError, Image.DecompressionBombError) as exc:
        raise ValueError('invalid_image') from exc
    ratio = width_pt / height_pt
    w, h = image.size
    if abs(w / h - ratio) > 0.005:
        if w / h > ratio:
            new_w = max(1, round(h * ratio))
            left = (w - new_w) // 2
            image = image.crop((left, 0, left + new_w, h))
        else:
            new_h = max(1, round(w / ratio))
            top = (h - new_h) // 2
            image = image.crop((0, top, w, top + new_h))
    if max(image.size) > limit:
        image.thumbnail((limit, limit), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    image.save(out, 'JPEG', quality=88, optimize=True)
    return out.getvalue()


def _decor_panel(width_pt, height_pt, theme):
    """Palette artwork used when a layout has no generated photo (previews, no-image runs)."""
    from PIL import Image, ImageDraw
    width, height = 640, max(200, round(640 * height_pt / width_pt))
    base = theme['surface'] if not theme['dark'] else blend(theme['accent'], theme['bg'], 0.30)
    image = Image.new('RGB', (width, height), '#' + base)
    draw = ImageDraw.Draw(image)
    draw.ellipse([width * 0.55, -height * 0.2, width * 1.15, height * 0.75], fill='#' + blend(theme['accent'], base, 0.55))
    draw.ellipse([-width * 0.15, height * 0.55, width * 0.45, height * 1.25], fill='#' + blend(theme['accent2'], base, 0.45))
    draw.ellipse([width * 0.62, height * 0.55, width * 0.78, height * 0.55 + width * 0.16], fill='#' + theme['accent'])
    draw.rectangle([width * 0.12, height * 0.16, width * 0.12 + width * 0.2, height * 0.16 + 3], fill='#' + theme['accent2'])
    out = io.BytesIO()
    image.save(out, 'JPEG', quality=88)
    return out.getvalue()


# -------------------------------------------------------------------------- canvas
class Canvas:
    """Thin drawing facade: every primitive stays inside its requested box."""

    def __init__(self, slide, theme):
        self.slide, self.theme = slide, theme

    @staticmethod
    def _plain(shape):
        style = shape._element.find(qn('p:style'))
        if style is not None:
            shape._element.remove(style)
        shape.shadow.inherit = False
        sp_pr = shape._element.spPr
        if sp_pr.find(qn('a:effectLst')) is None:
            sp_pr.append(OxmlElement('a:effectLst'))

    @staticmethod
    def _line_alpha(shape, alpha):
        if alpha >= 0.999:
            return
        ln = shape.line._get_or_add_ln()
        fill = ln.find(qn('a:solidFill'))
        if fill is not None and len(fill):
            node = OxmlElement('a:alpha')
            node.set('val', str(int(max(0.0, min(1.0, alpha)) * 100000)))
            fill[0].append(node)

    def rect(self, x, y, w, h, color, *, radius=0.0, alpha=1.0, line=None, line_w=1.0, line_alpha=1.0):
        shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius > 0 else MSO_SHAPE.RECTANGLE
        shape = self.slide.shapes.add_shape(shape_type, Pt(x), Pt(y), Pt(max(w, 0.2)), Pt(max(h, 0.2)))
        self._plain(shape)
        if radius > 0:
            try:
                shape.adjustments[0] = min(0.5, radius / max(0.2, min(w, h)))
            except (IndexError, ValueError):
                pass
        self._fill(shape, color, alpha)
        if line:
            shape.line.color.rgb = _rgb(line)
            shape.line.width = Pt(line_w)
            self._line_alpha(shape, line_alpha)
        else:
            shape.line.fill.background()
        return shape

    def line(self, x1, y1, x2, y2, color, *, width=1.0, alpha=1.0):
        shape = self.slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Pt(x1), Pt(y1), Pt(x2), Pt(y2))
        shape.line.color.rgb = _rgb(color)
        shape.line.width = Pt(width)
        self._line_alpha(shape, alpha)
        return shape

    def _freeform_shape(self, points):
        builder = self.slide.shapes.build_freeform(Pt(points[0][0]), Pt(points[0][1]))
        builder.add_line_segments([(Pt(px), Pt(py)) for px, py in points[1:]], close=True)
        shape = builder.convert_to_shape()
        self._plain(shape)
        return shape

    def freeform(self, points, color, *, alpha=1.0, line=None, line_w=1.0, line_alpha=1.0):
        shape = self._freeform_shape(points)
        self._fill(shape, color, alpha)
        if line:
            shape.line.color.rgb = _rgb(line)
            shape.line.width = Pt(line_w)
            self._line_alpha(shape, line_alpha)
        else:
            shape.line.fill.background()
        return shape

    def polyline(self, points, color, *, width=1.5, alpha=1.0):
        builder = self.slide.shapes.build_freeform(Pt(points[0][0]), Pt(points[0][1]))
        builder.add_line_segments([(Pt(px), Pt(py)) for px, py in points[1:]], close=False)
        shape = builder.convert_to_shape()
        self._plain(shape)
        shape.fill.background()
        shape.line.color.rgb = _rgb(color)
        shape.line.width = Pt(width)
        self._line_alpha(shape, alpha)
        return shape

    def image_shape(self, points, data, *, line=None, line_w=1.4, line_alpha=1.0, mask_fallback=None):
        """Clip an image to an arbitrary closed vector contour (freeform picture fill)."""
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
        w, h = max(1.0, x1 - x0), max(1.0, y1 - y0)
        payload = _cover_jpeg(data, w, h) if data else _decor_panel(w, h, self.theme)
        _image_part, rid = self.slide.part.get_or_add_image_part(io.BytesIO(payload))
        shape = self._freeform_shape(points)
        sp_pr = shape._element.spPr
        for tag in ('a:noFill', 'a:solidFill', 'a:gradFill', 'a:pattFill', 'a:blipFill'):
            for node in sp_pr.findall(qn(tag)):
                sp_pr.remove(node)
        blip_fill = OxmlElement('a:blipFill')
        blip_fill.set('rotWithShape', '1')
        blip = OxmlElement('a:blip')
        blip.set(qn('r:embed'), rid)
        blip_fill.append(blip)
        stretch = OxmlElement('a:stretch')
        stretch.append(OxmlElement('a:fillRect'))
        blip_fill.append(stretch)
        ln = sp_pr.find(qn('a:ln'))
        if ln is not None:
            ln.addprevious(blip_fill)
        else:
            sp_pr.append(blip_fill)
        if line:
            shape.line.color.rgb = _rgb(line)
            shape.line.width = Pt(line_w)
            self._line_alpha(shape, line_alpha)
        else:
            shape.line.fill.background()
        return shape

    def ellipse(self, x, y, diameter, color, *, alpha=1.0, line=None, line_w=1.2, line_alpha=1.0):
        shape = self.slide.shapes.add_shape(MSO_SHAPE.OVAL, Pt(x), Pt(y), Pt(max(diameter, 0.2)), Pt(max(diameter, 0.2)))
        self._plain(shape)
        self._fill(shape, color, alpha)
        if line:
            shape.line.color.rgb = _rgb(line)
            shape.line.width = Pt(line_w)
            self._line_alpha(shape, line_alpha)
        else:
            shape.line.fill.background()
        return shape

    @staticmethod
    def _fill(shape, color, alpha):
        if color is None:
            shape.fill.background()
            return
        shape.fill.solid()
        shape.fill.fore_color.rgb = _rgb(color)
        if alpha < 0.999:
            fill = shape._element.spPr.find(qn('a:solidFill'))
            if fill is not None and len(fill):
                node = OxmlElement('a:alpha')
                node.set('val', str(int(max(0.0, min(1.0, alpha)) * 100000)))
                fill[0].append(node)

    def image(self, x, y, w, h, data, *, mask='rect', radius=0.0):
        payload = _cover_jpeg(data, w, h) if data else _decor_panel(w, h, self.theme)
        pic = self.slide.shapes.add_picture(io.BytesIO(payload), Pt(x), Pt(y), Pt(w), Pt(h))
        geom = pic._element.spPr.find(qn('a:prstGeom'))
        if geom is not None and mask in ('circle', 'roundrect'):
            if mask == 'circle':
                geom.set('prst', 'ellipse')
            else:
                geom.set('prst', 'roundRect')
                av = geom.find(qn('a:avLst'))
                if av is None:
                    av = ET.SubElement(geom, qn('a:avLst'))
                for child in list(av):
                    av.remove(child)
                gd = ET.SubElement(av, qn('a:gd'))
                gd.set('name', 'adj')
                gd.set('fmla', f'val {int(min(0.5, radius / max(0.5, min(w, h))) * 100000)}')
        return pic

    def icon(self, name, x, y, size, color, stroke=1.6):
        paths = _icons().get(name) or _icons().get('target') or []
        for path in paths:
            if not path or len(path) < 2:
                continue
            builder = self.slide.shapes.build_freeform(path[0][0], path[0][1], scale=Pt(size) / 24.0)
            builder.add_line_segments([tuple(point) for point in path[1:]], close=False)
            shape = builder.convert_to_shape(origin_x=Pt(x), origin_y=Pt(y))
            self._plain(shape)
            shape.fill.background()
            shape.line.color.rgb = _rgb(color)
            shape.line.width = Pt(stroke)
            shape.line._get_or_add_ln().set('cap', 'rnd')

    @staticmethod
    def _write_textbox(slide, x, y, w, h, lines, family, bold, size, pitch, color, align, anchor):
        box = slide.shapes.add_textbox(Pt(x), Pt(y), Pt(w), Pt(h))
        frame = box.text_frame
        frame.word_wrap = False
        frame.auto_size = MSO_AUTO_SIZE.NONE
        frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
        frame.vertical_anchor = {'t': MSO_ANCHOR.TOP, 'm': MSO_ANCHOR.MIDDLE, 'b': MSO_ANCHOR.BOTTOM}[anchor]
        for index, line in enumerate(lines):
            paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
            paragraph.alignment = {'l': PP_ALIGN.LEFT, 'c': PP_ALIGN.CENTER, 'r': PP_ALIGN.RIGHT}[align]
            paragraph.line_spacing = Pt(round(pitch * size, 2))
            paragraph.space_before = Pt(0)
            paragraph.space_after = Pt(0)
            run = paragraph.add_run()
            run.text = line
            run.font.name = family
            run.font.size = Pt(round(size, 2))
            run.font.bold = bool(bold) and family not in REGULAR_ONLY
            run.font.color.rgb = _rgb(color)
        return box

    def fit_group(self, texts, width, height, *, family, bold, size_max, size_min, pitch, anchor='t'):
        """Common font size for a list of equally sized blocks (cards, steps, lists)."""
        natural = natural_height(family, bold)
        for size in _candidate_sizes(size_max, size_min):
            results = []
            ok = True
            for value in texts:
                lines = wrap_text(value, family, bold, size, width * 0.97)
                if not lines or any(not line for line in lines):
                    ok = False
                    break
                needed = (len(lines) - 1) * pitch * size + natural * size
                bleed = max(0.0, (natural - pitch) * size / 2.0) if anchor == 't' else 0.0
                if bleed + needed > height + 0.05:
                    ok = False
                    break
                results.append((size, lines, bleed, needed))
            if ok:
                return results
        size = HARD_FLOOR
        results = []
        for value in texts:
            lines = wrap_text(value, family, bold, size, width * 0.97)
            results.append((size, lines, 0.0, (len(lines) - 1) * pitch * size + natural * size))
        return results

    def text(self, x, y, w, h, value, *, font, bold=False, size_max, size_min, color,
             pitch=1.35, align='l', anchor='t', upper=False):
        value = re.sub(r'\s+', ' ', str(value or '')).strip()
        if not value:
            return 0.0
        if upper:
            value = value.upper()
        size, lines, bleed, needed = fit_block(value, w, h, font, bold, size_max, size_min, pitch, anchor)
        if anchor == 't':
            self._write_textbox(self.slide, x, y + bleed, w, max(1.0, h - bleed), lines, font, bold,
                                size, pitch, color, align, anchor)
        else:
            self._write_textbox(self.slide, x, y, w, h, lines, font, bold, size, pitch, color, align, anchor)
        return needed

    def label(self, x, y, w, h, value, *, font, bold=False, size_max, size_min, color,
              pitch=1.15, align='l', anchor='t', upper=False):
        return self.text(x, y, w, h, value, font=font, bold=bold, size_max=size_max, size_min=size_min,
                         color=color, pitch=pitch, align=align, anchor=anchor, upper=upper)

    def decor(self):
        t = self.theme
        kind = t['decor']
        if kind == 'glow':
            self.ellipse(660, 0, 300, t['accent'], alpha=0.12)
            self.ellipse(0, 320, 220, t['accent2'], alpha=0.07)
        elif kind == 'blocks':
            self.rect(892, 44, 10, 10, t['accent'])
            self.rect(876, 44, 10, 10, None, line=t['accent'], line_w=1.0)
        elif kind == 'halos':
            self.ellipse(740, 0, 220, None, line=t['accent'], line_w=1.0)
            self.ellipse(680, 0, 280, t['accent'], alpha=0.06)
        elif kind == 'lines':
            self.rect(876, 44, 24, 3, t['accent'])

    def page_number(self, number, color, *, x=848, align='r'):
        self.label(x, 508, 52, 14, number, font=self.theme['mono'], size_max=9.5, size_min=9,
                   color=color, pitch=1.1, align=align)

    def backdrop(self):
        """Procedural grain/paper/grid texture behind the slide (themed variants)."""
        kind = self.theme.get('background')
        if not kind:
            return
        pic = self.slide.shapes.add_picture(io.BytesIO(_texture(kind, self.theme['id'])), 0, 0, Pt(W), Pt(H))
        tree = self.slide.shapes._spTree
        tree.remove(pic._element)
        tree.insert(2, pic._element)


def _set_background(slide, color):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = _rgb(color)


@lru_cache(maxsize=8)
def _texture(kind, theme_id):
    """Procedural background textures (grain, paper fibres, neon haze, blueprint grid)."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    theme = BY_ID[theme_id]
    wpx, hpx = 1280, 720
    rng = np.random.default_rng(seed=1000 + sum(ord(c) for c in theme_id))
    yy, xx = np.mgrid[0:hpx, 0:wpx].astype(np.float32)
    u, v = xx / wpx, yy / hpx

    def rgb(value):
        value = str(value).lstrip('#')
        return np.array([int(value[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float32)

    base = rgb(theme['bg'])
    if kind == 'paper':
        img = np.tile(base, (hpx, wpx, 1))
        low = rng.normal(0, 1, (18, 32)).astype(np.float32)
        low_img = Image.fromarray(((low - low.min()) / (low.max() - low.min()) * 255).astype(np.uint8), 'L')
        low_arr = np.asarray(low_img.resize((wpx, hpx), Image.Resampling.BICUBIC).filter(ImageFilter.GaussianBlur(8)),
                             dtype=np.float32) / 255.0 - 0.5
        img += low_arr[..., None] * 13.0
        img += rng.normal(0, 3.4, (hpx, wpx, 1)).astype(np.float32)
        vign = np.clip(1.0 - ((u - 0.5) ** 2 + (v - 0.5) ** 2) * 0.6, 0, 1)
        img *= (0.93 + 0.08 * vign[..., None])
        image = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), 'RGB')
        draw = ImageDraw.Draw(image, 'RGBA')
        for _ in range(110):
            x0 = int(rng.integers(0, wpx)); y0 = int(rng.integers(0, hpx))
            length = int(rng.integers(18, 110)); angle = rng.uniform(-0.4, 0.4)
            x1 = int(x0 + length * np.cos(angle)); y1 = int(y0 + length * np.sin(angle))
            shade = int(rng.integers(140, 215))
            draw.line([(x0, y0), (x1, y1)], fill=(shade, shade - 25, shade - 70, 22), width=1)
        img = np.asarray(image, dtype=np.float32)
    elif kind == 'neon':
        pink, cyan = rgb(theme['accent']), rgb(theme['accent2'])
        g1 = np.exp(-(((u - 0.82) ** 2 + (v - 0.12) ** 2) / 0.055))
        g2 = np.exp(-(((u - 0.08) ** 2 + (v - 0.86) ** 2) / 0.08))
        g3 = np.exp(-(((u - 0.5) ** 2 + (v - 0.5) ** 2) / 0.35))
        img = np.tile(base, (hpx, wpx, 1))
        img += pink[None, None, :] * (g1 * 0.17)[..., None] + cyan[None, None, :] * (g2 * 0.14)[..., None]
        img += np.array([38, 46, 88], np.float32)[None, None, :] * (g3 * 0.10)[..., None]
        img += rng.normal(0, 5.0, (hpx, wpx, 1)).astype(np.float32)
        img += (np.sin(yy * 2.35) * 1.4)[..., None]
    elif kind == 'grid':
        img = np.tile(base, (hpx, wpx, 1))
        minor, major = rgb(theme['line']), rgb(theme.get('accent2') or theme['accent'])
        for x in range(0, wpx, 40):
            colour, amount = (major, 0.22) if x % 160 == 0 else (minor, 0.45)
            img[:, x:x + 1, :] = img[:, x:x + 1, :] * (1 - amount) + colour * amount
        for y in range(0, hpx, 40):
            colour, amount = (major, 0.22) if y % 160 == 0 else (minor, 0.45)
            img[y:y + 1, :, :] = img[y:y + 1, :, :] * (1 - amount) + colour * amount
        img += rng.normal(0, 1.3, (hpx, wpx, 1)).astype(np.float32)
    else:
        img = np.tile(base, (hpx, wpx, 1)) + rng.normal(0, 1.5, (hpx, wpx, 1)).astype(np.float32)
    out = io.BytesIO()
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), 'RGB').save(out, 'JPEG', quality=90, optimize=True)
    return out.getvalue()


# ---------------------------------------------------------------- text contracts
def _f(limit, hint):
    return {'max_chars': limit, 'hint': hint}


CONTRACTS = {
    'cover': {
        'title': _f(64, 'название презентации по теме работы'),
        'subtitle': _f(180, 'пояснение: о чём доклад и его главная мысль, одно-два предложения'),
    },
    'closing': {
        'title': _f(52, 'заголовок финала: «Выводы» или «Спасибо за внимание»'),
        'subtitle': _f(150, 'короткое завершение, одно предложение'),
        'bullets': {'count': 3, 'min': 2, 'max': 4, 'each': _f(96, 'ключевой вывод по теме')},
    },
    'section': {
        'title': _f(70, 'название раздела или крупная мысль'),
        'subtitle': _f(150, 'одно предложение о том, что будет в этом разделе'),
    },
    'statement': {
        'title': _f(86, 'главный тезис слайда одним утверждением'),
        'text': _f(330, 'пояснение к тезису: два-три законченных предложения с фактами'),
    },
    'bullets': {
        'title': _f(64, 'заголовок слайда'),
        'lead': _f(160, 'вводная фраза к списку, одно предложение'),
        'bullets': {'count': 4, 'min': 3, 'max': 5, 'each': _f(96, 'законченный тезис, не одно слово')},
    },
    'split_photo': {
        'title': _f(62, 'заголовок слайда'),
        'text': _f(360, 'основной текст: два-три законченных предложения с фактами'),
    },
    'photo_bleed_left': {
        'title': _f(62, 'заголовок слайда'),
        'text': _f(360, 'основной текст: два-три законченных предложения с фактами'),
    },
    'photo_circle': {
        'title': _f(58, 'заголовок слайда'),
        'text': _f(330, 'основной текст: два-три законченных предложения с фактами'),
    },
    'photo_full': {
        'title': _f(58, 'крупная мысль слайда, короткий заголовок'),
        'subtitle': _f(130, 'короткое пояснение под заголовком'),
    },
    'cards': {
        'title': _f(64, 'заголовок слайда'),
        'cards': {'count': 3, 'min': 2, 'max': 4, 'hint': 'две–четыре карточки с разными смыслами', 'item': {
            'title': _f(26, 'название карточки, 1–3 слова'),
            'text': _f(88, 'раскрытие пункта, одно-два предложения'),
            'icon': {'choices': ICON_CHOICES, 'hint': 'имя иконки из списка, подходящей смыслу'},
        }},
    },
    'stats': {
        'title': _f(64, 'заголовок слайда'),
        'metrics': {'count': 3, 'min': 2, 'max': 4, 'hint': 'два–четыре показателя', 'item': {
            'value': _f(10, 'число или короткое обозначение (например 3, XVI, 40%) — только если оно следует из плана, темы или счёта пунктов'),
            'label': _f(54, 'что означает показатель, короткая подпись'),
        }},
    },
    'steps': {
        'title': _f(64, 'заголовок слайда'),
        'steps': {'count': 3, 'min': 2, 'max': 4, 'hint': 'три–четыре шага по порядку', 'item': {
            'title': _f(26, 'короткое название шага'),
            'text': _f(88, 'что происходит на шаге, одно-два предложения'),
        }},
    },
    'quote': {
        'title': _f(40, 'короткая рубрика над цитатой, например «Главная мысль»'),
        'text': _f(170, 'сильная мысль слайда, можно как цитата'),
        'source': _f(46, 'короткая подпись-атрибуция: чья это мысль или источник; не пиши «вывод по разделу»'),
    },
    'compare': {
        'title': _f(64, 'заголовок слайда'),
        'left': {'title': _f(22, 'название левой колонки'), 'items': {'count': 3, 'min': 2, 'max': 3, 'each': _f(72, 'пункт')}},
        'right': {'title': _f(22, 'название правой колонки'), 'items': {'count': 3, 'min': 2, 'max': 3, 'each': _f(72, 'пункт')}},
    },
}

IMAGE_HINTS = {
    'cover': 'обложка: вертикальный кадр 2:3 во всю высоту справа от заголовка',
    'split_photo': 'вертикальный кадр 2:3 во всю высоту справа от текста',
    'photo_bleed_left': 'вертикальный кадр 2:3 во всю высоту слева от текста',
    'photo_circle': 'кадр 1:1 в круглой рамке справа от текста',
    'photo_full': 'широкий кадр 16:9 на весь слайд, поверх него тёмная подложка и заголовок',
    'section': 'широкий тематический кадр 16:9 для слайда-раздела',
}

IMAGE_SIZES = {
    'cover': ('1024x1536', '2:3'),
    'split_photo': ('1024x1536', '2:3'),
    'photo_bleed_left': ('1024x1536', '2:3'),
    'photo_circle': ('1024x1024', '1:1'),
    'photo_full': ('1536x864', '16:9'),
    'section': ('1536x864', '16:9'),
}


def _variant_name(theme):
    return theme.get('variant') or 'base'


def image_spec(theme, kind):
    """(size, aspect_ratio, hint) of the photo slot for a layout in this theme."""
    if _variant_name(theme) != 'base':
        from . import deck_variants
        spec = deck_variants.IMAGE_SPECS.get((theme['variant'], kind))
        if spec:
            _check_image_spec(spec)
            return spec
    size, ratio = IMAGE_SIZES[kind]
    return size, ratio, IMAGE_HINTS.get(kind, '')


def _check_image_spec(spec):
    from .presentations import IMAGE_SIZE_RATIOS
    size, ratio = spec[0], spec[1]
    if IMAGE_SIZE_RATIOS.get(size) != ratio:
        raise ValueError('native_image_spec_invalid')


def slide_background(theme, kind):
    if _variant_name(theme) != 'base':
        from . import deck_variants
        return deck_variants.background_color(theme, kind)
    return theme['surface'] if kind == 'section' else theme['bg']


def renderers_for(theme):
    if _variant_name(theme) != 'base':
        from . import deck_variants
        return deck_variants.RENDERERS[theme['variant']]
    return RENDERERS


def _image_budget(settings):
    configured = max(0, int(cfg.PRESENTATION_IMAGE_BUDGET))
    limit = (settings or {}).get('image_limit')
    if isinstance(limit, int) and limit >= 0:
        return min(configured, limit)
    return configured


def select_layouts(settings, plan=None):
    theme = theme_for(settings)
    count = max(2, int(settings.get('pages') or 10))
    budget = _image_budget(settings)
    results = []

    variant = _variant_name(theme)
    extra_images = set()
    if variant != 'base':
        from . import deck_variants
        extra_images = {kind for (variant_key, kind) in deck_variants.IMAGE_SPECS if variant_key == variant}
    if variant == 'blueprint' and budget > 0:
        budget -= 1  # reserved for the shared theme illustration of the blueprint template

    def needs_image(kind):
        return kind in IMAGE_LAYOUTS or kind in extra_images

    def add(kind, role, with_image):
        slot = None
        hint = ''
        if with_image:
            size, ratio, hint = image_spec(theme, kind)
            slot = {'id': 'photo', 'size': size, 'aspect_ratio': ratio}
        results.append({'index': len(results), 'id': kind, 'role': role, 'image_slot': slot,
                        'image_hint': hint})

    images_used = 0
    if budget > 0:
        add('cover', 'cover', True)
        images_used += 1
    else:
        add('cover', 'cover', False)
    cursor = 0
    body = count - 2
    while len(results) - 1 < body:
        kind = BODY_CYCLE[cursor % len(BODY_CYCLE)]
        cursor += 1
        wants_image = needs_image(kind)
        if wants_image and images_used >= budget:
            continue
        if results[-1]['id'] == kind:
            continue
        if wants_image:
            images_used += 1
        add(kind, 'body', wants_image)
    add('closing', 'closing', False)
    for index, item in enumerate(results):
        item['index'] = index
    return results


def wants_theme_art(settings):
    theme = theme_for(settings)
    return _variant_name(theme) == 'blueprint' and _image_budget(settings) > 0


def theme_art_prompt(doc):
    topic = (getattr(doc, 'topic', '') or '').strip()
    subject = ((getattr(doc, 'settings', None) or {}).get('subject') or '').strip()
    subject_part = f' Subject area: {subject}.' if subject else ''
    return ('Minimal 2D vector line-art illustration for a technical blueprint slide. '
            f'Theme of the presentation: {topic}.{subject_part} '
            'One clear central symbol or simple iconic scene that directly represents this theme '
            '(for example: an anatomical tooth for dentistry, a bridge for bridge construction, '
            'a city plan for urban studies, a microchip for IT). '
            'Thin uniform off-white strokes, a few bold red accent strokes, solid near-black background '
            '#111111, flat schematic drafting / geometric icon style, centered composition with generous '
            'empty margin around the symbol, no frame, no border, no shading, no gradients, '
            'no photographic texture.')


def image_tasks(settings, plan=None):
    theme = theme_for(settings)
    tasks = []
    for layout in select_layouts(settings, plan):
        slot = layout.get('image_slot')
        if not slot:
            continue
        hint = layout.get('image_hint') or image_spec(theme, layout['id'])[2]
        tasks.append({'key': f'image_{len(tasks) + 1}', 'slide_index': layout['index'],
                      'slot_id': slot['id'], 'size': slot['size'], 'aspect_ratio': slot['aspect_ratio'],
                      'prompt_hint': hint})
    if wants_theme_art(settings):
        tasks.append({'key': 'image_theme', 'slide_index': None, 'slot_id': 'theme',
                      'size': '1024x1024', 'aspect_ratio': '1:1',
                      'prompt_hint': 'тематическая векторная иллюстрация по теме презентации'})
    return tasks


def prompt_contract(layout):
    kind = layout['id']
    contract = {'layout': kind, 'role': layout['role'], 'content': CONTRACTS[kind]}
    slot = layout.get('image_slot')
    if slot:
        contract['image'] = {'aspect_ratio': slot['aspect_ratio'], 'max_chars': 420,
                             'hint': layout.get('image_hint') or IMAGE_HINTS.get(kind, '')}
    else:
        contract['image'] = None
    return contract


def pipeline(plan, settings):
    count = settings['pages']
    tasks = image_tasks(settings, plan)
    text_weight = 20 if tasks else 75
    speech = bool((settings or {}).get('include_speech'))
    tail = [('validation', 'Проверка слайдов', 5), ('pptx', 'Сохранение PowerPoint', 10)]
    if speech:
        tail.append(('speech', 'План рассказа', 5))
    tail.append(('pdf', 'Сохранение PDF', 5 if speech else 10))
    return ([(f'slide_{i + 1}', f'Текст слайда {i + 1}', text_weight / count) for i in range(count)] +
            [(t['key'], f'Изображение {n + 1} из {len(tasks)}', 55 / len(tasks)) for n, t in enumerate(tasks)] +
            tail)


# ------------------------------------------------------------------- content input
def _clean(value):
    if value is None:
        return ''
    if not isinstance(value, str):
        value = str(value)
    value = value.replace('\u00a0', ' ').replace('\r', ' ')
    value = re.sub(r'\s+', ' ', value).strip()
    value = re.sub(r'^[•·\-\u2013\u2014\*]+\s*', '', value)
    value = re.sub(r'^\d{1,2}[.)]\s+', '', value)
    value = value.strip(' "«»')
    if any(ord(ch) < 32 for ch in value):
        raise ValueError('native_slot_mismatch')
    return value


def _hard(limit):
    return int(limit * 1.6) + 24


def _field(raw, key, limit, fallback=''):
    value = _clean(raw.get(key) if isinstance(raw, dict) else '')
    if not value:
        value = _clean(fallback)
    if len(value) > _hard(limit):
        raise ValueError('native_text_budget')
    return value


def _entries(raw, key, spec, required, *, title_limit, text_limit=None):
    entries = raw.get(key) if isinstance(raw, dict) else None
    out = []
    if isinstance(entries, list):
        for entry in entries[:spec.get('max', spec['count'])]:
            if not isinstance(entry, dict):
                continue
            title = _clean(entry.get('title'))
            if len(title) > _hard(title_limit):
                raise ValueError('native_text_budget')
            item = {'title': title}
            if text_limit is not None:
                text = _clean(entry.get('text'))
                if len(text) > _hard(text_limit):
                    raise ValueError('native_text_budget')
                item['text'] = text
            if 'icon' in spec.get('item', {}):
                icon = str(entry.get('icon') or '').strip().casefold().replace('_', '-')
                item['icon'] = icon if icon in ICON_CHOICES else ''
            if item.get('title') or item.get('text'):
                out.append(item)
    if len(out) < required:
        raise ValueError('native_slot_mismatch')
    return out


def _quote_source(value):
    """Drop generic captions like «Вывод по разделу»: only a real attribution stays."""
    text = _clean(value)
    key = re.sub(r'[\s.,:;!—–\-]+', ' ', text.casefold()).strip()
    if not key or re.fullmatch(r'(вывод(ы)?( по (разделу|теме|слайду|докладу))?|итог(и|овый вывод)?|заключение|общий вывод|главный вывод|резюме)', key):
        return ''
    return text


def _normalize(raw, layout, approved):
    kind = layout['id']
    approved = approved or {}
    fallback_title = _clean(approved.get('title'))
    fallback_sub = _clean(approved.get('subtitle'))
    if not isinstance(raw, dict):
        raw = {}
    if kind in ('cover', 'closing', 'section'):
        content = {'title': _field(raw, 'title', CONTRACTS[kind]['title']['max_chars'], fallback_title),
                   'subtitle': _field(raw, 'subtitle', CONTRACTS[kind]['subtitle']['max_chars'], fallback_sub)}
        if not content['title']:
            raise ValueError('native_slot_mismatch')
        if kind == 'closing':
            bullets = raw.get('bullets')
            clean = []
            for value in (bullets if isinstance(bullets, list) else [])[:4]:
                text = _clean(value)
                if len(text) > _hard(CONTRACTS['closing']['bullets']['each']['max_chars']):
                    raise ValueError('native_text_budget')
                if text:
                    clean.append(text)
            if len(clean) < 2:
                raise ValueError('native_slot_mismatch')
            content['bullets'] = clean
        return content
    if kind in ('statement', 'split_photo', 'photo_bleed_left', 'photo_circle'):
        content = {'title': _field(raw, 'title', CONTRACTS[kind]['title']['max_chars'], fallback_title),
                   'text': _field(raw, 'text', CONTRACTS[kind]['text']['max_chars'], fallback_sub or fallback_title)}
        if len(content['text']) < 8:
            raise ValueError('native_slot_mismatch')
        return content
    if kind == 'photo_full':
        content = {'title': _field(raw, 'title', CONTRACTS[kind]['title']['max_chars'], fallback_title),
                   'subtitle': _field(raw, 'subtitle', CONTRACTS[kind]['subtitle']['max_chars'], fallback_sub)}
        if len(content['title']) < 3:
            raise ValueError('native_slot_mismatch')
        return content
    if kind == 'bullets':
        content = {'title': _field(raw, 'title', CONTRACTS[kind]['title']['max_chars'], fallback_title),
                   'lead': _field(raw, 'lead', CONTRACTS[kind]['lead']['max_chars'], ''),
                   'bullets': []}
        entries = raw.get('bullets') if isinstance(raw.get('bullets'), list) else []
        limit = CONTRACTS[kind]['bullets']['each']['max_chars']
        for value in entries[:5]:
            text = _clean(value)
            if len(text) > _hard(limit):
                raise ValueError('native_text_budget')
            if text:
                content['bullets'].append(text)
        if len(content['bullets']) < 3:
            raise ValueError('native_slot_mismatch')
        return content
    if kind == 'cards':
        return {'title': _field(raw, 'title', CONTRACTS[kind]['title']['max_chars'], fallback_title),
                'cards': _entries(raw, 'cards', CONTRACTS[kind]['cards'], 2, title_limit=26, text_limit=88)}
    if kind == 'steps':
        return {'title': _field(raw, 'title', CONTRACTS[kind]['title']['max_chars'], fallback_title),
                'steps': _entries(raw, 'steps', CONTRACTS[kind]['steps'], 2, title_limit=26, text_limit=88)}
    if kind == 'stats':
        raw_metrics = raw.get('metrics') if isinstance(raw.get('metrics'), list) else []
        metrics = []
        for entry in raw_metrics[:4]:
            if not isinstance(entry, dict):
                continue
            value = _clean(entry.get('value'))
            label = _clean(entry.get('label'))
            if len(value) > _hard(10) or len(label) > _hard(54):
                raise ValueError('native_text_budget')
            if value and label:
                metrics.append({'value': value, 'label': label})
        if len(metrics) < 2:
            raise ValueError('native_slot_mismatch')
        return {'title': _field(raw, 'title', CONTRACTS[kind]['title']['max_chars'], fallback_title),
                'metrics': metrics}
    if kind == 'quote':
        source = _field(raw, 'source', CONTRACTS[kind]['source']['max_chars'], '')
        content = {'title': _field(raw, 'title', CONTRACTS[kind]['title']['max_chars'], 'Главная мысль'),
                   'text': _field(raw, 'text', CONTRACTS[kind]['text']['max_chars'], fallback_title),
                   'source': _quote_source(source)}
        if len(content['text']) < 8:
            raise ValueError('native_slot_mismatch')
        return content
    if kind == 'compare':
        content = {'title': _field(raw, 'title', CONTRACTS[kind]['title']['max_chars'], fallback_title)}
        for side in ('left', 'right'):
            raw_side = raw.get(side) if isinstance(raw.get(side), dict) else {}
            items = []
            entries = raw_side.get('items') if isinstance(raw_side.get('items'), list) else []
            for value in entries[:3]:
                text = _clean(value)
                if len(text) > _hard(72):
                    raise ValueError('native_text_budget')
                if text:
                    items.append(text)
            if len(items) < 2:
                raise ValueError('native_slot_mismatch')
            content[side] = {'title': _field(raw_side, 'title', 22, 'Первое' if side == 'left' else 'Второе'),
                             'items': items}
        return content
    raise ValueError('native_slot_mismatch')


def prepare_slide_content(result, layout, approved, index, count):
    if not isinstance(result, dict):
        raise ValueError('native_slot_mismatch')
    raw = result.get('content')
    content = _normalize(raw if isinstance(raw, dict) else {}, layout, approved)
    image = _clean(result.get('image') if isinstance(result.get('image'), str) else '')
    images = {}
    if layout.get('image_slot'):
        if not 12 <= len(image) <= 800:
            raise ValueError('native_slot_mismatch')
        images['photo'] = image
    notes = _clean(result.get('notes'))[:1400]
    return {'layout': layout['id'], 'content': content, 'images': images, 'notes': notes}


def _scene_words(text):
    stop = {'photo', 'photograph', 'image', 'scene', 'composition', 'frame', 'background', 'palette', 'no',
            'letters', 'text', 'watermark', 'logo', 'style', 'isolated', 'subject', 'plain', 'uniform',
            'edges', 'essential', 'keep', 'wide', 'close', 'view', 'shot', 'illustration', 'realistic',
            'editorial', 'natural', 'light', 'contextual', 'explaining', 'slide', 'compose', 'matching',
            'template', 'away', 'composed', 'shown', 'mood', 'tone', 'place', 'main', 'center', 'original',
            'shaped', 'mask', 'clear', 'standalone', 'repeated', 'cover', 'flat', 'vector', 'source',
            'showing', 'concept', 'this', 'with', 'from', 'near', 'for', 'the', 'and'}
    return {word for word in re.findall(r'[a-zа-яё]{4,}', str(text).casefold()) if word not in stop}


def scene_conflict(prompt, previous, limit=0.8):
    current = _scene_words(prompt)
    if len(current) < 3:
        return False
    for other in previous or []:
        words = _scene_words(other)
        if len(words) < 3:
            continue
        overlap = len(current & words)
        if overlap >= 3 and overlap / min(len(current), len(words)) >= limit:
            return True
    return False


# ------------------------------------------------------------------- layout cards
def _header(c, content, *, x=60, y=64, w=840, h=86, size_max=32, size_min=19):
    t = c.theme
    if content.get('title'):
        c.rect(x, y - 18, 44, 4, t['accent'])
        c.text(x, y, w, h, content['title'], font=t['display'], bold=t['display_bold'],
               size_max=size_max, size_min=size_min, color=t['ink'], pitch=1.1)


def _cover(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    if layout.get('image_slot'):
        c.image(600, 0, 360, 540, data, mask='rect')
    else:
        c.rect(600, 0, 360, 540, t['surface'])
        c.ellipse(640, 70, 280, t['accent'], alpha=0.20)
        c.ellipse(760, 320, 190, t['accent2'], alpha=0.22)
        c.icon('sparkles', 744, 246, 44, t['accent_text'], 1.6)
    c.rect(594, 0, 6, 540, t['accent'])
    eyebrow = (meta.get('subject') or 'Презентация')[:46]
    c.rect(64, 116, 48, 4, t['accent'])
    c.text(64, 134, 476, 18, eyebrow, font=t['mono'], size_max=10.5, size_min=8.5,
           color=t['muted'], pitch=1.2, upper=True)
    c.text(64, 168, 476, 190, content['title'], font=t['display'], bold=t['display_bold'],
           size_max=44, size_min=24, color=t['ink'], pitch=1.1, anchor='b')
    c.rect(64, 372, 96, 2, t['line'])
    c.text(64, 388, 460, 86, content['subtitle'], font=t['body'], size_max=15.5, size_min=11,
           color=t['muted'], pitch=1.4)


def _closing(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.decor()
    c.rect(60, 118, 48, 4, t['accent'])
    c.text(60, 138, 640, 136, content['title'], font=t['display'], bold=t['display_bold'],
           size_max=42, size_min=24, color=t['ink'], pitch=1.1)
    if content.get('subtitle'):
        c.text(60, 286, 640, 64, content['subtitle'], font=t['body'], size_max=15.5, size_min=11,
               color=t['muted'], pitch=1.4)
    bullets = content.get('bullets') or []
    if bullets:
        top, bottom, gap = 368, 476, 8
        rows = len(bullets)
        row_h = (bottom - top - (rows - 1) * gap) / rows
        fits = c.fit_group(bullets, 760, row_h - 2, family=t['body'], bold=False, size_max=13.5,
                           size_min=10.5, pitch=1.35)
        for i, (text, fit) in enumerate(zip(bullets, fits)):
            y = top + i * (row_h + gap)
            c.icon('circle-check', 62, y + 1, 15, t['accent_text'], 1.7)
            c.text(92, y, 760, row_h, text, font=t['body'], size_max=fit[0], size_min=fit[0],
                   color=t['ink'], pitch=1.35)
    c.ellipse(776, 366, 120, t['accent'], alpha=0.10)


def _section(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(180, 48, 600, 14, 'РАЗДЕЛ', font=t['mono'], size_max=9.5, size_min=9,
           color=t['muted'], pitch=1.2, align='c')
    c.rect(456, 70, 48, 4, t['accent'])
    c.text(120, 86, 720, 112, content['title'], font=t['display'], bold=t['display_bold'],
           size_max=40, size_min=22, color=t['ink'], pitch=1.1, align='c')
    c.text(180, 208, 600, 62, content['subtitle'], font=t['body'], size_max=16, size_min=11,
           color=t['muted'], pitch=1.4, align='c')
    if layout.get('image_slot') or data:
        c.rect(60, 292, 840, 188, None, line=t['line'], line_w=1.0)
        c.image(66, 298, 828, 176, data, mask='rect')
    else:
        c.rect(66, 298, 828, 176, t['surface'])


def _statement(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.decor()
    c.rect(60, 148, 5, 122, t['accent'])
    c.text(96, 138, 744, 200, content['title'], font=t['display'], bold=t['display_bold'],
           size_max=38, size_min=21, color=t['ink'], pitch=1.14)
    c.text(96, 358, 700, 106, content['text'], font=t['body'], size_max=16, size_min=11,
           color=t['ink'], pitch=1.42)


def _bullets(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.decor()
    _header(c, content)
    if content.get('lead'):
        c.text(60, 164, 780, 62, content['lead'], font=t['body'], size_max=15, size_min=11,
               color=t['muted'], pitch=1.4)
    top = 250 if content.get('lead') else 190
    items = content.get('bullets') or []
    gap = 10
    row_h = (474 - top - (len(items) - 1) * gap) / max(1, len(items))
    fits = c.fit_group(items, 772, row_h - 2, family=t['body'], bold=False, size_max=15,
                       size_min=10.5, pitch=1.35)
    for i, (text, fit) in enumerate(zip(items, fits)):
        y = top + i * (row_h + gap)
        c.text(60, y + 1, 34, 20, f'{i + 1:02d}', font=t['mono'], bold=True, size_max=12, size_min=10,
               color=t['accent_text'], pitch=1.2)
        c.text(104, y, 772, row_h, text, font=t['body'], size_max=fit[0], size_min=fit[0],
               color=t['ink'], pitch=1.35)


def _split_photo(c, slide, layout, meta, data, side='right'):
    t = c.theme
    content = slide['content']
    if side == 'right':
        c.image(560, 0, 400, 540, data, mask='rect')
        c.rect(554, 0, 6, 540, t['accent'])
        tx, tw = 60, 452
    else:
        c.image(0, 0, 400, 540, data, mask='rect')
        c.rect(400, 0, 6, 540, t['accent'])
        tx, tw = 440, 460
    c.rect(tx, 56, 44, 4, t['accent'])
    c.text(tx, 74, tw, 168, content['title'], font=t['display'], bold=t['display_bold'],
           size_max=31, size_min=20, color=t['ink'], pitch=1.12)
    c.rect(tx, 264, tw, 1.2, t['line'])
    c.text(tx, 284, tw, 190, content['text'], font=t['body'], size_max=15.5, size_min=11,
           color=t['ink'], pitch=1.42)


def _photo_bleed_left(c, slide, layout, meta, data):
    _split_photo(c, slide, layout, meta, data, side='left')


def _photo_circle(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.decor()
    c.rect(60, 56, 44, 4, t['accent'])
    c.text(60, 74, 460, 168, content['title'], font=t['display'], bold=t['display_bold'],
           size_max=31, size_min=20, color=t['ink'], pitch=1.12)
    c.rect(60, 264, 460, 1.2, t['line'])
    c.text(60, 284, 452, 190, content['text'], font=t['body'], size_max=15.5, size_min=11,
           color=t['ink'], pitch=1.42)
    d = 300
    fx, fy = 576, 120
    if t['frame'] == 'circle':
        c.ellipse(fx + 18, fy + 18, d, t['accent'])
        c.image(fx, fy, d, d, data, mask='circle')
    else:
        c.rect(fx + 18, fy + 18, d, d, t['accent'], radius=36)
        c.image(fx, fy, d, d, data, mask='roundrect', radius=36)


def _photo_full(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.image(0, 0, 960, 540, data, mask='rect')
    c.rect(0, 0, 960, 540, '000000', alpha=0.34)
    c.rect(0, 0, 640, 540, '000000', alpha=0.36)
    c.rect(64, 154, 48, 4, t['photo_bar'])
    c.text(64, 172, 560, 176, content['title'], font=t['display'], bold=t['display_bold'],
           size_max=42, size_min=24, color='FFFFFF', pitch=1.1)
    c.text(64, 366, 520, 100, content['subtitle'], font=t['body'], size_max=16.5, size_min=11,
           color='EDEDED', pitch=1.4)


def _cards(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.decor()
    _header(c, content)
    items = content['cards']
    n = len(items)
    gap = 22
    cw = (840 - (n - 1) * gap) / n
    cy, ch = 176, 298
    titles = [item.get('title', '') for item in items]
    texts = [item.get('text', '') for item in items]
    title_fits = c.fit_group(titles, cw - 44, 46, family=t['body'], bold=True, size_max=16.5,
                             size_min=12, pitch=1.2)
    text_fits = c.fit_group(texts, cw - 44, ch - 166, family=t['body'], bold=False, size_max=13,
                            size_min=10.5, pitch=1.38)
    for i, item in enumerate(items):
        x = 60 + i * (cw + gap)
        c.rect(x, cy, cw, ch, t['surface'], radius=t['radius'],
               line=t['line'] if t['card_border'] else None, line_w=1.0)
        c.ellipse(x + 22, cy + 22, 46, t['accent'], alpha=0.14)
        icon = item.get('icon') or _CARD_ICONS[i % len(_CARD_ICONS)]
        c.icon(icon, x + 33, cy + 33, 24, t['accent_text'], 1.7)
        if item.get('title'):
            fit = title_fits[i]
            c.text(x + 22, cy + 84, cw - 44, 46, item['title'], font=t['body'], bold=True,
                   size_max=fit[0], size_min=fit[0], color=t['ink'], pitch=1.2)
        if item.get('text'):
            fit = text_fits[i]
            c.text(x + 22, cy + 138, cw - 44, ch - 166, item['text'], font=t['body'],
                   size_max=fit[0], size_min=fit[0], color=t['ink'], pitch=1.38)


def _stats(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.decor()
    _header(c, content)
    items = content['metrics']
    n = len(items)
    gap = 28
    cw = (840 - (n - 1) * gap) / n
    values = [item['value'] for item in items]
    labels = [item['label'] for item in items]
    value_fits = c.fit_group(values, cw, 92, family=t['display'], bold=t['display_bold'],
                             size_max=52, size_min=26, pitch=1.05)
    label_fits = c.fit_group(labels, cw, 96, family=t['body'], bold=False, size_max=14,
                             size_min=10.5, pitch=1.35)
    for i, item in enumerate(items):
        x = 60 + i * (cw + gap)
        c.rect(x, 222, 56, 3, t['accent'])
        fit = value_fits[i]
        c.text(x, 240, cw, 92, item['value'], font=t['display'], bold=t['display_bold'],
               size_max=fit[0], size_min=fit[0], color=t['accent_text'], pitch=1.05)
        fit = label_fits[i]
        c.text(x, 344, cw, 96, item['label'], font=t['body'], size_max=fit[0], size_min=fit[0],
               color=t['muted'], pitch=1.35)


def _steps(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.decor()
    _header(c, content)
    items = content['steps']
    n = len(items)
    gap = 28
    cw = (840 - (n - 1) * gap) / n
    cy = 196
    if n > 1:
        c.rect(77, cy + 16, 806, 1.4, t['line'])
    titles = [item.get('title', '') for item in items]
    texts = [item.get('text', '') for item in items]
    title_fits = c.fit_group(titles, cw, 50, family=t['body'], bold=True, size_max=17,
                             size_min=12, pitch=1.2)
    text_fits = c.fit_group(texts, cw, 170, family=t['body'], bold=False, size_max=13,
                            size_min=10.5, pitch=1.38)
    for i, item in enumerate(items):
        x = 60 + i * (cw + gap)
        c.ellipse(x, cy, 34, t['accent'])
        c.label(x, cy, 34, 34, f'{i + 1:02d}', font=t['mono'], bold=True, size_max=12,
                size_min=9, color=t['on_accent'], pitch=1.0, align='c', anchor='m')
        if item.get('title'):
            fit = title_fits[i]
            c.text(x, cy + 50, cw, 50, item['title'], font=t['body'], bold=True,
                   size_max=fit[0], size_min=fit[0], color=t['ink'], pitch=1.2)
        if item.get('text'):
            fit = text_fits[i]
            c.text(x, cy + 108, cw, 170, item['text'], font=t['body'], size_max=fit[0],
                   size_min=fit[0], color=t['ink'], pitch=1.38)


def _quote(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.decor()
    c.ellipse(760, 300, 200, t['accent'], alpha=0.10)
    c.rect(60, 148, 6, 124, t['accent'])
    c.text(96, 104, 740, 26, content['title'], font=t['mono'], size_max=11, size_min=8.5,
           color=t['accent_text'], pitch=1.2, upper=True)
    c.text(96, 144, 760, 236, content['text'], font=t['display'], bold=t['display_bold'],
           size_max=33, size_min=19, color=t['ink'], pitch=1.24)
    if content.get('source'):
        c.text(96, 404, 720, 52, content['source'], font=t['body'], size_max=13, size_min=10.5,
               color=t['muted'], pitch=1.3)


def _compare(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.decor()
    _header(c, content)
    pw, py, ph = 402, 176, 298
    panels = [(60, content['left'], t['accent_text']), (498, content['right'], t['ink'])]
    title_fits = c.fit_group([content['left']['title'], content['right']['title']], pw - 52, 44,
                             family=t['body'], bold=True, size_max=18, size_min=12, pitch=1.2)
    top_rel = 278 - py
    avail = 450 - 278
    all_items = content['left']['items'] + content['right']['items']
    max_rows = max(len(content['left']['items']), len(content['right']['items']))
    row_h = (avail - (max_rows - 1) * 10) / max_rows
    item_fits = c.fit_group(all_items, pw - 78, row_h - 2, family=t['body'], bold=False,
                            size_max=13.5, size_min=10.5, pitch=1.35)
    for side_index, (x, panel, color) in enumerate(panels):
        c.rect(x, py, pw, ph, t['surface'], radius=t['radius'])
        c.rect(x + 26, py + 24, 32, 3, t['accent'] if side_index == 0 else t['accent2'])
        fit = title_fits[side_index]
        c.text(x + 26, py + 38, pw - 52, 44, panel['title'], font=t['body'], bold=True,
               size_max=fit[0], size_min=fit[0], color=color, pitch=1.2)
        offset = 0 if side_index == 0 else len(content['left']['items'])
        for i, text in enumerate(panel['items']):
            y = py + top_rel + i * (row_h + 10)
            c.rect(x + 28, y + 7, 6, 6, t['accent'] if side_index == 0 else t['accent2'])
            fit = item_fits[offset + i]
            c.text(x + 48, y, pw - 78, row_h, text, font=t['body'], size_max=fit[0],
                   size_min=fit[0], color=t['ink'], pitch=1.35)


RENDERERS = {
    'cover': _cover, 'closing': _closing, 'section': _section, 'statement': _statement,
    'bullets': _bullets, 'split_photo': _split_photo, 'photo_bleed_left': _photo_bleed_left,
    'photo_circle': _photo_circle, 'photo_full': _photo_full, 'cards': _cards,
    'stats': _stats, 'steps': _steps, 'quote': _quote, 'compare': _compare,
}


# ----------------------------------------------------------------------- assembly
def blueprint_art(data):
    """Normalise a generated theme illustration into white/red line art on #111111."""
    if not data:
        return None
    try:
        from PIL import Image, ImageOps, ImageChops, ImageStat
        image = Image.open(io.BytesIO(data)).convert('RGB')
        image = ImageOps.fit(image, (768, 768), method=Image.Resampling.LANCZOS)
        r, g, b = image.split()
        lum = ImageOps.grayscale(image)
        mean = ImageStat.Stat(lum).mean[0]
        if mean > 128:
            lum = ImageOps.invert(lum)
        lum = ImageOps.autocontrast(lum)
        lines = lum.point(lambda v: 0 if v < 150 else min(255, int((v - 150) * 4.6)))
        bright = r.point(lambda v: 255 if v > 85 else 0)
        red = ImageChops.multiply(ImageChops.subtract(r, g), ImageChops.subtract(r, b))
        red = ImageChops.multiply(red.point(lambda v: 255 if v > 16 else 0), bright)
        canvas = Image.new('RGB', image.size, (17, 17, 17))
        white_layer = Image.new('RGB', image.size, (247, 246, 241))
        red_layer = Image.new('RGB', image.size, (213, 55, 42))
        canvas.paste(white_layer, (0, 0), lines)
        canvas.paste(red_layer, (0, 0), red)
        out = io.BytesIO()
        canvas.save(out, 'JPEG', quality=92)
        return out.getvalue()
    except Exception:
        return None


def build_pptx(doc, content, images):
    theme = theme_for(doc.settings)
    renderers = renderers_for(theme)
    variant = _variant_name(theme)
    slides = content['slides']
    layouts = content.get('layouts') or select_layouts(doc.settings, doc.approved_plan)
    if len(slides) != len(layouts):
        raise ValueError('native_slide_count_mismatch')
    theme_art = variant == 'blueprint' and blueprint_art(images.get((None, 'theme')))
    prs = Presentation()
    prs.slide_width, prs.slide_height = Pt(W), Pt(H)
    prs.core_properties.title = (doc.topic or '')[:250]
    prs.core_properties.subject = 'Презентация'
    families = set()
    for index, (slide, layout) in enumerate(zip(slides, layouts)):
        kind = layout['id']
        if kind not in renderers:
            raise ValueError('native_unknown_layout')
        bg = slide_background(theme, kind)
        s = prs.slides.add_slide(prs.slide_layouts[6])
        _set_background(s, bg)
        c = Canvas(s, theme)
        data = images.get((index, 'photo')) if layout.get('image_slot') else None
        meta = {'index': index, 'total': len(slides), 'subject': (doc.settings.get('subject') or '').strip(),
                'number': f'{index + 1:02d}', 'theme_art': theme_art}
        renderers[kind](c, slide, layout, meta, data)
        if variant == 'base':
            if kind == 'photo_full':
                c.rect(880, 502, 44, 18, '000000', radius=9, alpha=0.38)
                c.page_number(meta['number'], 'FFFFFF')
            elif kind in ('cover', 'split_photo'):
                c.page_number(meta['number'], theme['muted'], x=60, align='l')
            else:
                c.page_number(meta['number'], theme['muted'])
        families.update(x for x in (theme['display'], theme['body'], theme['mono'], theme.get('accent_font')) if x)
    from . import presentations
    presentations._embed_fonts(prs, [[{'kind': 'text', 'font': family} for family in sorted(families)]])
    out = io.BytesIO()
    prs.save(out)
    return out.getvalue()


def build_pdf_from_pptx(data):
    executable = cfg.SOFFICE
    if not Path(executable).is_file():
        import shutil
        executable = shutil.which('libreoffice') or shutil.which('soffice')
    if not executable:
        raise ValueError('presentation_pdf_converter_missing')
    with tempfile.TemporaryDirectory(prefix='gost-deck-') as folder:
        folder = Path(folder)
        source = folder / 'presentation.pptx'
        source.write_bytes(data)
        command = [str(executable), '-env:UserInstallation=' + (folder / 'profile').as_uri(), '--headless',
                   '--convert-to', 'pdf', '--outdir', str(folder), str(source)]
        result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180)
        target = folder / 'presentation.pdf'
        if result.returncode or not target.is_file():
            raise ValueError('presentation_pdf_conversion_failed')
        return target.read_bytes()


def verify_pptx(data, count):
    deck = Presentation(io.BytesIO(data))
    if len(deck.slides) != count:
        raise ValueError('native_slide_count_mismatch')
    sw, sh = deck.slide_width, deck.slide_height
    for slide in deck.slides:
        texts = []
        for shape in slide.shapes:
            if shape.left is None or shape.top is None:
                continue
            if (shape.left < -Pt(0.5) or shape.top < -Pt(0.5)
                    or shape.left + shape.width > sw + Pt(0.5)
                    or shape.top + shape.height > sh + Pt(0.5)):
                raise ValueError('native_shape_outside_slide')
            if shape.has_text_frame and shape.text_frame.text.strip():
                texts.append(shape.text_frame.text)
        if not texts:
            raise ValueError('native_slide_text_missing')


def verify_pdf(data, count):
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(data))
    if len(reader.pages) != count:
        raise ValueError('native_pdf_invalid')
    texts = [page.extract_text().strip() for page in reader.pages]
    if not any(texts):
        raise ValueError('native_pdf_invalid')
    for text, page in zip(texts, reader.pages):
        if text or page.get('/Contents') is None:
            continue
        try:
            has_images = bool(len(page.images))
        except (KeyError, TypeError, ValueError):
            has_images = False
        if not has_images:
            raise ValueError('native_pdf_empty_page')
