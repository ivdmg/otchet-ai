"""«Неон» в стиле glassmorphism: полупрозрачные стеклянные панели на неоновом фоне.

Фон остаётся процедурным неоновым (`_texture('neon')`), а все плашки, карточки и
подложки — «замороженное стекло»: полупрозрачная белая заливка, тонкая светлая
рамка и блик по верхней кромке. Яркие цвета — только в мелких акцентах.
"""
from __future__ import annotations
import io
from functools import lru_cache
from PIL import Image, ImageFilter, ImageOps
import hashlib
from . import native_presentations as base

SX, SY = 1280 / 960, 720 / 540


@lru_cache(maxsize=4)
def _blurred_backdrop(theme_id):
    raw = base._texture('neon', theme_id)
    image = Image.open(io.BytesIO(raw)).convert('RGB')
    return image.filter(ImageFilter.GaussianBlur(18))


@lru_cache(maxsize=512)
def _frost_patch(theme_id, ix, iy, iw, ih):
    image = _blurred_backdrop(theme_id)
    box = (max(0, int(ix * SX)), max(0, int(iy * SY)),
           min(1280, int((ix + iw) * SX)), min(720, int((iy + ih) * SY)))
    patch = image.crop(box)
    out = io.BytesIO()
    patch.save(out, 'JPEG', quality=90)
    return out.getvalue()


@lru_cache(maxsize=16)
def _photo_frost_patch(digest, ix, iy, iw, ih):
    image = _PHOTO_CACHE[digest]
    box = (max(0, int(ix * SX)), max(0, int(iy * SY)),
           min(1280, int((ix + iw) * SX)), min(720, int((iy + ih) * SY)))
    patch = image.crop(box)
    out = io.BytesIO()
    patch.save(out, 'JPEG', quality=90)
    return out.getvalue()


_PHOTO_CACHE = {}


def _photo_patch(data, x, y, w, h, *, blur=18):
    """Blurred copy of the full-bleed slide photo behind a glass panel."""
    try:
        digest = hashlib.sha1(data).hexdigest()[:16]
        if digest not in _PHOTO_CACHE:
            img = Image.open(io.BytesIO(data)).convert('RGB')
            img = ImageOps.fit(img, (1280, 720), method=Image.Resampling.LANCZOS)
            _PHOTO_CACHE[digest] = img.filter(ImageFilter.GaussianBlur(blur))
            if len(_PHOTO_CACHE) > 4:
                _PHOTO_CACHE.pop(next(iter(_PHOTO_CACHE)))
        return _photo_frost_patch(digest, round(x), round(y), round(w), round(h))
    except Exception:
        return None


def _glass(c, x, y, w, h, *, radius=24, alpha=0.075, line_alpha=0.26, frosted=True):
    """Frosted glass: the neon backdrop blurred behind the panel + a light tint."""
    if frosted:
        patch = _frost_patch(c.theme['id'], round(x), round(y), round(w), round(h))
        c.image(x, y, w, h, patch, mask='roundrect', radius=radius)
        c.rect(x, y, w, h, 'FFFFFF', radius=radius, alpha=0.05, line='FFFFFF', line_w=1.0,
               line_alpha=line_alpha)
    else:
        c.rect(x, y, w, h, 'FFFFFF', radius=radius, alpha=0.13, line='FFFFFF', line_w=1.0,
               line_alpha=line_alpha)


def _gl_page(c, meta, color=None):
    t = c.theme
    c.text(796, 506, 100, 14, f'{meta["number"]} / {meta["total"]}', font=t['mono'], size_max=9.2,
           size_min=9, color=color or t['muted'], pitch=1.1, align='r')


def _dots(c, x, y, colors):
    for index, color in enumerate(colors):
        if index == 1:
            c.ellipse(x + index * 22, y, 9, 'FFFFFF', line=None)
        else:
            c.ellipse(x + index * 22, y, 9, None, line=color, line_w=1.5)


