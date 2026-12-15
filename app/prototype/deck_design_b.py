"""Redesigned «Неон» (neon) and «Журнал» (magazine) layout sets."""
from __future__ import annotations
from . import native_presentations as base
from .deck_variants_modern import card_cells


def _ne_frame(c, x, y, w, h, color, *, radius=16, width=1.6):
    for grow, weight, alpha in ((7.0, 7.0, 0.07), (3.5, 3.6, 0.16), (0.0, width, 1.0)):
        c.rect(x - grow, y - grow, w + 2 * grow, h + 2 * grow, None, radius=radius + grow,
               line=color, line_w=weight, line_alpha=alpha)


def _ne_page(c, meta, color=None):
    t = c.theme
    c.text(796, 506, 100, 14, f'{meta["number"]} / {meta["total"]}', font=t['mono'], size_max=9.2,
           size_min=9, color=color or t['muted'], pitch=1.1, align='r')


def neon_cover(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.image(0, 0, 960, 540, data, mask='rect')
    c.rect(0, 0, 960, 540, '07080D', alpha=0.70)
    _ne_frame(c, 90, 104, 780, 332, t['accent2'], radius=22)
    c.text(140, 132, 680, 16, '[ ПРЕЗЕНТАЦИЯ ]', font=t['mono'], size_max=10, size_min=9,
           color=t['accent_text'], pitch=1.2, align='c')
    c.text(130, 160, 700, 150, content['title'], font=t['display'], bold=True, size_max=40,
           size_min=22, color=t['ink'], pitch=1.18, align='c')
    c.rect(400, 320, 160, 2, t['accent'])
    c.rect(420, 325, 120, 1, t['accent2'])
    c.text(170, 342, 620, 74, content['subtitle'], font=t['body'], size_max=15, size_min=10.5,
           color=t['muted'], pitch=1.42, align='c')
    c.text(90, 452, 600, 14, (meta.get('subject') or 'Презентация').upper(), font=t['mono'],
           size_max=9.2, size_min=9, color=t['accent_text'], pitch=1.2)
    _ne_page(c, meta, 'FFFFFF')


def neon_closing(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.text(140, 50, 680, 16, '// ИТОГ', font=t['mono'], size_max=10, size_min=9,
           color=t['accent2'], pitch=1.2, align='c')
    c.text(120, 76, 720, 92, content['title'], font=t['display'], bold=True, size_max=36,
           size_min=22, color=t['ink'], pitch=1.18, align='c')
    if content.get('subtitle'):
        c.text(180, 174, 600, 50, content['subtitle'], font=t['body'], size_max=14.5,
               size_min=10.5, color=t['muted'], pitch=1.4, align='c')
    items = content.get('bullets') or []
    n = len(items)
    if n:
        top, bottom, gap = 264, 490, 12
        row_h = (bottom - top - (n - 1) * gap) / n
        fits = c.fit_group(items, 720, row_h - 10, family=t['body'], bold=False, size_max=13.5,
                           size_min=10.5, pitch=1.4)
        for i, (text, fit) in enumerate(zip(items, fits)):
            y = top + i * (row_h + gap)
            color = t['accent'] if i % 2 == 0 else t['accent2']
            c.rect(60, y, 840, row_h, t['surface'], radius=14, line=color, line_w=1.2, line_alpha=0.9)
            c.text(84, y + row_h / 2 - 8, 48, 16, f'{i + 1:02d}', font=t['mono'], bold=True,
                   size_max=11, size_min=10, color=color, pitch=1.15)
            c.text(140, y + 6, 730, row_h - 12, text, font=t['body'], size_max=fit[0],
                   size_min=fit[0], color=t['ink'], pitch=1.4, anchor='m')
    _ne_page(c, meta)


def neon_section(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.text(60, 42, 400, 14, '// РАЗДЕЛ', font=t['mono'], size_max=9.5, size_min=9,
           color=t['accent2'], pitch=1.2)
    c.image(74, 84, 812, 272, data, mask='roundrect', radius=12)
    _ne_frame(c, 60, 70, 840, 300, t['accent'], radius=18)
    c.text(100, 382, 760, 64, content['title'], font=t['display'], bold=True, size_max=30,
           size_min=18, color=t['ink'], pitch=1.16, align='c')
    c.rect(420, 450, 120, 2, t['accent2'])
    c.text(200, 462, 560, 36, content['subtitle'], font=t['body'], size_max=13.5, size_min=10.5,
           color=t['muted'], pitch=1.35, align='c')
    _ne_page(c, meta)


def neon_statement(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.text(64, 56, 400, 14, '// ТЕЗИС', font=t['mono'], size_max=9.5, size_min=9,
           color=t['accent2'], pitch=1.2)
    c.rect(64, 94, 5, 190, t['accent'])
    c.text(96, 88, 740, 200, content['title'], font=t['display'], bold=True, size_max=38,
           size_min=20, color=t['ink'], pitch=1.18)
    c.rect(96, 300, 120, 2, t['accent2'])
    c.text(96, 318, 620, 150, content['text'], font=t['body'], size_max=15, size_min=10.5,
           color=t['muted'], pitch=1.44)
    c.ellipse(770, 330, 110, None, line=t['accent2'], line_w=1.2, line_alpha=0.5)
    c.ellipse(800, 360, 50, None, line=t['accent'], line_w=1.2, line_alpha=0.6)
    _ne_page(c, meta)


def neon_bullets(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.text(60, 44, 760, 14, f'// СПИСОК {meta["number"]}', font=t['mono'], size_max=9.5,
           size_min=9, color=t['accent2'], pitch=1.2)
    c.text(60, 66, 840, 72, content['title'], font=t['display'], bold=True, size_max=30,
           size_min=18, color=t['ink'], pitch=1.16)
    top = 154
    if content.get('lead'):
        c.text(60, 144, 760, 44, content['lead'], font=t['body'], size_max=14, size_min=10.5,
               color=t['muted'], pitch=1.38)
        top = 200
    items = content.get('bullets') or []
    cells = card_cells(len(items), 60, top, 840, 490 - top, 14)
    for i, (item, (x, y, w, h)) in enumerate(zip(items, cells)):
        color = t['accent'] if i % 2 == 0 else t['accent2']
        c.rect(x, y, w, h, t['surface'], radius=14, line=color, line_w=1.2, line_alpha=0.9)
        c.text(x + 18, y + h / 2 - 8, 44, 16, f'{i + 1:02d}', font=t['mono'], bold=True,
               size_max=10.5, size_min=9.5, color=color, pitch=1.15)
        fit = c.fit_group([item], w - 96, h - 18, family=t['body'], bold=False, size_max=14,
                          size_min=10.5, pitch=1.4)[0]
        c.text(x + 66, y + 6, w - 82, h - 12, item, font=t['body'], size_max=fit[0],
               size_min=fit[0], color=t['ink'], pitch=1.4, anchor='m')
    _ne_page(c, meta)


def neon_split_photo(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.image(56, 64, 360, 412, data, mask='roundrect', radius=20)
    _ne_frame(c, 56, 64, 360, 412, t['accent2'], radius=20)
    c.text(470, 80, 430, 14, f'// КАДР {meta["number"]}', font=t['mono'], size_max=9.2,
           size_min=9, color=t['accent2'], pitch=1.2)
    c.text(470, 106, 430, 160, content['title'], font=t['display'], bold=True, size_max=30,
           size_min=18, color=t['ink'], pitch=1.18)
    c.rect(470, 276, 52, 3, t['accent'])
    c.text(470, 296, 430, 190, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.45)
    _ne_page(c, meta)


def neon_photo_bleed_left(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.image(544, 64, 360, 412, data, mask='roundrect', radius=20)
    _ne_frame(c, 544, 64, 360, 412, t['accent'], radius=20)
    c.text(60, 80, 430, 14, f'// КАДР {meta["number"]}', font=t['mono'], size_max=9.2,
           size_min=9, color=t['accent2'], pitch=1.2)
    c.text(60, 106, 430, 160, content['title'], font=t['display'], bold=True, size_max=30,
           size_min=18, color=t['ink'], pitch=1.18)
    c.rect(60, 276, 52, 3, t['accent'])
    c.text(60, 296, 430, 190, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.45)
    _ne_page(c, meta)


def neon_photo_circle(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.text(140, 42, 680, 56, content['title'], font=t['display'], bold=True, size_max=28,
           size_min=17, color=t['ink'], pitch=1.16, align='c')
    c.ellipse(340, 104, 280, None, line=t['accent'], line_w=1.4)
    c.ellipse(328, 92, 304, None, line=t['accent2'], line_w=1.0, line_alpha=0.6)
    c.image(350, 114, 260, 260, data, mask='circle')
    c.text(180, 398, 600, 80, content['text'], font=t['body'], size_max=14, size_min=10.5,
           color=t['muted'], pitch=1.4, align='c')
    _ne_page(c, meta)


def neon_photo_full(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.image(0, 0, 960, 540, data, mask='rect')
    c.rect(0, 0, 960, 540, '07080D', alpha=0.52)
    c.rect(0, 300, 960, 240, '07080D', alpha=0.30)
    c.text(64, 60, 300, 14, f'// КАДР {meta["number"]}', font=t['mono'], size_max=9.5,
           size_min=9, color=t['accent2'], pitch=1.2)
    _ne_frame(c, 60, 290, 840, 180, t['accent'], radius=18)
    c.text(88, 306, 784, 76, content['title'], font=t['display'], bold=True, size_max=30,
           size_min=18, color=t['ink'], pitch=1.14, align='c')
    c.text(200, 392, 560, 54, content['subtitle'], font=t['body'], size_max=14, size_min=10.5,
           color='D9DEF0', pitch=1.35, align='c')
    _ne_page(c, meta, 'FFFFFF')


def neon_cards(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.text(60, 44, 760, 14, f'// БЛОКИ {meta["number"]}', font=t['mono'], size_max=9.2,
           size_min=9, color=t['accent2'], pitch=1.2)
    c.text(60, 68, 840, 72, content['title'], font=t['display'], bold=True, size_max=28,
           size_min=17, color=t['ink'], pitch=1.16)
    items = content['cards']
    cells = card_cells(len(items), 60, 150, 840, 340, 16)
    for i, (item, (x, y, w, h)) in enumerate(zip(items, cells)):
        color = t['accent'] if i % 2 == 0 else t['accent2']
        c.rect(x, y, w, h, t['surface'], radius=14, line=color, line_w=1.3, line_alpha=0.9)
        c.ellipse(x + 18, y + 18, 38, color, alpha=0.18)
        c.icon(item.get('icon') or base._CARD_ICONS[i % len(base._CARD_ICONS)], x + 28, y + 28, 18,
               color, 1.7)
        c.text(x + w - 56, y + 24, 40, 14, f'{i + 1:02d}', font=t['mono'], bold=True,
               size_max=10.5, size_min=9.5, color=color, pitch=1.15, align='r')
        if item.get('title'):
            fit = c.fit_group([item['title']], w - 36, 36, family=t['body'], bold=True,
                              size_max=15.5, size_min=11, pitch=1.22)[0]
            c.text(x + 18, y + 64, w - 36, 36, item['title'], font=t['body'], bold=True,
                   size_max=fit[0], size_min=fit[0], color=t['ink'], pitch=1.22)
        if item.get('text'):
            fit = c.fit_group([item['text']], w - 36, h - 114, family=t['body'], bold=False,
                              size_max=12.8, size_min=10, pitch=1.4)[0]
            c.text(x + 18, y + 102, w - 36, h - 112, item['text'], font=t['body'],
                   size_max=fit[0], size_min=fit[0], color=t['muted'], pitch=1.4)
    _ne_page(c, meta)


def neon_stats(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.text(140, 44, 680, 16, f'// ЦИФРЫ {meta["number"]}', font=t['mono'], size_max=9.5,
           size_min=9, color=t['accent2'], pitch=1.2, align='c')
    c.text(120, 68, 720, 72, content['title'], font=t['display'], bold=True, size_max=28,
           size_min=17, color=t['ink'], pitch=1.16, align='c')
    items = content['metrics']
    n = len(items)
    gap = 16
    cw = (840 - (n - 1) * gap) / n
    top = 176
    value_fits = c.fit_group([m['value'] for m in items], cw - 14, 96, family=t['display'],
                             bold=True, size_max=52, size_min=24, pitch=1.05)
    label_fits = c.fit_group([m['label'] for m in items], cw - 14, 112, family=t['body'],
                             bold=False, size_max=14, size_min=10.5, pitch=1.42)
    for i, item in enumerate(items):
        x = 60 + i * (cw + gap)
        color = t['accent'] if i % 2 == 0 else t['accent2']
        c.rect(x, top, cw, 3, color)
        c.text(x, top + 18, cw - 14, 96, item['value'], font=t['display'], bold=True,
               size_max=value_fits[i][0], size_min=value_fits[i][0], color=t['accent_text'],
               pitch=1.05)
        c.text(x, top + 126, cw - 14, 112, item['label'], font=t['body'],
               size_max=label_fits[i][0], size_min=label_fits[i][0], color=t['muted'], pitch=1.42)
    _ne_page(c, meta)


def neon_steps(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.text(60, 44, 760, 14, f'// ЭТАПЫ {meta["number"]}', font=t['mono'], size_max=9.5,
           size_min=9, color=t['accent2'], pitch=1.2)
    c.text(60, 68, 840, 72, content['title'], font=t['display'], bold=True, size_max=28,
           size_min=17, color=t['ink'], pitch=1.16)
    items = content['steps']
    n = len(items)
    gap = 18
    cw = (840 - (n - 1) * gap) / n
    title_fits = c.fit_group([i.get('title', '') for i in items], cw - 8, 46, family=t['body'],
                             bold=True, size_max=16, size_min=11.5, pitch=1.24)
    text_fits = c.fit_group([i.get('text', '') for i in items], cw - 8, 200, family=t['body'],
                            bold=False, size_max=12.8, size_min=10.5, pitch=1.42)
    for i, item in enumerate(items):
        x = 60 + i * (cw + gap)
        color = t['accent'] if i % 2 == 0 else t['accent2']
        c.ellipse(x, 164, 46, None, line=color, line_w=1.4)
        c.ellipse(x + 4, 168, 38, color, alpha=0.20)
        c.text(x, 164, 46, 46, f'{i + 1}', font=t['display'], bold=True, size_max=18, size_min=14,
               color=color, pitch=1.0, align='c', anchor='m')
        if i < n - 1:
            c.rect(x + 46, 186, gap, 1.0, t['line'])
        if item.get('title'):
            c.text(x, 226, cw - 8, 46, item['title'], font=t['body'], bold=True,
                   size_max=title_fits[i][0], size_min=title_fits[i][0], color=t['ink'], pitch=1.24)
        if item.get('text'):
            c.text(x, 278, cw - 8, 200, item['text'], font=t['body'], size_max=text_fits[i][0],
                   size_min=text_fits[i][0], color=t['muted'], pitch=1.42)
    _ne_page(c, meta)


def neon_compare(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.text(60, 44, 760, 14, f'// СРАВНЕНИЕ {meta["number"]}', font=t['mono'], size_max=9.5,
           size_min=9, color=t['accent2'], pitch=1.2)
    c.text(60, 68, 840, 64, content['title'], font=t['display'], bold=True, size_max=26,
           size_min=16, color=t['ink'], pitch=1.16)
    left, right = content['left'], content['right']
    c.rect(480, 144, 1.2, 346, t['line'])
    c.text(60, 144, 400, 40, left['title'], font=t['display'], bold=True, size_max=22,
           size_min=14, color=t['accent_text'], pitch=1.16)
    c.text(500, 144, 400, 40, right['title'], font=t['display'], bold=True, size_max=22,
           size_min=14, color=t['accent2'], pitch=1.16)
    c.rect(60, 190, 400, 1.4, t['accent'])
    c.rect(500, 190, 400, 1.4, t['accent2'])
    max_rows = max(len(left['items']), len(right['items']))
    gap = 10
    row_h = (490 - 216 - (max_rows - 1) * gap) / max_rows
    item_fits = c.fit_group(left['items'] + right['items'], 376, row_h - 2, family=t['body'],
                            bold=False, size_max=14, size_min=10.5, pitch=1.42)
    for panel_index, (x, panel, color) in enumerate(((60, left, t['accent_text']),
                                                     (500, right, t['accent2']))):
        offset = 0 if panel_index == 0 else len(left['items'])
        for j, text in enumerate(panel['items']):
            y = 216 + j * (row_h + gap)
            c.rect(x, y + 7, 6, 6, color)
            c.text(x + 18, y, 376, row_h, text, font=t['body'],
                   size_max=item_fits[offset + j][0], size_min=item_fits[offset + j][0],
                   color=t['ink'], pitch=1.42)
            if j < len(panel['items']) - 1:
                c.rect(x + 18, y + row_h + gap / 2 - 0.3, 376, 0.7, t['line'])
    _ne_page(c, meta)


def neon_quote(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.text(120, 76, 720, 16, content['title'].upper(), font=t['mono'], size_max=9.5, size_min=9,
           color=t['accent2'], pitch=1.2, align='c')
    _ne_frame(c, 100, 100, 760, 308, t['accent2'], radius=20)
    c.text(140, 128, 680, 200, content['text'], font=t['display'], bold=True, size_max=30,
           size_min=18, color=t['ink'], pitch=1.28, align='c')
    c.rect(430, 344, 100, 2, t['accent'])
    if content.get('source'):
        c.text(180, 358, 600, 36, content['source'], font=t['mono'], size_max=10.5, size_min=9,
               color=t['muted'], pitch=1.3, align='c')
    _ne_page(c, meta)


# ====================================================================== ЖУРНАЛ (magazine)
def _mg_page(c, meta, *, x=800, align='r', color=None):
    t = c.theme
    c.text(x, 506, 100, 14, f'{meta["number"]} / {meta["total"]}', font=t['mono'], size_max=9.2,
           size_min=9, color=color or t['muted'], pitch=1.1, align=align)


def magazine_cover(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.image(0, 0, 960, 540, data, mask='rect')
    c.rect(0, 0, 960, 540, '0F1F19', alpha=0.22)
    c.rect(36, 64, 430, 412, t['bg'], radius=28)
    c.text(66, 88, 370, 14, 'ЖУРНАЛ · ПРЕЗЕНТАЦИЯ', font=t['mono'], size_max=9.2, size_min=9,
           color=t['accent_text'], pitch=1.2)
    c.text(66, 112, 370, 190, content['title'], font=t['display'], size_max=42, size_min=22,
           color=t['ink'], pitch=1.08)
    c.rect(66, 310, 90, 2, t['accent2'])
    if content.get('subtitle'):
        c.text(66, 326, 360, 76, content['subtitle'], font=t['body'], size_max=14, size_min=10.5,
               color=t['muted'], pitch=1.42)
    c.text(66, 432, 360, 28, meta.get('subject') or 'Презентация', font=t['accent_font'],
           size_max=22, size_min=15, color=t['accent_text'], pitch=1.1)
    c.rect(770, 490, 148, 30, t['bg'], radius=15)
    c.text(770, 490, 148, 30, f'{meta["number"]} / {meta["total"]}', font=t['mono'],
           size_max=9.2, size_min=9, color=t['ink'], pitch=1.1, align='c', anchor='m')


def magazine_closing(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(60, 50, 780, 100, content['title'], font=t['display'], size_max=40, size_min=22,
           color=t['ink'], pitch=1.1)
    if content.get('subtitle'):
        c.text(60, 156, 620, 48, content['subtitle'], font=t['accent_font'], size_max=26,
               size_min=16, color=t['accent_text'], pitch=1.15)
    c.rect(60, 220, 840, 1.0, t['accent2'])
    items = content.get('bullets') or []
    cells = card_cells(len(items), 60, 242, 840, 250, 16)
    for i, (item, (x, y, w, h)) in enumerate(zip(items, cells)):
        c.rect(x, y, w, h, t['surface'], radius=20)
        c.rect(x + 20, y, 42, 2, t['accent2'])
        c.text(x + 20, y + 12, 56, 38, f'{i + 1:02d}', font=t['accent_font'], size_max=24,
               size_min=16, color=t['accent_text'], pitch=1.0)
        fit = c.fit_group([item], w - 40, h - 74, family=t['body'], bold=False, size_max=13.2,
                          size_min=10.5, pitch=1.42)[0]
        c.text(x + 20, y + 58, w - 40, h - 68, item, font=t['body'], size_max=fit[0],
               size_min=fit[0], color=t['ink'], pitch=1.42)
    _mg_page(c, meta)


def magazine_section(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(60, 54, 420, 14, 'РАЗДЕЛ', font=t['mono'], size_max=9.5, size_min=9,
           color=t['accent_text'], pitch=1.2)
    c.text(60, 84, 400, 170, content['title'], font=t['display'], size_max=42, size_min=22,
           color=t['ink'], pitch=1.1)
    c.rect(60, 274, 90, 2, t['accent2'])
    if content.get('subtitle'):
        c.text(60, 292, 380, 96, content['subtitle'], font=t['accent_font'], size_max=26,
               size_min=16, color=t['accent_text'], pitch=1.16)
    c.rect(500, 66, 404, 404, t['accent2'], radius=32)
    c.image(484, 52, 404, 404, data, mask='roundrect', radius=32)
    _mg_page(c, meta)


def magazine_statement(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.rect(0, 0, 960, 210, t['accent'])
    c.text(100, 46, 760, 124, content['title'], font=t['display'], size_max=38, size_min=21,
           color='F7F5F0', pitch=1.12, align='c')
    c.rect(450, 236, 60, 3, t['accent2'])
    c.text(140, 262, 680, 180, content['text'], font=t['body'], size_max=15.5, size_min=11,
           color=t['ink'], pitch=1.48, align='c')
    _mg_page(c, meta)


def magazine_bullets(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(60, 44, 760, 64, content['title'], font=t['display'], size_max=30, size_min=18,
           color=t['ink'], pitch=1.1)
    top = 132
    if content.get('lead'):
        c.text(60, 112, 720, 46, content['lead'], font=t['accent_font'], size_max=24,
               size_min=15, color=t['accent_text'], pitch=1.14)
        top = 188
    c.rect(60, top - 16, 840, 1.0, t['accent2'])
    items = content.get('bullets') or []
    n = len(items)
    if n:
        middle = (n + 1) // 2
        columns = [items[:middle], items[middle:]]
        c.rect(479, top, 1.0, 492 - top, t['accent2'])
        for column_index, (x, column) in enumerate(((60, columns[0]), (508, columns[1]))):
            if not column:
                continue
            rows = len(column)
            gap = 10
            row_h = (492 - top - (rows - 1) * gap) / rows
            fits = c.fit_group(column, 332, row_h - 2, family=t['body'], bold=False, size_max=14,
                               size_min=10.5, pitch=1.42)
            for i, (text, fit) in enumerate(zip(column, fits)):
                y = top + i * (row_h + gap)
                c.text(x, y + 2, 40, 16, f'{(column_index * middle + i + 1):02d}', font=t['mono'],
                       bold=True, size_max=10.5, size_min=9.5, color=t['accent_text'], pitch=1.15)
                c.text(x + 48, y, 332, row_h, text, font=t['body'], size_max=fit[0],
                       size_min=fit[0], color=t['ink'], pitch=1.42)
    _mg_page(c, meta)


def magazine_split_photo(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.rect(66, 76, 400, 400, t['accent2'], radius=26)
    c.image(60, 70, 400, 400, data, mask='roundrect', radius=24)
    c.text(510, 84, 390, 14, (meta.get('subject') or 'Презентация').upper(), font=t['mono'],
           size_max=9.2, size_min=9, color=t['accent_text'], pitch=1.2)
    c.text(510, 110, 390, 150, content['title'], font=t['display'], size_max=34, size_min=19,
           color=t['ink'], pitch=1.12)
    c.rect(510, 272, 90, 2, t['accent2'])
    c.text(510, 290, 390, 190, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.45)
    _mg_page(c, meta)


def magazine_photo_bleed_left(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.image(560, 0, 400, 540, data, mask='rect')
    c.rect(556, 0, 4, 540, t['accent2'])
    c.text(60, 84, 440, 14, (meta.get('subject') or 'Презентация').upper(), font=t['mono'],
           size_max=9.2, size_min=9, color=t['accent_text'], pitch=1.2)
    c.text(60, 110, 450, 150, content['title'], font=t['display'], size_max=34, size_min=19,
           color=t['ink'], pitch=1.12)
    c.rect(60, 272, 90, 2, t['accent2'])
    c.text(60, 290, 440, 190, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.45)
    _mg_page(c, meta, x=60, align='l')


def magazine_photo_circle(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.ellipse(566, 92, 348, None, line=t['accent2'], line_w=1.4)
    c.image(580, 106, 320, 320, data, mask='circle')
    c.text(60, 92, 450, 14, (meta.get('subject') or 'Презентация').upper(), font=t['mono'],
           size_max=9.2, size_min=9, color=t['accent_text'], pitch=1.2)
    c.text(60, 118, 450, 140, content['title'], font=t['display'], size_max=32, size_min=18,
           color=t['ink'], pitch=1.12)
    c.rect(60, 270, 90, 2, t['accent2'])
    c.text(60, 288, 450, 190, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.45)
    _mg_page(c, meta)


def magazine_photo_full(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.image(0, 0, 960, 540, data, mask='rect')
    c.rect(0, 0, 960, 540, '0F1F19', alpha=0.28)
    c.rect(0, 336, 960, 204, t['bg'])
    c.rect(60, 312, 120, 4, t['accent2'])
    c.text(60, 356, 620, 86, content['title'], font=t['display'], size_max=34, size_min=20,
           color=t['ink'], pitch=1.1)
    if content.get('subtitle'):
        c.text(60, 448, 560, 42, content['subtitle'], font=t['accent_font'], size_max=26,
               size_min=16, color=t['accent_text'], pitch=1.16)
    _mg_page(c, meta, color=t['ink'])


def magazine_cards(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(60, 44, 700, 62, content['title'], font=t['display'], size_max=30, size_min=18,
           color=t['ink'], pitch=1.1)
    items = content['cards']
    cells = card_cells(len(items), 60, 120, 840, 372, 18)
    for i, (item, (x, y, w, h)) in enumerate(zip(items, cells)):
        c.rect(x, y, w, h, t['surface'], radius=24)
        c.ellipse(x + 20, y + 20, 44, t['accent'] if i % 2 == 0 else t['accent2'])
        c.icon(item.get('icon') or base._CARD_ICONS[i % len(base._CARD_ICONS)], x + 31, y + 31, 22,
               'F7F5F0', 1.7)
        c.text(x + w - 66, y + 22, 50, 36, f'{i + 1:02d}', font=t['accent_font'], size_max=22,
               size_min=15, color=t['accent_text'], pitch=1.0, align='r')
        if item.get('title'):
            fit = c.fit_group([item['title']], w - 40, 44, family=t['display'], bold=False,
                              size_max=21, size_min=13, pitch=1.1)[0]
            c.text(x + 20, y + 74, w - 40, 44, item['title'], font=t['display'], size_max=fit[0],
                   size_min=fit[0], color=t['ink'], pitch=1.1)
        if item.get('text'):
            fit = c.fit_group([item['text']], w - 40, h - 130, family=t['body'], bold=False,
                              size_max=12.8, size_min=10.5, pitch=1.42)[0]
            c.text(x + 20, y + 120, w - 40, h - 130, item['text'], font=t['body'],
                   size_max=fit[0], size_min=fit[0], color=t['muted'], pitch=1.42)
    _mg_page(c, meta)


def magazine_stats(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(60, 44, 700, 62, content['title'], font=t['display'], size_max=30, size_min=18,
           color=t['ink'], pitch=1.1)
    c.rect(60, 112, 90, 2, t['accent2'])
    items = content['metrics']
    n = len(items)
    gap = 24
    cw = (840 - (n - 1) * gap) / n
    value_fits = c.fit_group([m['value'] for m in items], cw - 8, 96, family=t['display'],
                             bold=False, size_max=56, size_min=26, pitch=1.05)
    label_fits = c.fit_group([m['label'] for m in items], cw - 8, 150, family=t['body'],
                             bold=False, size_max=13.8, size_min=10.5, pitch=1.42)
    top = 154
    for i, item in enumerate(items):
        x = 60 + i * (cw + gap)
        if i:
            c.rect(x - gap / 2, 166, 1.0, 260, t['line'])
        c.rect(x, top, 48, 3, t['accent'] if i % 2 == 0 else t['accent2'])
        c.text(x, 170, cw - 8, 96, item['value'], font=t['display'], size_max=value_fits[i][0],
               size_min=value_fits[i][0], color=t['accent_text'], pitch=1.05)
        c.text(x, 276, cw - 8, 150, item['label'], font=t['body'], size_max=label_fits[i][0],
               size_min=label_fits[i][0], color=t['muted'], pitch=1.42)
    _mg_page(c, meta)


def magazine_steps(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(60, 44, 700, 62, content['title'], font=t['display'], size_max=30, size_min=18,
           color=t['ink'], pitch=1.1)
    c.rect(60, 112, 90, 2, t['accent2'])
    items = content['steps']
    n = len(items)
    gap = 20
    cw = (840 - (n - 1) * gap) / n
    title_fits = c.fit_group([i.get('title', '') for i in items], cw - 6, 44, family=t['body'],
                             bold=True, size_max=16, size_min=11.5, pitch=1.25)
    text_fits = c.fit_group([i.get('text', '') for i in items], cw - 6, 210, family=t['body'],
                            bold=False, size_max=13, size_min=10.5, pitch=1.42)
    for i, item in enumerate(items):
        x = 60 + i * (cw + gap)
        c.text(x, 144, cw - 6, 34, f'{i + 1:02d}', font=t['display'], size_max=24, size_min=16,
               color=t['accent_text'], pitch=1.0)
        c.rect(x, 186, cw - 20, 1.0, t['accent2'])
        if item.get('title'):
            c.text(x, 198, cw - 6, 44, item['title'], font=t['body'], bold=True,
                   size_max=title_fits[i][0], size_min=title_fits[i][0], color=t['ink'], pitch=1.25)
        if item.get('text'):
            c.text(x, 246, cw - 6, 210, item['text'], font=t['body'], size_max=text_fits[i][0],
                   size_min=text_fits[i][0], color=t['muted'], pitch=1.42)
    _mg_page(c, meta)


def magazine_compare(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(60, 44, 760, 62, content['title'], font=t['display'], size_max=28, size_min=17,
           color=t['ink'], pitch=1.1)
    left, right = content['left'], content['right']
    py, ph, pw = 118, 374, 402
    max_rows = max(len(left['items']), len(right['items']))
    gap = 8
    row_h = (ph - 86 - 20 - (max_rows - 1) * gap) / max_rows
    item_fits = c.fit_group(left['items'] + right['items'], pw - 72, row_h - 2, family=t['body'],
                            bold=False, size_max=14, size_min=10.5, pitch=1.42)
    for panel_index, (x, panel, fill, fg, dot) in enumerate((
            (60, left, t['accent'], 'F7F5F0', t['accent2']),
            (498, right, t['surface'], t['ink'], t['accent']))):
        c.rect(x, py, pw, ph, fill, radius=28,
               line=t['accent2'] if panel_index == 1 else None, line_w=1.2)
        c.text(x + 24, py + 22, pw - 48, 42, panel['title'], font=t['display'], size_max=22,
               size_min=14, color=fg, pitch=1.12)
        c.rect(x + 24, py + 68, 44, 2, dot)
        offset = 0 if panel_index == 0 else len(left['items'])
        for j, text in enumerate(panel['items']):
            yy = py + 86 + j * (row_h + gap)
            c.ellipse(x + 26, yy + 7, 6, dot)
            c.text(x + 44, yy, pw - 68, row_h, text, font=t['body'],
                   size_max=item_fits[offset + j][0], size_min=item_fits[offset + j][0],
                   color=fg, pitch=1.42)
    _mg_page(c, meta)


def magazine_quote(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(120, 40, 720, 14, content['title'].upper(), font=t['mono'], size_max=9.5, size_min=9,
           color=t['accent_text'], pitch=1.2, align='c')
    c.text(56, 58, 110, 82, '“', font=t['display'], size_max=82, size_min=50,
           color=t['accent2'], pitch=1.0, align='l')
    c.rect(450, 136, 60, 2, t['accent2'])
    c.text(100, 152, 760, 190, content['text'], font=t['accent_font'], size_max=38, size_min=20,
           color=t['ink'], pitch=1.2, align='c')
    if content.get('source'):
        c.text(180, 366, 600, 40, content['source'], font=t['body'], size_max=13.5,
               size_min=10.5, color=t['accent_text'], pitch=1.35, align='c')
    _mg_page(c, meta)


RENDERERS = {
    'neon': {
        'cover': neon_cover, 'closing': neon_closing, 'section': neon_section,
        'statement': neon_statement, 'bullets': neon_bullets, 'split_photo': neon_split_photo,
        'photo_bleed_left': neon_photo_bleed_left, 'photo_circle': neon_photo_circle,
        'photo_full': neon_photo_full, 'cards': neon_cards, 'stats': neon_stats,
        'steps': neon_steps, 'quote': neon_quote, 'compare': neon_compare,
    },
    'magazine': {
        'cover': magazine_cover, 'closing': magazine_closing, 'section': magazine_section,
        'statement': magazine_statement, 'bullets': magazine_bullets,
        'split_photo': magazine_split_photo, 'photo_bleed_left': magazine_photo_bleed_left,
        'photo_circle': magazine_photo_circle, 'photo_full': magazine_photo_full,
        'cards': magazine_cards, 'stats': magazine_stats, 'steps': magazine_steps,
        'quote': magazine_quote, 'compare': magazine_compare,
    },
}

WIDE = ('1536x864', '16:9')
PORTRAIT = ('1024x1368', '3:4')
SQUARE = ('1024x1024', '1:1')
IMAGE_SPECS = {}
for _v in ('neon', 'magazine'):
    IMAGE_SPECS[(_v, 'cover')] = WIDE + ('широкий горизонтальный кадр 16:9',)
    IMAGE_SPECS[(_v, 'section')] = WIDE + ('широкий тематический кадр 16:9 для раздела',)
    IMAGE_SPECS[(_v, 'photo_full')] = WIDE + ('панорамный кадр 16:9',)
    IMAGE_SPECS[(_v, 'split_photo')] = PORTRAIT + ('вертикальный кадр 3:4',)
    IMAGE_SPECS[(_v, 'photo_bleed_left')] = PORTRAIT + ('вертикальный кадр 3:4 во всю высоту',)
    IMAGE_SPECS[(_v, 'photo_circle')] = SQUARE + ('квадратный кадр 1:1 в круге',)
IMAGE_SPECS[('neon', 'cover')] = WIDE + ('кадр 16:9 на весь слайд под неоновой рамкой',)
IMAGE_SPECS[('neon', 'split_photo')] = SQUARE + ('кадр 1:1 в неоновой рамке слева',)
IMAGE_SPECS[('neon', 'photo_bleed_left')] = SQUARE + ('кадр 1:1 в неоновой рамке справа',)
IMAGE_SPECS[('neon', 'photo_full')] = WIDE + ('кадр 16:9 на весь слайд под затемнением',)
IMAGE_SPECS[('magazine', 'cover')] = WIDE + ('кадр 16:9 на весь слайд, карточка с заголовком слева',)
IMAGE_SPECS[('magazine', 'section')] = SQUARE + ('квадратный кадр 1:1 в золотой рамке справа',)
IMAGE_SPECS[('magazine', 'split_photo')] = SQUARE + ('квадратный кадр 1:1 в золотой рамке слева',)
IMAGE_SPECS[('magazine', 'photo_circle')] = SQUARE + ('квадратный кадр 1:1 в круге справа',)
IMAGE_SPECS[('magazine', 'photo_bleed_left')] = PORTRAIT + ('вертикальный кадр 3:4 во всю высоту справа',)
IMAGE_SPECS[('magazine', 'photo_full')] = WIDE + ('кадр 16:9 на весь слайд, светлая полоса снизу',)
