"""«Атлас»: плавные органические формы — кляксы-рамки для фото и волнистые панели.

Текстовые блоки стоят на чистых подложках (прямоугольники/скруглённые панели),
поэтому любой объём текста остаётся читаемым и не выходит за границы. Кляксы
используются только как фигурные рамки изображений и маленькие бейджи-иконки.
Контуры строятся из 120 сегментов с мягкими гармониками — без заметных изломов.
"""
from __future__ import annotations
import math

from . import native_presentations as base
from .deck_variants_modern import card_cells


def _blob_points(x, y, w, h, seed=0, *, amp=1.0, n=120):
    cx, cy = x + w / 2, y + h / 2
    p1 = (seed * 0.73) % 6.283
    p2 = (seed * 1.31 + 1.1) % 6.283
    p3 = (seed * 0.41 + 2.3) % 6.283
    raw = []
    for i in range(n):
        th = 2 * math.pi * i / n
        k = 1 + amp * (0.042 * math.sin(3 * th + p1) + 0.026 * math.sin(2 * th + p2)
                       + 0.010 * math.cos(5 * th + p3))
        raw.append((math.cos(th) * k, math.sin(th) * k))
    maxr = max(math.hypot(a, b) for a, b in raw) or 1.0
    return [(cx + (w / 2) * a / maxr, cy + (h / 2) * b / maxr) for a, b in raw]


def _blob(c, x, y, w, h, color, seed=0, *, amp=1.0, alpha=1.0, line=None, line_w=1.2,
          line_alpha=1.0):
    return c.freeform(_blob_points(x, y, w, h, seed, amp=amp), color, alpha=alpha,
                      line=line, line_w=line_w, line_alpha=line_alpha)


def _blob_image(c, x, y, w, h, data, seed=0, *, amp=1.0):
    return c.image_shape(_blob_points(x, y, w, h, seed, amp=amp), data)


def _wave_side_points(side, base, *, seed=0, amp=40, step=6):
    phase = seed * 0.9
    edge = []
    for y in range(540, -1, -step):
        x = base + amp * math.sin(y / 540 * 2 * math.pi * 1.15 + phase) \
            + amp * 0.40 * math.sin(y / 540 * 2 * math.pi * 2.35 + phase * 1.7)
        edge.append((x, y))
    if side == 'left':
        return [(0, 540)] + edge + [(0, 0)]
    return [(960, 540)] + edge + [(960, 0)]


def _wave_side(c, side, base, color, *, seed=0, amp=40, alpha=1.0):
    return c.freeform(_wave_side_points(side, base, seed=seed, amp=amp), color, alpha=alpha)


def _wave_image_side(c, side, base, data, *, seed=0, amp=40):
    """Photo cut along the wavy contour, filling the coloured region entirely."""
    return c.image_shape(_wave_side_points(side, base, seed=seed, amp=amp), data)


def _wave_bottom(c, base, color, *, seed=0, amp=18):
    phase = seed * 0.8
    pts = [(0, 540)]
    for x in range(0, 961, 6):
        y = base + amp * math.sin(x / 960 * 2 * math.pi * 1.3 + phase) \
            + amp * 0.42 * math.sin(x / 960 * 2 * math.pi * 2.5 + phase * 1.6)
        pts.append((x, y))
    pts.append((960, 540))
    return c.freeform(pts, color)


def _wave_line_v(c, base, color, width=2.5, *, seed=0, amp=16, alpha=1.0):
    phase = seed * 0.7
    pts = []
    for y in range(0, 541, 6):
        x = base + amp * math.sin(y / 540 * 2 * math.pi * 1.2 + phase) \
            + amp * 0.42 * math.sin(y / 540 * 2 * math.pi * 2.3 + phase * 1.5)
        pts.append((x, y))
    return c.polyline(pts, color, width=width, alpha=alpha)


def _pg(c, meta, color=None, x=812, align='r'):
    t = c.theme
    c.text(x, 508, 108, 14, f'{meta["number"]} / {meta["total"]}', font=t['mono'],
           size_max=9.2, size_min=9, color=color or t['ink'], pitch=1.1, align=align)