def glass_cover(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _glass(c, 54, 70, 476, 404, radius=28, alpha=0.065)
    c.text(84, 96, 416, 16, '[ ПРЕЗЕНТАЦИЯ ]', font=t['mono'], size_max=10, size_min=9,
           color=t['accent2'], pitch=1.2)
    c.text(84, 124, 412, 190, content['title'], font=t['display'], bold=True, size_max=40,
           size_min=22, color=t['ink'], pitch=1.18)
    c.rect(84, 324, 56, 2, t['accent'])
    c.text(84, 342, 408, 92, content['subtitle'], font=t['body'], size_max=15, size_min=10.5,
           color=t['muted'], pitch=1.42)
    c.text(84, 442, 400, 14, (meta.get('subject') or 'Презентация').upper(), font=t['mono'],
           size_max=9.2, size_min=9, color=t['accent_text'], pitch=1.2)
    _glass(c, 556, 70, 348, 404, radius=28, alpha=0.10, line_alpha=0.30)
    c.image(578, 84, 304, 376, data, mask='roundrect', radius=20)
    _gl_page(c, meta)


def glass_closing(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _glass(c, 60, 52, 840, 164, radius=26, alpha=0.06)
    c.text(90, 70, 780, 14, '// ИТОГ', font=t['mono'], size_max=9.5, size_min=9,
           color=t['accent2'], pitch=1.2, align='c')
    c.text(100, 92, 760, 62, content['title'], font=t['display'], bold=True, size_max=32,
           size_min=20, color=t['ink'], pitch=1.18, align='c')
    if content.get('subtitle'):
        c.text(140, 160, 680, 42, content['subtitle'], font=t['body'], size_max=14,
               size_min=10.5, color=t['muted'], pitch=1.38, align='c')
    items = content.get('bullets') or []
    n = len(items)
    if n:
        top, bottom, gap = 240, 492, 12
        row_h = (bottom - top - (n - 1) * gap) / n
        fits = c.fit_group(items, 700, row_h - 14, family=t['body'], bold=False, size_max=14,
                           size_min=10.5, pitch=1.4)
        for i, (text, fit) in enumerate(zip(items, fits)):
            y = top + i * (row_h + gap)
            _glass(c, 60, y, 840, row_h, radius=20, alpha=0.07)
            c.text(84, y + row_h / 2 - 8, 44, 16, f'{i + 1:02d}', font=t['mono'], bold=True,
                   size_max=10.5, size_min=9.5,
                   color=t['accent'] if i % 2 == 0 else t['accent2'], pitch=1.15)
            c.text(136, y + 6, 730, row_h - 12, text, font=t['body'], size_max=fit[0],
                   size_min=fit[0], color=t['ink'], pitch=1.4, anchor='m')
    _gl_page(c, meta)


def glass_section(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.text(60, 44, 420, 14, '// РАЗДЕЛ', font=t['mono'], size_max=9.5, size_min=9,
           color=t['accent2'], pitch=1.2)
    _glass(c, 56, 68, 848, 302, radius=28, alpha=0.08, line_alpha=0.30)
    c.image(72, 84, 816, 270, data, mask='roundrect', radius=20)
    c.text(100, 384, 760, 58, content['title'], font=t['display'], bold=True, size_max=30,
           size_min=18, color=t['ink'], pitch=1.16, align='c')
    c.rect(430, 448, 100, 2, t['accent'])
    c.text(200, 458, 560, 34, content['subtitle'], font=t['body'], size_max=13.5, size_min=10.5,
           color=t['muted'], pitch=1.35, align='c')
    _gl_page(c, meta)


def glass_statement(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _glass(c, 60, 64, 840, 392, radius=28, alpha=0.06)
    c.text(92, 88, 400, 14, '// ТЕЗИС', font=t['mono'], size_max=9.5, size_min=9,
           color=t['accent2'], pitch=1.2)
    c.text(92, 114, 776, 176, content['title'], font=t['display'], bold=True, size_max=34,
           size_min=20, color=t['ink'], pitch=1.18)
    c.rect(92, 304, 80, 2, t['accent2'])
    c.text(92, 324, 700, 110, content['text'], font=t['body'], size_max=15, size_min=10.5,
           color=t['muted'], pitch=1.44)
    _gl_page(c, meta)


def glass_bullets(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.text(60, 44, 760, 14, f'// СПИСОК {meta["number"]}', font=t['mono'], size_max=9.5,
           size_min=9, color=t['accent2'], pitch=1.2)
    c.text(60, 66, 840, 70, content['title'], font=t['display'], bold=True, size_max=28,
           size_min=17, color=t['ink'], pitch=1.16)
    top = 152
    if content.get('lead'):
        c.text(60, 140, 760, 42, content['lead'], font=t['body'], size_max=14, size_min=10.5,
               color=t['muted'], pitch=1.38)
        top = 196
    items = content.get('bullets') or []
    n = len(items)
    if n:
        middle = (n + 1) // 2
        columns = [items[:middle], items[middle:]]
        c.rect(479, top, 1.0, 488 - top, 'FFFFFF', alpha=0.16)
        for column_index, (x, column) in enumerate(((60, columns[0]), (492, columns[1]))):
            if not column:
                continue
            rows = len(column)
            gap = 10
            row_h = (488 - top - (rows - 1) * gap) / rows
            fits = c.fit_group(column, 352, row_h - 16, family=t['body'], bold=False,
                               size_max=14, size_min=10.5, pitch=1.4)
            for i, (text, fit) in enumerate(zip(column, fits)):
                y = top + i * (row_h + gap)
                _glass(c, x, y, 408, row_h, radius=18, alpha=0.07)
                c.ellipse(x + 20, y + row_h / 2 - 4, 8,
                          t['accent'] if (column_index + i) % 2 == 0 else t['accent2'])
                c.text(x + 40, y + 8, 352, row_h - 16, text, font=t['body'], size_max=fit[0],
                       size_min=fit[0], color=t['ink'], pitch=1.4, anchor='m')
    _gl_page(c, meta)


def glass_split_photo(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _glass(c, 54, 70, 426, 404, radius=28, alpha=0.06)
    c.text(84, 96, 366, 14, f'// КАДР {meta["number"]}', font=t['mono'], size_max=9.2,
           size_min=9, color=t['accent2'], pitch=1.2)
    c.text(84, 122, 366, 150, content['title'], font=t['display'], bold=True, size_max=30,
           size_min=18, color=t['ink'], pitch=1.18)
    c.rect(84, 286, 48, 2, t['accent'])
    c.text(84, 306, 366, 146, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.44)
    _glass(c, 506, 70, 398, 404, radius=28, alpha=0.10, line_alpha=0.30)
    c.image(520, 84, 370, 376, data, mask='roundrect', radius=20)
    _gl_page(c, meta)


def glass_photo_bleed_left(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _glass(c, 54, 70, 398, 404, radius=28, alpha=0.10, line_alpha=0.30)
    c.image(68, 84, 370, 376, data, mask='roundrect', radius=20)
    _glass(c, 480, 70, 426, 404, radius=28, alpha=0.06)
    c.text(510, 96, 366, 14, f'// КАДР {meta["number"]}', font=t['mono'], size_max=9.2,
           size_min=9, color=t['accent2'], pitch=1.2)
    c.text(510, 122, 366, 150, content['title'], font=t['display'], bold=True, size_max=30,
           size_min=18, color=t['ink'], pitch=1.18)
    c.rect(510, 286, 48, 2, t['accent'])
    c.text(510, 306, 366, 146, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.44)
    _gl_page(c, meta)


def glass_photo_circle(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.text(140, 44, 680, 56, content['title'], font=t['display'], bold=True, size_max=28,
           size_min=17, color=t['ink'], pitch=1.16, align='c')
    c.ellipse(350, 112, 260, None, line='FFFFFF', line_w=1.2, line_alpha=0.35)
    c.image(362, 124, 236, 236, data, mask='circle')
    _glass(c, 180, 392, 600, 84, radius=24, alpha=0.065)
    c.text(210, 404, 540, 60, content['text'], font=t['body'], size_max=14, size_min=10.5,
           color=t['muted'], pitch=1.38, align='c', anchor='m')
    _gl_page(c, meta)


def glass_photo_full(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.image(0, 0, 960, 540, data, mask='rect')
    c.rect(0, 0, 960, 540, '07080D', alpha=0.56)
    c.text(64, 56, 300, 14, f'// КАДР {meta["number"]}', font=t['mono'], size_max=9.5,
           size_min=9, color=t['accent2'], pitch=1.2)
    patch = _photo_patch(data, 60, 282, 760, 190) if data else None
    if patch:
        c.image(60, 282, 760, 190, patch, mask='roundrect', radius=28)
        c.rect(60, 282, 760, 190, 'FFFFFF', radius=28, alpha=0.055, line='FFFFFF', line_w=1.0,
               line_alpha=0.32)
    else:
        _glass(c, 60, 282, 760, 190, radius=28, alpha=0.13, line_alpha=0.32, frosted=False)
    c.text(90, 300, 700, 72, content['title'], font=t['display'], bold=True, size_max=30,
           size_min=18, color=t['ink'], pitch=1.16)
    c.text(90, 384, 640, 60, content['subtitle'], font=t['body'], size_max=14, size_min=10.5,
           color='D9DEF0', pitch=1.36)
    _gl_page(c, meta, 'FFFFFF')


def glass_cards(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    from .deck_variants_modern import card_cells
    c.backdrop()
    c.text(60, 44, 760, 14, f'// БЛОКИ {meta["number"]}', font=t['mono'], size_max=9.5,
           size_min=9, color=t['accent2'], pitch=1.2)
    c.text(60, 66, 840, 70, content['title'], font=t['display'], bold=True, size_max=28,
           size_min=17, color=t['ink'], pitch=1.16)
    items = content['cards']
    cells = card_cells(len(items), 60, 150, 840, 340, 16)
    for i, (item, (x, y, w, h)) in enumerate(zip(items, cells)):
        color = t['accent'] if i % 2 == 0 else t['accent2']
        _glass(c, x, y, w, h, radius=22)
        c.rect(x + 20, y + 20, 40, 40, 'FFFFFF', radius=12, alpha=0.10, line='FFFFFF',
               line_w=1.0, line_alpha=0.25)
        c.icon(item.get('icon') or base._CARD_ICONS[i % len(base._CARD_ICONS)], x + 30, y + 30, 20,
               color, 1.8)
        if item.get('title'):
            fit = c.fit_group([item['title']], w - 40, 38, family=t['body'], bold=True,
                              size_max=15.5, size_min=11, pitch=1.22)[0]
            c.text(x + 20, y + 72, w - 40, 38, item['title'], font=t['body'], bold=True,
                   size_max=fit[0], size_min=fit[0], color=t['ink'], pitch=1.22)
        if item.get('text'):
            fit = c.fit_group([item['text']], w - 40, h - 124, family=t['body'], bold=False,
                              size_max=12.8, size_min=10, pitch=1.4)[0]
            c.text(x + 20, y + 112, w - 40, h - 124, item['text'], font=t['body'],
                   size_max=fit[0], size_min=fit[0], color=t['muted'], pitch=1.4)
    _gl_page(c, meta)


def glass_stats(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.text(140, 44, 680, 14, f'// ЦИФРЫ {meta["number"]}', font=t['mono'], size_max=9.5,
           size_min=9, color=t['accent2'], pitch=1.2, align='c')
    c.text(120, 66, 720, 68, content['title'], font=t['display'], bold=True, size_max=28,
           size_min=17, color=t['ink'], pitch=1.16, align='c')
    items = content['metrics']
    n = len(items)
    gap = 16
    cw = (840 - (n - 1) * gap) / n
    top = 152
    for i, item in enumerate(items):
        x = 60 + i * (cw + gap)
        color = t['accent'] if i % 2 == 0 else t['accent2']
        _glass(c, x, top, cw, 318, radius=24)
        c.ellipse(x + cw / 2 - 5, top + 24, 10, color)
        c.text(x + 16, top + 50, cw - 32, 100, item['value'], font=t['display'], bold=True,
               size_max=48, size_min=24, color=t['accent_text'], pitch=1.05, align='c')
        c.text(x + 16, top + 166, cw - 32, 132, item['label'], font=t['body'], size_max=13.5,
               size_min=10.5, color=t['muted'], pitch=1.42, align='c')
    _gl_page(c, meta)


def glass_steps(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.text(60, 44, 760, 14, f'// ЭТАПЫ {meta["number"]}', font=t['mono'], size_max=9.5,
           size_min=9, color=t['accent2'], pitch=1.2)
    c.text(60, 66, 840, 66, content['title'], font=t['display'], bold=True, size_max=28,
           size_min=17, color=t['ink'], pitch=1.16)
    items = content['steps']
    n = len(items)
    gap = 16
    cw = (840 - (n - 1) * gap) / n
    top, height = 148, 340
    title_fits = c.fit_group([i.get('title', '') for i in items], cw - 40, 46, family=t['body'],
                             bold=True, size_max=15.5, size_min=11, pitch=1.24)
    text_fits = c.fit_group([i.get('text', '') for i in items], cw - 40, height - 150,
                            family=t['body'], bold=False, size_max=12.8, size_min=10, pitch=1.42)
    for i, item in enumerate(items):
        x = 60 + i * (cw + gap)
        color = t['accent'] if i % 2 == 0 else t['accent2']
        _glass(c, x, top, cw, height, radius=24)
        c.text(x + 20, top + 20, 56, 34, f'{i + 1:02d}', font=t['display'], bold=True,
               size_max=24, size_min=16, color=color, pitch=1.05)
        c.rect(x + 20, top + 64, 40, 2, t['accent'])
        if item.get('title'):
            c.text(x + 20, top + 80, cw - 40, 46, item['title'], font=t['body'], bold=True,
                   size_max=title_fits[i][0], size_min=title_fits[i][0], color=t['ink'], pitch=1.24)
        if item.get('text'):
            c.text(x + 20, top + 130, cw - 40, height - 150, item['text'], font=t['body'],
                   size_max=text_fits[i][0], size_min=text_fits[i][0], color=t['muted'], pitch=1.42)
    _gl_page(c, meta)


def glass_compare(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.text(60, 44, 760, 14, f'// СРАВНЕНИЕ {meta["number"]}', font=t['mono'], size_max=9.5,
           size_min=9, color=t['accent2'], pitch=1.2)
    c.text(60, 66, 840, 60, content['title'], font=t['display'], bold=True, size_max=26,
           size_min=16, color=t['ink'], pitch=1.16)
    left, right = content['left'], content['right']
    py, ph, pw = 142, 350, 404
    max_rows = max(len(left['items']), len(right['items']))
    gap = 8
    row_h = (ph - 78 - 18 - (max_rows - 1) * gap) / max_rows
    item_fits = c.fit_group(left['items'] + right['items'], pw - 64, row_h - 2, family=t['body'],
                            bold=False, size_max=14, size_min=10.5, pitch=1.42)
    for panel_index, (x, panel) in enumerate(((60, left), (492, right))):
        color = t['accent_text'] if panel_index == 0 else t['accent2']
        _glass(c, x, py, pw, ph, radius=24)
        c.text(x + 24, py + 22, pw - 48, 38, panel['title'], font=t['display'], bold=True,
               size_max=22, size_min=14, color=color, pitch=1.16)
        c.rect(x + 24, py + 64, pw - 48, 0.8, 'FFFFFF', alpha=0.18)
        offset = 0 if panel_index == 0 else len(left['items'])
        for j, text in enumerate(panel['items']):
            yy = py + 78 + j * (row_h + gap)
            c.ellipse(x + 26, yy + 7, 5, t['accent'] if panel_index == 0 else t['accent2'])
            c.text(x + 42, yy, pw - 64, row_h, text, font=t['body'],
                   size_max=item_fits[offset + j][0], size_min=item_fits[offset + j][0],
                   color=t['ink'], pitch=1.42)
    _gl_page(c, meta)


def glass_quote(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _glass(c, 90, 78, 780, 360, radius=30, alpha=0.06)
    c.text(130, 102, 700, 14, content['title'].upper(), font=t['mono'], size_max=9.5,
           size_min=9, color=t['accent2'], pitch=1.2, align='c')
    c.text(130, 132, 700, 200, content['text'], font=t['display'], bold=True, size_max=28,
           size_min=18, color=t['ink'], pitch=1.26, align='c')
    c.rect(430, 348, 100, 2, t['accent'])
    if content.get('source'):
        c.text(180, 362, 600, 40, content['source'], font=t['mono'], size_max=10.5, size_min=9,
               color=t['muted'], pitch=1.3, align='c')
    _gl_page(c, meta)


RENDERERS = {
    'neon': {
        'cover': glass_cover, 'closing': glass_closing, 'section': glass_section,
        'statement': glass_statement, 'bullets': glass_bullets, 'split_photo': glass_split_photo,
        'photo_bleed_left': glass_photo_bleed_left, 'photo_circle': glass_photo_circle,
        'photo_full': glass_photo_full, 'cards': glass_cards, 'stats': glass_stats,
        'steps': glass_steps, 'compare': glass_compare, 'quote': glass_quote,
    },
}

WIDE = ('1536x864', '16:9')
PORTRAIT = ('1024x1368', '3:4')
SQUARE = ('1024x1024', '1:1')
IMAGE_SPECS = {
    ('neon', 'cover'): PORTRAIT + ('вертикальный кадр 3:4 в стеклянной рамке справа',),
    ('neon', 'split_photo'): SQUARE + ('квадратный кадр 1:1 в стеклянной карточке справа',),
    ('neon', 'photo_bleed_left'): SQUARE + ('квадратный кадр 1:1 в стеклянной карточке слева',),
    ('neon', 'photo_circle'): SQUARE + ('квадратный кадр 1:1 в круге',),
    ('neon', 'photo_full'): WIDE + ('панорамный кадр 16:9 на весь слайд',),
    ('neon', 'section'): WIDE + ('широкий кадр 16:9 в стеклянной панели',),
}
