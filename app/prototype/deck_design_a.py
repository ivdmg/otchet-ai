"""Redesigned layout sets for «Редакция» (editorial) and «Сетка» (grid).

Every layout has its own composition so these themes no longer share the base grid
with «Монохром». Boxes are disjoint, text fits by measurement, labels >= 9 pt.
"""
from __future__ import annotations
from . import native_presentations as base
from .deck_variants_modern import card_cells

# ================================================================== РЕДАКЦИЯ (editorial)
def _ed_page(c, meta, color=None):
    t = c.theme
    c.text(740, 506, 160, 14, f'— {meta["number"]} —', font=t['mono'], size_max=9.2, size_min=9,
           color=color or t['muted'], pitch=1.1, align='r')


def _ed_kicker(c, text, y=42, color=None):
    t = c.theme
    c.text(60, y, 840, 14, (text or 'Презентация').upper(), font=t['mono'], size_max=9.5,
           size_min=9, color=color or t['accent_text'], pitch=1.25, align='c')


def editorial_cover(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    _ed_kicker(c, meta.get('subject') or 'Презентация', 40)
    c.rect(300, 64, 360, 1.0, t['line'])
    c.text(120, 82, 720, 148, content['title'], font=t['display'], size_max=46, size_min=24,
           color=t['ink'], pitch=1.08, align='c')
    if content.get('subtitle'):
        c.text(190, 242, 580, 58, content['subtitle'], font=t['body'], size_max=15,
               size_min=10.5, color=t['muted'], pitch=1.42, align='c')
    c.rect(60, 314, 840, 1.0, t['line'])
    c.image(104, 330, 752, 152, data, mask='rect')
    c.rect(60, 482, 840, 1.0, t['line'])
    _ed_page(c, meta)


def editorial_closing(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.rect(60, 42, 840, 1.0, t['line'])
    c.text(140, 64, 680, 96, content['title'], font=t['display'], size_max=40, size_min=22,
           color=t['ink'], pitch=1.1, align='c')
    if content.get('subtitle'):
        c.text(190, 164, 580, 52, content['subtitle'], font=t['body'], size_max=15,
               size_min=10.5, color=t['muted'], pitch=1.42, align='c')
    c.rect(160, 228, 640, 1.0, t['line'])
    items = content.get('bullets') or []
    n = len(items)
    if n:
        top, gap = 240, 8
        row_h = (492 - top - (n - 1) * gap) / n
        fits = c.fit_group(items, 560, row_h - 2, family=t['body'], bold=False, size_max=13.8,
                           size_min=10.5, pitch=1.4)
        for i, (text, fit) in enumerate(zip(items, fits)):
            y = top + i * (row_h + gap)
            c.text(160, y + 1, 34, 16, f'{i + 1:02d}', font=t['mono'], size_max=10, size_min=9.5,
                   color=t['accent_text'], pitch=1.15)
            c.text(206, y, 560, row_h, text, font=t['body'], size_max=fit[0], size_min=fit[0],
                   color=t['ink'], pitch=1.4)
            if i < n - 1:
                c.rect(160, y + row_h + gap / 2 - 0.3, 640, 0.8, t['line'])
    _ed_page(c, meta)


def editorial_section(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    _ed_kicker(c, 'Раздел', 40)
    c.rect(60, 66, 840, 1.0, t['line'])
    c.rect(60, 72, 840, 0.5, t['line'])
    c.rect(90, 88, 780, 254, None, line=t['line'], line_w=1.0)
    c.image(96, 94, 768, 242, data, mask='rect')
    c.text(140, 354, 680, 76, content['title'], font=t['display'], size_max=34, size_min=20,
           color=t['ink'], pitch=1.08, align='c')
    c.rect(450, 438, 60, 2, t['accent'])
    c.text(190, 448, 580, 40, content['subtitle'], font=t['body'], size_max=13.5, size_min=10.5,
           color=t['muted'], pitch=1.35, align='c')
    _ed_page(c, meta)


def editorial_statement(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.rect(60, 52, 840, 1.0, t['line'])
    c.rect(60, 58, 840, 0.5, t['line'])
    c.rect(450, 82, 60, 2, t['accent'])
    c.text(130, 100, 700, 180, content['title'], font=t['display'], size_max=40, size_min=22,
           color=t['ink'], pitch=1.16, align='c')
    c.rect(300, 294, 360, 1.0, t['line'])
    c.text(170, 310, 620, 140, content['text'], font=t['body'], size_max=15.5, size_min=11,
           color=t['muted'], pitch=1.5, align='c')
    c.rect(60, 474, 840, 1.0, t['line'])
    _ed_page(c, meta)


def editorial_bullets(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(120, 48, 720, 66, content['title'], font=t['display'], size_max=32, size_min=18,
           color=t['ink'], pitch=1.08, align='c')
    c.rect(450, 124, 60, 2, t['accent'])
    top = 146
    if content.get('lead'):
        c.text(160, 140, 640, 44, content['lead'], font=t['body'], size_max=14, size_min=10.5,
               color=t['muted'], pitch=1.38, align='c')
        top = 196
    items = content.get('bullets') or []
    n = len(items)
    if n:
        middle = (n + 1) // 2
        columns = [items[:middle], items[middle:]]
        c.rect(479, top, 1.0, 492 - top, t['line'])
        for column_index, (x, column) in enumerate(((120, columns[0]), (512, columns[1]))):
            if not column:
                continue
            rows = len(column)
            gap = 8
            row_h = (492 - top - (rows - 1) * gap) / rows
            fits = c.fit_group(column, 322, row_h - 2, family=t['body'], bold=False, size_max=14,
                               size_min=10.5, pitch=1.4)
            for i, (text, fit) in enumerate(zip(column, fits)):
                y = top + i * (row_h + gap)
                c.rect(x, y + 7, 5, 5, t['accent'])
                c.text(x + 16, y, 322, row_h, text, font=t['body'], size_max=fit[0],
                       size_min=fit[0], color=t['ink'], pitch=1.4)
    _ed_page(c, meta)


def editorial_split_photo(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.image(560, 96, 320, 400, data, mask='rect')
    c.rect(554, 90, 332, 412, None, line=t['line'], line_w=1.0)
    c.text(60, 96, 460, 14, (meta.get('subject') or 'Презентация').upper(), font=t['mono'],
           size_max=9.2, size_min=9, color=t['accent_text'], pitch=1.15)
    c.text(60, 122, 460, 156, content['title'], font=t['display'], size_max=34, size_min=19,
           color=t['ink'], pitch=1.12)
    c.rect(60, 292, 60, 2, t['accent'])
    c.text(60, 310, 460, 172, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.45)
    _ed_page(c, meta)


def editorial_photo_bleed_left(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.image(0, 0, 400, 540, data, mask='rect')
    c.rect(400, 0, 4, 540, t['accent'])
    c.text(456, 96, 440, 14, (meta.get('subject') or 'Презентация').upper(), font=t['mono'],
           size_max=9.2, size_min=9, color=t['accent_text'], pitch=1.15)
    c.text(456, 122, 440, 156, content['title'], font=t['display'], size_max=34, size_min=19,
           color=t['ink'], pitch=1.12)
    c.rect(456, 292, 60, 2, t['accent'])
    c.text(456, 310, 440, 172, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.45)
    _ed_page(c, meta)


def editorial_photo_circle(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(140, 44, 680, 68, content['title'], font=t['display'], size_max=30, size_min=18,
           color=t['ink'], pitch=1.08, align='c')
    c.ellipse(318, 122, 324, None, line=t['accent'], line_w=1.2)
    c.image(330, 134, 300, 300, data, mask='circle')
    c.text(180, 450, 600, 42, content['text'], font=t['body'], size_max=14, size_min=10.5,
           color=t['muted'], pitch=1.35, align='c')
    _ed_page(c, meta)


def editorial_photo_full(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.image(0, 0, 960, 540, data, mask='rect')
    c.rect(0, 0, 960, 540, '1F1B16', alpha=0.25)
    c.rect(120, 306, 720, 186, t['bg'])
    c.rect(120, 306, 720, 186, None, line=t['ink'], line_w=0.8)
    c.text(150, 322, 660, 72, content['title'], font=t['display'], size_max=30, size_min=18,
           color=t['ink'], pitch=1.08, align='c')
    c.text(190, 396, 580, 40, content['subtitle'], font=t['body'], size_max=14, size_min=10.5,
           color=t['muted'], pitch=1.35, align='c')
    c.text(740, 462, 80, 14, meta['number'], font=t['mono'], size_max=9.2, size_min=9,
           color=t['muted'], pitch=1.1, align='r')


def editorial_cards(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(120, 44, 720, 64, content['title'], font=t['display'], size_max=30, size_min=18,
           color=t['ink'], pitch=1.08, align='c')
    c.rect(450, 114, 60, 2, t['accent'])
    items = content['cards']
    cells = card_cells(len(items), 60, 134, 840, 358, 20)
    for i, (item, (x, y, w, h)) in enumerate(zip(items, cells)):
        c.rect(x, y, w, 1.2, t['ink'])
        c.text(x, y + 14, 44, 14, f'{i + 1:02d}', font=t['mono'], size_max=9.5, size_min=9,
               color=t['accent_text'], pitch=1.15)
        c.icon(item.get('icon') or base._CARD_ICONS[i % len(base._CARD_ICONS)], x + w - 24, y + 12,
               18, t['muted'], 1.5)
        if item.get('title'):
            fit = c.fit_group([item['title']], w - 8, 46, family=t['display'], bold=False,
                              size_max=21, size_min=13, pitch=1.12)[0]
            c.text(x, y + 36, w - 8, 46, item['title'], font=t['display'], size_max=fit[0],
                   size_min=fit[0], color=t['ink'], pitch=1.12)
        if item.get('text'):
            fit = c.fit_group([item['text']], w - 8, h - 94, family=t['body'], bold=False,
                              size_max=13.2, size_min=10.5, pitch=1.42)[0]
            c.text(x, y + 88, w - 8, h - 94, item['text'], font=t['body'], size_max=fit[0],
                   size_min=fit[0], color=t['muted'], pitch=1.42)
    _ed_page(c, meta)


def editorial_stats(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(120, 46, 720, 64, content['title'], font=t['display'], size_max=30, size_min=18,
           color=t['ink'], pitch=1.08, align='c')
    c.rect(450, 116, 60, 2, t['accent'])
    items = content['metrics']
    n = len(items)
    gap = 24
    cw = (760 - (n - 1) * gap) / n
    value_fits = c.fit_group([m['value'] for m in items], cw - 12, 90, family=t['display'],
                             bold=False, size_max=54, size_min=26, pitch=1.05)
    label_fits = c.fit_group([m['label'] for m in items], cw - 12, 132, family=t['body'],
                             bold=False, size_max=14, size_min=10.5, pitch=1.42)
    for i, item in enumerate(items):
        x = 100 + i * (cw + gap)
        if i:
            c.rect(x - gap / 2, 176, 1.0, 236, t['line'])
        c.text(x, 170, cw - 12, 90, item['value'], font=t['display'], size_max=value_fits[i][0],
               size_min=value_fits[i][0], color=t['accent_text'], pitch=1.05, align='c')
        c.text(x, 276, cw - 12, 132, item['label'], font=t['body'], size_max=label_fits[i][0],
               size_min=label_fits[i][0], color=t['muted'], pitch=1.42, align='c')
    _ed_page(c, meta)


def editorial_steps(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(120, 46, 720, 64, content['title'], font=t['display'], size_max=30, size_min=18,
           color=t['ink'], pitch=1.08, align='c')
    c.rect(450, 116, 60, 2, t['accent'])
    items = content['steps']
    n = len(items)
    top, gap = 150, 8
    row_h = (492 - top - (n - 1) * gap) / n
    title_fits = c.fit_group([i.get('title', '') for i in items], 500, 26, family=t['body'],
                             bold=True, size_max=15.5, size_min=11, pitch=1.25)
    text_fits = c.fit_group([i.get('text', '') for i in items], 500, row_h - 30, family=t['body'],
                            bold=False, size_max=12.8, size_min=10.5, pitch=1.42)
    for i, item in enumerate(items):
        y = top + i * (row_h + gap)
        c.text(160, y - 2, 64, 40, f'{i + 1:02d}', font=t['display'], size_max=28, size_min=18,
               color=t['accent_text'], pitch=1.0)
        if item.get('title'):
            c.text(240, y, 500, 26, item['title'], font=t['body'], bold=True,
                   size_max=title_fits[i][0], size_min=title_fits[i][0], color=t['ink'], pitch=1.25)
        if item.get('text'):
            c.text(240, y + 28, 500, row_h - 30, item['text'], font=t['body'],
                   size_max=text_fits[i][0], size_min=text_fits[i][0], color=t['muted'], pitch=1.42)
        if i < n - 1:
            c.rect(160, y + row_h + gap / 2 - 0.3, 580, 0.8, t['line'])
    _ed_page(c, meta)


def editorial_compare(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(120, 46, 720, 64, content['title'], font=t['display'], size_max=30, size_min=18,
           color=t['ink'], pitch=1.08, align='c')
    c.rect(450, 116, 60, 2, t['accent'])
    left, right = content['left'], content['right']
    c.rect(479, 152, 1.0, 330, t['line'])
    pw = 360
    max_rows = max(len(left['items']), len(right['items']))
    gap = 10
    row_h = (492 - 232 - (max_rows - 1) * gap) / max_rows
    item_fits = c.fit_group(left['items'] + right['items'], pw - 20, row_h - 2, family=t['body'],
                            bold=False, size_max=13.8, size_min=10.5, pitch=1.4)
    panels = ((100, left, t['accent_text'], t['ink']), (500, right, t['ink'], t['ink']))
    for panel_index, (x, panel, head_color, item_color) in enumerate(panels):
        c.text(x, 150, pw, 42, panel['title'], font=t['display'], size_max=24, size_min=14,
               color=head_color, pitch=1.08, align='c')
        c.rect(x + 140, 200, 80, 1.4, t['line'])
        offset = 0 if panel_index == 0 else len(left['items'])
        for j, text in enumerate(panel['items']):
            y = 232 + j * (row_h + gap)
            c.rect(x, y + 7, 5, 5, t['accent'])
            c.text(x + 16, y, pw - 16, row_h, text, font=t['body'],
                   size_max=item_fits[offset + j][0], size_min=item_fits[offset + j][0],
                   color=item_color, pitch=1.4)
    _ed_page(c, meta)


def editorial_quote(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.rect(60, 52, 840, 1.0, t['line'])
    c.rect(60, 58, 840, 0.5, t['line'])
    c.text(120, 70, 720, 14, content['title'].upper(), font=t['mono'], size_max=9.5, size_min=9,
           color=t['accent_text'], pitch=1.2, align='c')
    c.text(100, 96, 760, 226, content['text'], font=t['display'], size_max=36, size_min=19,
           color=t['ink'], pitch=1.18, align='c')
    c.rect(300, 344, 360, 1.0, t['line'])
    c.rect(450, 343, 60, 3, t['accent'])
    if content.get('source'):
        c.text(180, 360, 600, 40, content['source'], font=t['body'], size_max=13.5,
               size_min=10.5, color=t['muted'], pitch=1.4, align='c')
    c.rect(60, 474, 840, 1.0, t['line'])
    _ed_page(c, meta)


# ======================================================================= СЕТКА (grid)
def _gr_grid(c):
    t = c.theme
    for index in range(1, 12):
        c.rect(index * 80, 0, 0.6, 540, t['line'], alpha=0.55)
    for index in range(1, 6):
        c.rect(0, index * 90, 960, 0.6, t['line'], alpha=0.55)


def _gr_page(c, meta, color=None):
    t = c.theme
    c.text(812, 508, 100, 14, f'{meta["number"]} / {meta["total"]}', font=t['mono'], size_max=9.2,
           size_min=9, color=color or t['ink'], pitch=1.1, align='r')


def _gr_marks(c, x, y, w, h, color, *, size=12, thickness=1.4):
    for (cx, cy, dx, dy) in ((x, y, 1, 1), (x + w, y, -1, 1), (x, y + h, 1, -1), (x + w, y + h, -1, -1)):
        c.rect(min(cx, cx + dx * size), cy if dy > 0 else cy - thickness, size, thickness, color)
        c.rect(cx if dx > 0 else cx - thickness, min(cy, cy + dy * size), thickness, size, color)


def grid_cover(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    _gr_grid(c)
    c.rect(0, 0, 332, 540, t['accent'])
    c.text(48, 72, 236, 14, 'ПРЕЗЕНТАЦИЯ', font=t['mono'], size_max=9.5, size_min=9,
           color='FFFFFF', pitch=1.2)
    c.text(48, 112, 240, 250, content['title'], font=t['display'], bold=True, size_max=38,
           size_min=22, color='FFFFFF', pitch=1.12)
    c.rect(48, 384, 48, 4, 'FFFFFF')
    c.rect(404, 72, 496, 326, t['accent'])
    c.image(392, 60, 496, 326, data, mask='rect')
    _gr_marks(c, 392, 60, 496, 326, 'FFFFFF', size=14, thickness=1.6)
    c.text(392, 414, 496, 66, content['subtitle'], font=t['body'], size_max=17, size_min=11,
           color=t['ink'], pitch=1.35, align='l')
    _gr_page(c, meta)


def grid_closing(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    _gr_grid(c)
    c.text(60, 52, 780, 90, content['title'], font=t['display'], bold=True, size_max=40,
           size_min=22, color=t['ink'], pitch=1.08)
    if content.get('subtitle'):
        c.text(60, 148, 620, 50, content['subtitle'], font=t['body'], size_max=15, size_min=10.5,
               color=t['muted'], pitch=1.4)
    items = content.get('bullets') or []
    n = len(items)
    if n:
        top, gap = 226, 10
        row_h = (492 - top - (n - 1) * gap) / n
        fits = c.fit_group(items, 740, row_h - 12, family=t['body'], bold=False, size_max=14.5,
                           size_min=10.5, pitch=1.38)
        for i, (text, fit) in enumerate(zip(items, fits)):
            y = top + i * (row_h + gap)
            c.rect(60, y, 840, row_h, 'FFFFFF', line=t['line'], line_w=1.0, radius=8)
            c.rect(60, y, 6, row_h, t['accent'])
            c.icon('circle-check', 80, y + row_h / 2 - 10, 20, t['accent'], 1.8)
            c.text(112, y + 6, 764, row_h - 12, text, font=t['body'], size_max=fit[0],
                   size_min=fit[0], color=t['ink'], pitch=1.38, anchor='m')
    _gr_page(c, meta)


def grid_section(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.image(0, 0, 520, 540, data, mask='rect')
    c.rect(520, 0, 440, 540, t['accent'])
    c.text(556, 112, 368, 14, 'РАЗДЕЛ', font=t['mono'], size_max=9.5, size_min=9,
           color='FFFFFF', pitch=1.2)
    c.rect(556, 136, 48, 4, 'FFFFFF')
    c.text(556, 154, 368, 190, content['title'], font=t['display'], bold=True, size_max=34,
           size_min=20, color='FFFFFF', pitch=1.12)
    c.rect(556, 352, 200, 1.5, 'BFD2FF')
    c.text(556, 370, 340, 104, content['subtitle'], font=t['body'], size_max=14.5, size_min=10.5,
           color='E6EEFF', pitch=1.42)
    _gr_page(c, meta, 'FFFFFF')


def grid_statement(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    _gr_grid(c)
    c.rect(60, 84, 12, 186, t['accent'])
    c.text(96, 72, 780, 190, content['title'], font=t['display'], bold=True, size_max=42,
           size_min=22, color=t['ink'], pitch=1.1)
    c.rect(60, 288, 840, 3, t['accent'])
    c.text(60, 314, 640, 160, content['text'], font=t['body'], size_max=16, size_min=11,
           color=t['muted'], pitch=1.45)
    for row in range(4):
        for col in range(4):
            c.rect(748 + col * 22, 318 + row * 22, 6, 6, t['accent'] if (row + col) % 2 == 0 else t['line'])
    _gr_page(c, meta)


def grid_bullets(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    _gr_grid(c)
    c.text(60, 42, 700, 58, content['title'], font=t['display'], bold=True, size_max=30,
           size_min=18, color=t['ink'], pitch=1.08)
    c.rect(60, 106, 64, 4, t['accent'])
    top = 124
    if content.get('lead'):
        c.text(60, 116, 720, 36, content['lead'], font=t['body'], size_max=14, size_min=10.5,
               color=t['muted'], pitch=1.35)
        top = 164
    items = content.get('bullets') or []
    cells = card_cells(len(items), 60, top, 840, 492 - top, 16)
    for i, (item, (x, y, w, h)) in enumerate(zip(items, cells)):
        c.rect(x, y, w, h, 'FFFFFF', line=t['line'], line_w=1.0, radius=8)
        c.rect(x, y, 4, h, t['accent'])
        c.icon('check', x + 20, y + 18, 18, t['accent_text'], 2.0)
        fit = c.fit_group([item], w - 64, h - 24, family=t['body'], bold=False, size_max=14.5,
                          size_min=10.5, pitch=1.38)[0]
        c.text(x + 50, y + 4, w - 66, h - 12, item, font=t['body'], size_max=fit[0],
               size_min=fit[0], color=t['ink'], pitch=1.38, anchor='m')
    _gr_page(c, meta)


def grid_split_photo(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    _gr_grid(c)
    c.rect(200, 72, 600, 286, t['accent'])
    c.image(188, 60, 600, 286, data, mask='rect')
    _gr_marks(c, 188, 60, 600, 286, 'FFFFFF', size=14, thickness=1.6)
    c.text(60, 376, 420, 96, content['title'], font=t['display'], bold=True, size_max=28,
           size_min=17, color=t['ink'], pitch=1.1)
    c.rect(500, 382, 2, 96, t['accent'])
    c.text(528, 382, 372, 110, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.42)
    _gr_page(c, meta)


def grid_photo_bleed_left(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    _gr_grid(c)
    c.image(0, 0, 380, 540, data, mask='rect')
    c.rect(380, 0, 8, 540, t['accent'])
    c.text(432, 76, 470, 14, f'СЛАЙД {meta["number"]}', font=t['mono'], size_max=9.5,
           size_min=9, color=t['accent_text'], pitch=1.15)
    c.text(432, 102, 470, 140, content['title'], font=t['display'], bold=True, size_max=32,
           size_min=18, color=t['ink'], pitch=1.1)
    c.rect(432, 258, 56, 4, t['accent'])
    c.text(432, 278, 470, 190, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.45)
    _gr_page(c, meta)


def grid_photo_circle(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    _gr_grid(c)
    c.ellipse(530, 86, 372, None, line=t['accent'], line_w=3.0)
    c.ellipse(546, 102, 340, t['accent'])
    c.image(560, 116, 312, 312, data, mask='circle')
    c.text(60, 88, 430, 14, f'СЛАЙД {meta["number"]}', font=t['mono'], size_max=9.5,
           size_min=9, color=t['accent_text'], pitch=1.15)
    c.text(60, 114, 430, 150, content['title'], font=t['display'], bold=True, size_max=30,
           size_min=18, color=t['ink'], pitch=1.1)
    c.rect(60, 274, 56, 4, t['accent'])
    c.text(60, 294, 430, 180, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.45)
    _gr_page(c, meta)


def grid_photo_full(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.image(0, 0, 960, 540, data, mask='rect')
    c.rect(0, 0, 960, 540, '0D1220', alpha=0.45)
    c.rect(0, 0, 312, 540, t['accent'], alpha=0.94)
    c.text(40, 54, 236, 14, 'ФОТО', font=t['mono'], size_max=9.5, size_min=9, color='FFFFFF',
           pitch=1.2)
    c.text(40, 92, 240, 230, content['title'], font=t['display'], bold=True, size_max=34,
           size_min=20, color='FFFFFF', pitch=1.14)
    c.text(40, 336, 240, 120, content['subtitle'], font=t['body'], size_max=13.5, size_min=10.5,
           color='DCE6FF', pitch=1.4)
    c.rect(764, 498, 148, 24, '0D1220', radius=12, alpha=0.62)
    _gr_page(c, meta, 'FFFFFF')


def grid_cards(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    _gr_grid(c)
    c.text(60, 42, 700, 56, content['title'], font=t['display'], bold=True, size_max=28,
           size_min=17, color=t['ink'], pitch=1.08)
    c.rect(60, 102, 64, 4, t['accent'])
    items = content['cards']
    cells = card_cells(len(items), 60, 122, 840, 374, 16)
    for i, (item, (x, y, w, h)) in enumerate(zip(items, cells)):
        c.rect(x, y, w, h, 'FFFFFF', line=t['accent'], line_w=1.4, radius=8)
        c.rect(x + 18, y + 18, 38, 38, t['accent'], radius=6)
        c.icon(item.get('icon') or base._CARD_ICONS[i % len(base._CARD_ICONS)], x + 27, y + 27, 20,
               'FFFFFF', 1.8)
        c.text(x + w - 58, y + 26, 40, 14, f'{i + 1:02d}', font=t['mono'], bold=True, size_max=10.5,
               size_min=9.5, color=t['accent_text'], pitch=1.15, align='r')
        if item.get('title'):
            fit = c.fit_group([item['title']], w - 36, 42, family=t['body'], bold=True,
                              size_max=18, size_min=11.5, pitch=1.22)[0]
            c.text(x + 18, y + 68, w - 36, 42, item['title'], font=t['body'], bold=True,
                   size_max=fit[0], size_min=fit[0], color=t['ink'], pitch=1.22)
        if item.get('text'):
            fit = c.fit_group([item['text']], w - 36, h - 126, family=t['body'], bold=False,
                              size_max=13, size_min=10.5, pitch=1.42)[0]
            c.text(x + 18, y + 116, w - 36, h - 126, item['text'], font=t['body'], size_max=fit[0],
                   size_min=fit[0], color=t['muted'], pitch=1.42)
    _gr_page(c, meta)


def grid_stats(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    _gr_grid(c)
    c.text(60, 42, 760, 56, content['title'], font=t['display'], bold=True, size_max=28,
           size_min=17, color=t['ink'], pitch=1.08)
    c.rect(60, 102, 64, 4, t['accent'])
    items = content['metrics']
    n = len(items)
    gap = 16
    cw = (840 - (n - 1) * gap) / n
    for i, item in enumerate(items):
        x = 60 + i * (cw + gap)
        c.rect(x, 122, cw, 348, t['surface'], radius=8)
        c.rect(x, 122, cw, 5, t['accent'])
        c.text(x + 18, 152, cw - 36, 110, item['value'], font=t['display'], bold=True,
               size_max=52, size_min=24, color=t['accent_text'], pitch=1.05)
        c.text(x + 18, 278, cw - 36, 160, item['label'], font=t['body'], size_max=14,
               size_min=10.5, color=t['muted'], pitch=1.42)
    _gr_page(c, meta)


def grid_steps(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    _gr_grid(c)
    c.text(60, 42, 760, 56, content['title'], font=t['display'], bold=True, size_max=28,
           size_min=17, color=t['ink'], pitch=1.08)
    c.rect(60, 102, 64, 4, t['accent'])
    items = content['steps']
    n = len(items)
    gap = 18
    cw = (840 - (n - 1) * gap) / n
    title_fits = c.fit_group([i.get('title', '') for i in items], cw - 8, 46, family=t['body'],
                             bold=True, size_max=16, size_min=11.5, pitch=1.25)
    text_fits = c.fit_group([i.get('text', '') for i in items], cw - 8, 190, family=t['body'],
                            bold=False, size_max=12.8, size_min=10.5, pitch=1.42)
    for i, item in enumerate(items):
        x = 60 + i * (cw + gap)
        if i:
            c.rect(x - gap / 2 - 0.5, 136, 1.0, 330, t['line'])
        c.rect(x, 136, 44, 44, t['accent'], radius=8)
        c.text(x, 136, 44, 44, f'{i + 1}', font=t['display'], bold=True, size_max=20, size_min=14,
               color='FFFFFF', pitch=1.0, align='c', anchor='m')
        if item.get('title'):
            c.text(x, 196, cw - 8, 46, item['title'], font=t['body'], bold=True,
                   size_max=title_fits[i][0], size_min=title_fits[i][0], color=t['ink'], pitch=1.25)
        if item.get('text'):
            c.text(x, 248, cw - 8, 190, item['text'], font=t['body'], size_max=text_fits[i][0],
                   size_min=text_fits[i][0], color=t['muted'], pitch=1.42)
    _gr_page(c, meta)


def grid_compare(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    _gr_grid(c)
    c.text(60, 42, 780, 56, content['title'], font=t['display'], bold=True, size_max=28,
           size_min=17, color=t['ink'], pitch=1.08)
    left, right = content['left'], content['right']
    py, ph, pw = 118, 374, 402
    configs = ((60, left, t['accent'], 'FFFFFF', 'FFFFFF'),
               (498, right, 'FFFFFF', t['ink'], t['accent']))
    max_rows = max(len(left['items']), len(right['items']))
    gap = 8
    row_h = (ph - 84 - 20 - (max_rows - 1) * gap) / max_rows
    item_fits = c.fit_group(left['items'] + right['items'], pw - 72, row_h - 2, family=t['body'],
                            bold=False, size_max=14, size_min=10.5, pitch=1.42)
    for panel_index, (x, panel, fill, fg, dot) in enumerate(configs):
        if panel_index == 0:
            c.rect(x, py, pw, ph, fill, radius=8)
        else:
            c.rect(x, py, pw, ph, fill, line=t['accent'], line_w=1.4, radius=8)
        c.text(x + 24, py + 22, pw - 48, 38, panel['title'], font=t['display'], bold=True,
               size_max=24, size_min=15, color=fg, pitch=1.08)
        c.rect(x + 24, py + 66, 44, 4, dot)
        offset = 0 if panel_index == 0 else len(left['items'])
        for j, text in enumerate(panel['items']):
            yy = py + 84 + j * (row_h + gap)
            c.rect(x + 26, yy + 7, 6, 6, dot)
            c.text(x + 44, yy, pw - 68, row_h, text, font=t['body'],
                   size_max=item_fits[offset + j][0], size_min=item_fits[offset + j][0],
                   color=fg, pitch=1.42)
    _gr_page(c, meta)


def grid_quote(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    _gr_grid(c)
    c.text(48, 44, 500, 14, content['title'].upper(), font=t['mono'], size_max=9.5, size_min=9,
           color=t['accent_text'], pitch=1.1)
    c.rect(60, 86, 10, 250, t['accent'])
    c.text(100, 80, 760, 230, content['text'], font=t['display'], bold=True, size_max=34,
           size_min=19, color=t['ink'], pitch=1.16)
    c.rect(100, 336, 800, 2, t['line'])
    if content.get('source'):
        c.text(100, 356, 700, 40, content['source'], font=t['body'], size_max=14.5,
               size_min=10.5, color=t['muted'], pitch=1.36)
    _gr_page(c, meta)


RENDERERS = {
    'editorial': {
        'cover': editorial_cover, 'closing': editorial_closing, 'section': editorial_section,
        'statement': editorial_statement, 'bullets': editorial_bullets,
        'split_photo': editorial_split_photo, 'photo_bleed_left': editorial_photo_bleed_left,
        'photo_circle': editorial_photo_circle, 'photo_full': editorial_photo_full,
        'cards': editorial_cards, 'stats': editorial_stats, 'steps': editorial_steps,
        'quote': editorial_quote, 'compare': editorial_compare,
    },
    'grid': {
        'cover': grid_cover, 'closing': grid_closing, 'section': grid_section,
        'statement': grid_statement, 'bullets': grid_bullets, 'split_photo': grid_split_photo,
        'photo_bleed_left': grid_photo_bleed_left, 'photo_circle': grid_photo_circle,
        'photo_full': grid_photo_full, 'cards': grid_cards, 'stats': grid_stats,
        'steps': grid_steps, 'quote': grid_quote, 'compare': grid_compare,
    },
}

WIDE = ('1536x864', '16:9')
R32 = ('1536x1024', '3:2')
PORTRAIT = ('1024x1368', '3:4')
SQUARE = ('1024x1024', '1:1')
IMAGE_SPECS = {}
for _v in ('editorial', 'grid'):
    IMAGE_SPECS[(_v, 'cover')] = WIDE + ('широкий горизонтальный кадр 16:9',)
    IMAGE_SPECS[(_v, 'section')] = WIDE + ('широкий тематический кадр 16:9 для раздела',)
    IMAGE_SPECS[(_v, 'photo_full')] = WIDE + ('панорамный кадр 16:9',)
    IMAGE_SPECS[(_v, 'photo_circle')] = SQUARE + ('квадратный кадр 1:1 в круге',)
    IMAGE_SPECS[(_v, 'split_photo')] = PORTRAIT + ('вертикальный кадр 3:4',)
    IMAGE_SPECS[(_v, 'photo_bleed_left')] = PORTRAIT + ('вертикальный кадр 3:4 во всю высоту',)
IMAGE_SPECS[('editorial', 'cover')] = WIDE + ('широкая панорама 16:9 нижней полосой',)
IMAGE_SPECS[('editorial', 'split_photo')] = PORTRAIT + ('вертикальный кадр 3:4 в тонкой рамке справа',)
IMAGE_SPECS[('grid', 'cover')] = R32 + ('горизонтальный кадр 3:2 справа',)
IMAGE_SPECS[('grid', 'split_photo')] = WIDE + ('широкий кадр 16:9 в верхней рамке',)
IMAGE_SPECS[('grid', 'section')] = SQUARE + ('квадратный кадр 1:1 левой половиной',)