def atlas_cover(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    _wave_side(c, 'left', 388, t['accent'], seed=1, amp=38)
    _blob_image(c, 52, 104, 280, 328, data, seed=3)
    c.text(454, 92, 446, 14, (meta.get('subject') or 'Презентация').upper(), font=t['mono'],
           size_max=9.2, size_min=9, color=t['accent_text'], pitch=1.2)
    c.text(454, 120, 446, 180, content['title'], font=t['display'], bold=True, size_max=42,
           size_min=22, color=t['ink'], pitch=1.08)
    c.rect(454, 318, 70, 4, t['accent2'])
    c.text(454, 338, 442, 122, content['subtitle'], font=t['body'], size_max=15, size_min=10.5,
           color=t['muted'], pitch=1.44)
    _pg(c, meta)


def atlas_split_photo(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(64, 84, 400, 14, (meta.get('subject') or 'Презентация').upper(), font=t['mono'],
           size_max=9.2, size_min=9, color=t['accent_text'], pitch=1.2)
    c.text(64, 112, 400, 160, content['title'], font=t['display'], bold=True, size_max=34,
           size_min=19, color=t['ink'], pitch=1.12)
    c.rect(64, 282, 70, 4, t['accent2'])
    c.text(64, 302, 400, 180, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.45)
    _wave_line_v(c, 492, t['accent2'], 2.6, seed=4, amp=16)
    _blob_image(c, 526, 66, 380, 408, data, seed=6)
    _pg(c, meta)


def atlas_section(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(64, 90, 400, 14, 'РАЗДЕЛ', font=t['mono'], size_max=9.5, size_min=9,
           color=t['accent_text'], pitch=1.15)
    c.text(64, 118, 400, 170, content['title'], font=t['display'], bold=True, size_max=36,
           size_min=20, color=t['ink'], pitch=1.12)
    c.rect(64, 306, 64, 4, t['accent2'])
    c.text(64, 326, 400, 150, content['subtitle'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.42)
    _wave_image_side(c, 'right', 560, data, seed=7, amp=40)
    _pg(c, meta, x=64, align='l')


def atlas_photo_full(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.image(0, 0, 960, 540, data, mask='rect')
    c.rect(0, 0, 960, 540, '12241D', alpha=0.10)
    _wave_bottom(c, 366, t['bg'], seed=9, amp=18)
    c.text(64, 390, 760, 68, content['title'], font=t['display'], bold=True, size_max=32,
           size_min=19, color=t['ink'], pitch=1.1)
    c.text(64, 462, 600, 40, content['subtitle'], font=t['body'], size_max=14, size_min=10.5,
           color=t['muted'], pitch=1.38)
    _pg(c, meta)


def atlas_cards(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(64, 42, 760, 54, content['title'], font=t['display'], bold=True, size_max=28,
           size_min=17, color=t['ink'], pitch=1.1)
    c.rect(64, 102, 64, 4, t['accent2'])
    items = content['cards']
    cells = card_cells(len(items), 64, 124, 832, 368, 20)
    for i, (item, (x, y, w, h)) in enumerate(zip(items, cells)):
        c.rect(x, y + 4, w - 8, 0.8, t['line'])
        _blob(c, x + 4, y + 22, 50, 50, t['accent'] if i % 2 == 0 else t['accent2'],
              seed=40 + i, amp=0.55)
        c.icon(item.get('icon') or base._CARD_ICONS[i % len(base._CARD_ICONS)], x + 19, y + 37, 20,
               'F7F3E9', 1.7)
        if item.get('title'):
            fit = c.fit_group([item['title']], w - 36, 40, family=t['display'], bold=True,
                              size_max=21, size_min=13, pitch=1.12)[0]
            c.text(x + 4, y + 82, w - 36, 40, item['title'], font=t['display'], bold=True,
                   size_max=fit[0], size_min=fit[0], color=t['ink'], pitch=1.12)
        if item.get('text'):
            fit = c.fit_group([item['text']], w - 36, h - 132, family=t['body'], bold=False,
                              size_max=13.2, size_min=10.5, pitch=1.45)[0]
            c.text(x + 4, y + 128, w - 36, h - 132, item['text'], font=t['body'],
                   size_max=fit[0], size_min=fit[0], color=t['muted'], pitch=1.45)
    _pg(c, meta)


def atlas_stats(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(64, 42, 760, 52, content['title'], font=t['display'], bold=True, size_max=28,
           size_min=17, color=t['ink'], pitch=1.1)
    c.rect(64, 102, 64, 4, t['accent2'])
    items = content['metrics']
    n = len(items)
    gap = 18
    cw = (832 - (n - 1) * gap) / n
    top, height = 126, 366
    for i, item in enumerate(items):
        x = 64 + i * (cw + gap)
        filled = i % 2 == 0
        fill = t['accent'] if filled else t['surface']
        fg = 'F7F3E9' if filled else t['ink']
        _blob(c, x, top, cw, height, fill, seed=20 + i, amp=0.35)
        value_fit = c.fit_group([item['value']], cw - 84, 86, family=t['display'], bold=True,
                                size_max=44, size_min=20, pitch=1.05)[0][0]
        c.text(x + 42, top + 70, cw - 84, 86, item['value'], font=t['display'], bold=True,
               size_max=value_fit, size_min=value_fit, color=fg, pitch=1.05, align='c')
        label_fit = c.fit_group([item['label']], cw - 84, 140, family=t['body'], bold=False,
                                size_max=13.5, size_min=9, pitch=1.42)[0][0]
        c.text(x + 42, top + 178, cw - 84, 140, item['label'], font=t['body'], size_max=label_fit,
               size_min=label_fit, color=fg, pitch=1.42, align='c')
    _pg(c, meta)


def atlas_steps(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(64, 42, 760, 54, content['title'], font=t['display'], bold=True, size_max=28,
           size_min=17, color=t['ink'], pitch=1.1)
    c.rect(64, 102, 64, 4, t['accent2'])
    items = content['steps']
    n = len(items)
    gap = 18
    cw = (832 - (n - 1) * gap) / n
    top = 150
    title_fits = c.fit_group([i.get('title', '') for i in items], cw - 4, 44, family=t['body'],
                             bold=True, size_max=15.5, size_min=11, pitch=1.24)
    text_fits = c.fit_group([i.get('text', '') for i in items], cw - 4, 196, family=t['body'],
                            bold=False, size_max=12.8, size_min=10.5, pitch=1.42)
    for i, item in enumerate(items):
        x = 64 + i * (cw + gap)
        _blob(c, x, top, 56, 56, t['accent'] if i % 2 == 0 else t['accent2'], seed=50 + i,
              amp=0.55)
        c.text(x, top, 56, 56, f'{i + 1}', font=t['display'], bold=True, size_max=20,
               size_min=14, color='F7F3E9', pitch=1.0, align='c', anchor='m')
        if item.get('title'):
            c.text(x, top + 72, cw - 4, 44, item['title'], font=t['body'], bold=True,
                   size_max=title_fits[i][0], size_min=title_fits[i][0], color=t['ink'], pitch=1.24)
        if item.get('text'):
            c.text(x, top + 122, cw - 4, 196, item['text'], font=t['body'],
                   size_max=text_fits[i][0], size_min=text_fits[i][0], color=t['muted'], pitch=1.42)
    _pg(c, meta)


def atlas_compare(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(64, 42, 780, 56, content['title'], font=t['display'], bold=True, size_max=28,
           size_min=17, color=t['ink'], pitch=1.1)
    c.rect(64, 102, 64, 4, t['accent2'])
    left, right = content['left'], content['right']
    py, ph, pw = 120, 372, 410
    max_rows = max(len(left['items']), len(right['items']))
    gap = 8
    row_h = (ph - 96 - 26 - (max_rows - 1) * gap) / max_rows
    for panel_index, (x, panel) in enumerate(((56, left), (494, right))):
        if panel_index == 0:
            c.rect(x, py, pw, ph, t['accent'], radius=28)
            fg, dot = 'F7F3E9', 'F7F3E9'
        else:
            c.rect(x, py, pw, ph, t['surface'], radius=28, line=t['accent2'], line_w=1.2)
            fg, dot = t['ink'], t['accent']
        c.text(x + 36, py + 28, pw - 72, 42, panel['title'], font=t['display'], bold=True,
               size_max=22, size_min=14, color=fg, pitch=1.12)
        c.rect(x + 36, py + 76, 44, 4, t['accent2'] if panel_index == 0 else t['accent'])
        fits = c.fit_group(panel['items'], pw - 88, row_h - 2, family=t['body'], bold=False,
                           size_max=14, size_min=10.5, pitch=1.42)
        for j, (text, fit) in enumerate(zip(panel['items'], fits)):
            yy = py + 96 + j * (row_h + gap)
            c.ellipse(x + 36, yy + 7, 6, dot)
            c.text(x + 52, yy, pw - 88, row_h, text, font=t['body'], size_max=fit[0],
                   size_min=fit[0], color=fg, pitch=1.42)
    _pg(c, meta)


def atlas_quote(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(120, 62, 720, 14, content['title'].upper(), font=t['mono'], size_max=9.5,
           size_min=9, color=t['accent_text'], pitch=1.2, align='c')
    c.rect(100, 96, 760, 252, t['accent'], radius=30)
    fit = c.fit_group([content['text']], 640, 190, family=t['display'], bold=True, size_max=30,
                      size_min=16, pitch=1.24)[0]
    c.text(160, 128, 640, 190, content['text'], font=t['display'], bold=True, size_max=fit[0],
           size_min=fit[0], color='F7F3E9', pitch=1.24, align='c')
    c.rect(450, 324, 60, 3, 'F7F3E9')
    if content.get('source'):
        c.text(180, 380, 600, 40, content['source'], font=t['body'], size_max=14,
               size_min=10.5, color=t['accent_text'], pitch=1.4, align='c')
    _pg(c, meta)


def atlas_bullets(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(64, 42, 760, 56, content['title'], font=t['display'], bold=True, size_max=28,
           size_min=17, color=t['ink'], pitch=1.1)
    top = 120
    if content.get('lead'):
        c.text(64, 102, 720, 44, content['lead'], font=t['accent_font'], size_max=24,
               size_min=15, color=t['accent_text'], pitch=1.14)
        top = 166
    items = content.get('bullets') or []
    n = len(items)
    if n:
        gap = 10
        row_h = (490 - top - (n - 1) * gap) / n
        fits = c.fit_group(items, 724, row_h - 16, family=t['body'], bold=False, size_max=14.5,
                           size_min=10.5, pitch=1.42)
        for i, (text, fit) in enumerate(zip(items, fits)):
            y = top + i * (row_h + gap)
            if i:
                c.rect(64, y, 832, 0.8, t['line'])
            d = 36
            cy = y + (row_h - d) / 2
            _blob(c, 64, cy, d, d, t['accent'] if i % 2 == 0 else t['accent2'], seed=90 + i,
                  amp=0.55)
            c.text(64, cy, d, d, f'{i + 1}', font=t['display'], bold=True, size_max=15,
                   size_min=11, color='F7F3E9', pitch=1.0, align='c', anchor='m')
            c.text(120, y + 4, 776, row_h - 8, text, font=t['body'], size_max=fit[0],
                   size_min=fit[0], color=t['ink'], pitch=1.42, anchor='m')
    _pg(c, meta)


def atlas_statement(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(60, 64, 440, 14, 'ТЕЗИС', font=t['mono'], size_max=9.5, size_min=9,
           color=t['accent_text'], pitch=1.15)
    c.text(60, 100, 430, 250, content['title'], font=t['display'], bold=True, size_max=36,
           size_min=20, color=t['ink'], pitch=1.14)
    c.rect(60, 372, 70, 4, t['accent2'])
    text_fit = c.fit_group([content['text']], 360, 230, family=t['body'], bold=False, size_max=15.5,
                           size_min=10.5, pitch=1.45)[0][0]
    c.text(524, 104, 360, 230, content['text'], font=t['body'], size_max=text_fit,
           size_min=text_fit, color=t['muted'], pitch=1.45)
    _pg(c, meta)


def atlas_photo_bleed_left(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    _wave_image_side(c, 'left', 392, data, seed=63, amp=38)
    c.text(466, 84, 430, 14, f'СЛАЙД {meta["number"]}', font=t['mono'], size_max=9.2,
           size_min=9, color=t['accent_text'], pitch=1.15)
    c.text(466, 112, 430, 160, content['title'], font=t['display'], bold=True, size_max=34,
           size_min=19, color=t['ink'], pitch=1.12)
    c.rect(466, 284, 70, 4, t['accent2'])
    c.text(466, 304, 430, 180, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.45)
    _pg(c, meta)


def atlas_photo_circle(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(64, 84, 400, 14, (meta.get('subject') or 'Презентация').upper(), font=t['mono'],
           size_max=9.2, size_min=9, color=t['accent_text'], pitch=1.2)
    c.text(64, 112, 400, 150, content['title'], font=t['display'], bold=True, size_max=34,
           size_min=19, color=t['ink'], pitch=1.12)
    c.rect(64, 274, 70, 4, t['accent2'])
    c.text(64, 294, 400, 180, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.45)
    _blob_image(c, 512, 78, 396, 388, data, seed=62)
    _pg(c, meta)


def atlas_closing(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(64, 50, 780, 92, content['title'], font=t['display'], bold=True, size_max=40,
           size_min=22, color=t['ink'], pitch=1.1)
    if content.get('subtitle'):
        c.text(64, 150, 620, 46, content['subtitle'], font=t['accent_font'], size_max=26,
               size_min=16, color=t['accent_text'], pitch=1.15)
    items = content.get('bullets') or []
    cells = card_cells(len(items), 64, 232, 832, 252, 18)
    for i, (item, (x, y, w, h)) in enumerate(zip(items, cells)):
        c.rect(x, y, w, h, t['surface'], radius=22)
        c.rect(x + 26, y + 22, 44, 4, t['accent'] if i % 2 == 0 else t['accent2'])
        fit = c.fit_group([item], w - 56, h - 74, family=t['body'], bold=False, size_max=14,
                          size_min=10.5, pitch=1.42)[0]
        c.text(x + 28, y + 46, w - 56, h - 66, item, font=t['body'], size_max=fit[0],
               size_min=fit[0], color=t['ink'], pitch=1.42, anchor='m')
    _pg(c, meta)


RENDERERS = {
    'atlas': {
        'cover': atlas_cover, 'closing': atlas_closing, 'section': atlas_section,
        'statement': atlas_statement, 'bullets': atlas_bullets, 'split_photo': atlas_split_photo,
        'photo_bleed_left': atlas_photo_bleed_left, 'photo_circle': atlas_photo_circle,
        'photo_full': atlas_photo_full, 'cards': atlas_cards, 'stats': atlas_stats,
        'steps': atlas_steps, 'quote': atlas_quote, 'compare': atlas_compare,
    },
}

WIDE = ('1536x864', '16:9')
SQUARE = ('1024x1024', '1:1')
TALL = ('1024x1368', '3:4')
IMAGE_SPECS = {
    ('atlas', 'cover'): SQUARE + ('кадр 1:1 в фигурной кляксе на цветной панели слева',),
    ('atlas', 'split_photo'): SQUARE + ('кадр 1:1 в фигурной кляксе справа',),
    ('atlas', 'photo_bleed_left'): TALL + ('кадр 3:4 обрезается по волнистому контуру левой панели',),
    ('atlas', 'photo_circle'): SQUARE + ('кадр 1:1 в фигурной кляксе справа',),
    ('atlas', 'photo_full'): WIDE + ('панорамный кадр 16:9, низ перекрыт волнистой панелью',),
    ('atlas', 'section'): TALL + ('кадр 3:4 обрезается по волнистому контуру правой панели',),
}
