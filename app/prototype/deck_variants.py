"""Five hand-composed theme variants: newspaper, neon, poster, magazine, blueprint.

Every variant is a full set of 14 layout renderers (same ids as the base engine) with
its own grid, block placement, ornaments and typography. All boxes are disjoint by
construction and every text block goes through `Canvas.text` (measured auto-fit,
never truncated). Textures (paper grain, neon noise, blueprint grid) are generated
procedurally here, not fetched, so nothing looks like a smooth AI gradient.
"""
from __future__ import annotations
from . import native_presentations as base

W, H = 960.0, 540.0


def background_color(theme, kind):
    if theme.get('variant') == 'poster' and kind in ('closing', 'section'):
        return theme['bg_alt']
    return theme['bg']


# =========================================================================== ГАЗЕТА
def _np_top(c, meta, *, left=None, right=None):
    t = c.theme
    c.rect(60, 42, 840, 3, t['ink'])
    c.rect(60, 47.6, 840, 0.8, t['ink'])
    c.text(60, 54, 560, 13, (left or meta.get('subject') or 'Презентация').upper(),
           font=t['mono'], size_max=9.2, size_min=9, color=t['ink'], pitch=1.1)
    c.text(660, 54, 240, 13, right or f'№ {meta["number"]}', font=t['mono'], size_max=9.2,
           size_min=9, color=t['muted'], pitch=1.1, align='r')


def _np_head(c, content, meta, *, size_max=32, y=84, height=86):
    t = c.theme
    _np_top(c, meta)
    c.text(60, y, 840, height, content['title'], font=t['display'], bold=True, size_max=size_max,
           size_min=18, color=t['ink'], pitch=1.04, align='c')
    c.rect(60, y + height + 8, 840, 1.4, t['ink'])
    c.rect(60, y + height + 12, 840, 0.5, t['ink'])


def _np_footer(c, meta):
    t = c.theme
    c.rect(60, 502, 840, 1.2, t['ink'])
    c.text(60, 510, 300, 14, f'— {meta["number"]} —', font=t['mono'], size_max=9.2, size_min=9,
           color=t['ink'], pitch=1.1)


def newspaper_cover(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _np_top(c, meta, right='ПРЕЗЕНТАЦИЯ')
    c.image(640, 110, 260, 398, data, mask='rect')
    c.rect(634.5, 104.5, 271, 409, None, line=t['ink'], line_w=1.2)
    c.text(60, 110, 540, 178, content['title'], font=t['display'], bold=True, size_max=42,
           size_min=22, color=t['ink'], pitch=1.02)
    c.rect(60, 300, 240, 1.4, t['ink'])
    c.text(60, 316, 516, 150, content['subtitle'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['ink'], pitch=1.42)
    _np_footer(c, meta)


def newspaper_closing(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _np_top(c, meta)
    c.text(60, 84, 840, 82, content['title'], font=t['display'], bold=True, size_max=36,
           size_min=20, color=t['ink'], pitch=1.04, align='c')
    if content.get('subtitle'):
        c.text(120, 174, 720, 52, content['subtitle'], font=t['body'], size_max=14, size_min=10.5,
               color=t['muted'], pitch=1.35, align='c')
    c.rect(60, 238, 840, 0.8, t['ink'])
    items = content.get('bullets') or []
    middle = (len(items) + 1) // 2
    columns = [items[:middle], items[middle:]]
    c.rect(480, 252, 1.0, 240, t['ink'])
    for column_index, (x, column) in enumerate(((60, columns[0]), (510, columns[1]))):
        if not column:
            continue
        rows = len(column)
        gap = 10
        row_h = (240 - (rows - 1) * gap) / rows
        fits = c.fit_group(column, 356, row_h - 2, family=t['body'], bold=False, size_max=13,
                           size_min=10.5, pitch=1.36)
        for i, (text, fit) in enumerate(zip(column, fits)):
            y = 252 + i * (row_h + gap)
            number = column_index * middle + i + 1
            c.text(x, y, 28, 18, f'{number}.', font=t['body'], bold=True, size_max=13,
                   size_min=13, color=t['accent_text'], pitch=1.2)
            c.text(x + 32, y, 356, row_h, text, font=t['body'], size_max=fit[0], size_min=fit[0],
                   color=t['ink'], pitch=1.36)
    _np_footer(c, meta)


def newspaper_section(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _np_top(c, meta, right='РАЗДЕЛ')
    c.text(60, 120, 300, 300, f'{meta["index"] + 1:02d}', font=t['display'], bold=True,
           size_max=170, size_min=90, color=t['ink'], pitch=0.98)
    c.rect(388, 132, 1.2, 290, t['ink'])
    c.text(412, 148, 480, 14, 'СЛЕДУЮЩИЙ РАЗДЕЛ', font=t['mono'], size_max=9.2, size_min=9,
           color=t['accent_text'], pitch=1.1)
    c.text(412, 174, 488, 164, content['title'], font=t['display'], bold=True, size_max=38,
           size_min=20, color=t['ink'], pitch=1.06)
    c.text(412, 356, 470, 92, content['subtitle'], font=t['body'], size_max=14, size_min=10.5,
           color=t['muted'], pitch=1.38)
    _np_footer(c, meta)


def newspaper_statement(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _np_top(c, meta)
    c.rect(150, 108, 660, 1.0, t['ink'])
    c.text(104, 130, 752, 244, content['title'], font=t['display'], bold=True, size_max=34,
           size_min=18, color=t['ink'], pitch=1.14, align='c')
    c.rect(150, 392, 660, 1.0, t['ink'])
    c.text(170, 408, 620, 100, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['ink'], pitch=1.42, align='c')
    _np_footer(c, meta)


def newspaper_bullets(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _np_head(c, content, meta)
    top = 198
    if content.get('lead'):
        c.text(60, 196, 840, 52, content['lead'], font=t['body'], size_max=14, size_min=10.5,
               color=t['muted'], pitch=1.35)
        top = 258
    items = content.get('bullets') or []
    middle = (len(items) + 1) // 2
    columns = [items[:middle], items[middle:]]
    c.rect(480, top, 1.0, 496 - top, t['ink'])
    for column_index, (x, column) in enumerate(((60, columns[0]), (510, columns[1]))):
        if not column:
            continue
        rows = len(column)
        gap = 10
        row_h = (496 - top - (rows - 1) * gap) / rows
        fits = c.fit_group(column, 368, row_h - 2, family=t['body'], bold=False, size_max=13.5,
                           size_min=10.5, pitch=1.36)
        for i, (text, fit) in enumerate(zip(column, fits)):
            y = top + i * (row_h + gap)
            number = column_index * middle + i + 1
            c.text(x, y, 28, 18, f'{number}.', font=t['body'], bold=True, size_max=13,
                   size_min=13, color=t['accent_text'], pitch=1.2)
            c.text(x + 32, y, 368, row_h, text, font=t['body'], size_max=fit[0], size_min=fit[0],
                   color=t['ink'], pitch=1.36)
    _np_footer(c, meta)


def _np_split(c, slide, layout, meta, data, *, image_left=True):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _np_top(c, meta)
    if image_left:
        c.image(60, 96, 300, 400, data, mask='rect')
        c.rect(54.5, 90.5, 311, 411, None, line=t['ink'], line_w=1.2)
        c.rect(400, 96, 0.8, 400, t['ink'])
        tx, tw = 430, 470
    else:
        c.image(600, 96, 300, 400, data, mask='rect')
        c.rect(594.5, 90.5, 311, 411, None, line=t['ink'], line_w=1.2)
        c.rect(560, 96, 0.8, 400, t['ink'])
        tx, tw = 60, 470
    c.text(tx, 92, tw, 148, content['title'], font=t['display'], bold=True, size_max=32,
           size_min=19, color=t['ink'], pitch=1.04)
    c.rect(tx, 252, 120, 1.4, t['ink'])
    c.text(tx, 268, tw, 218, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['ink'], pitch=1.42)
    _np_footer(c, meta)


def newspaper_split_photo(c, slide, layout, meta, data):
    _np_split(c, slide, layout, meta, data, image_left=True)


def newspaper_photo_bleed_left(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.image(0, 0, 960, 320, data, mask='rect')
    c.rect(0, 320, 960, 2.4, t['ink'])
    c.text(60, 336, 560, 13, (meta.get('subject') or 'Презентация').upper(), font=t['mono'],
           size_max=9.2, size_min=9, color=t['ink'], pitch=1.1)
    c.text(660, 336, 240, 13, f'№ {meta["number"]}', font=t['mono'], size_max=9.2, size_min=9,
           color=t['muted'], pitch=1.1, align='r')
    c.text(60, 356, 840, 68, content['title'], font=t['display'], bold=True, size_max=30,
           size_min=18, color=t['ink'], pitch=1.02)
    c.rect(60, 432, 840, 1.0, t['ink'])
    c.text(60, 446, 800, 56, content['text'], font=t['body'], size_max=13.5, size_min=10,
           color=t['ink'], pitch=1.36)
    _np_footer(c, meta)


def newspaper_photo_circle(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _np_head(c, content, meta)
    c.text(60, 214, 480, 280, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['ink'], pitch=1.42)
    c.ellipse(586, 176, 312, None, line=t['ink'], line_w=1.4)
    c.image(592, 182, 300, 300, data, mask='circle')
    _np_footer(c, meta)


def newspaper_photo_full(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.image(0, 0, 960, 380, data, mask='rect')
    c.rect(0, 380, 960, 160, t['bg'])
    c.rect(0, 380, 960, 2.2, t['ink'])
    c.text(60, 406, 620, 72, content['title'], font=t['display'], bold=True, size_max=31,
           size_min=18, color=t['ink'], pitch=1.02)
    c.text(60, 478, 600, 42, content['subtitle'], font=t['body'], size_max=13.5, size_min=10,
           color=t['muted'], pitch=1.3)
    c.text(720, 490, 180, 14, f'— {meta["number"]} —', font=t['mono'], size_max=9.2, size_min=9,
           color=t['ink'], pitch=1.1, align='r')
    c.rect(60, 524, 840, 0.8, t['ink'])


def newspaper_cards(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _np_head(c, content, meta)
    items = content['cards']
    n = len(items)
    gap = 24
    cw = (840 - (n - 1) * gap) / n
    cy, ch = 206, 284
    for i in range(1, n):
        c.rect(60 + i * (cw + gap) - gap / 2, cy, 0.8, ch, t['ink'])
    titles = [item.get('title', '') for item in items]
    texts = [item.get('text', '') for item in items]
    title_fits = c.fit_group(titles, cw - 16, 48, family=t['display'], bold=True, size_max=18,
                             size_min=12, pitch=1.08)
    text_fits = c.fit_group(texts, cw - 16, ch - 148, family=t['body'], bold=False, size_max=12.5,
                            size_min=10.5, pitch=1.36)
    for i, item in enumerate(items):
        x = 60 + i * (cw + gap)
        c.rect(x, cy, 30, 1.8, t['accent'])
        c.icon(item.get('icon') or base._CARD_ICONS[i % len(base._CARD_ICONS)], x, cy + 12, 22,
               t['ink'], 1.5)
        if item.get('title'):
            fit = title_fits[i]
            c.text(x, cy + 46, cw - 16, 48, item['title'], font=t['display'], bold=True,
                   size_max=fit[0], size_min=fit[0], color=t['ink'], pitch=1.08)
        if item.get('text'):
            fit = text_fits[i]
            c.text(x, cy + 104, cw - 16, ch - 122, item['text'], font=t['body'],
                   size_max=fit[0], size_min=fit[0], color=t['ink'], pitch=1.36)
    _np_footer(c, meta)


def newspaper_stats(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _np_head(c, content, meta)
    items = content['metrics']
    n = len(items)
    gap = 8
    top, bottom = 206, 496
    row_h = (bottom - top - (n - 1) * gap) / n
    value_fits = c.fit_group([m['value'] for m in items], 210, row_h - 4, family=t['display'],
                             bold=True, size_max=46, size_min=22, pitch=0.98)
    label_fits = c.fit_group([m['label'] for m in items], 580, row_h - 4, family=t['body'],
                             bold=False, size_max=15, size_min=10.5, pitch=1.34)
    for i, item in enumerate(items):
        y = top + i * (row_h + gap)
        c.text(60, y, 210, row_h, item['value'], font=t['display'], bold=True,
               size_max=value_fits[i][0], size_min=value_fits[i][0], color=t['ink'], pitch=0.98)
        c.text(290, y + 2, 580, row_h - 4, item['label'], font=t['body'],
               size_max=label_fits[i][0], size_min=label_fits[i][0], color=t['ink'], pitch=1.34)
        if i < n - 1:
            c.rect(60, y + row_h + gap / 2 - 0.4, 840, 0.8, t['ink'])
    _np_footer(c, meta)


def newspaper_steps(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _np_head(c, content, meta)
    items = content['steps']
    n = len(items)
    gap = 8
    top, bottom = 204, 496
    row_h = (bottom - top - (n - 1) * gap) / n
    title_fits = c.fit_group([i.get('title', '') for i in items], 720, 26, family=t['body'],
                             bold=True, size_max=16, size_min=11, pitch=1.18)
    text_fits = c.fit_group([i.get('text', '') for i in items], 720, row_h - 28, family=t['body'],
                            bold=False, size_max=12.5, size_min=10, pitch=1.34)
    for i, item in enumerate(items):
        y = top + i * (row_h + gap)
        c.text(60, y - 2, 70, 40, f'{i + 1:02d}', font=t['display'], bold=True, size_max=28,
               size_min=20, color=t['accent_text'], pitch=0.98)
        if item.get('title'):
            c.text(140, y, 720, 26, item['title'], font=t['body'], bold=True,
                   size_max=title_fits[i][0], size_min=title_fits[i][0], color=t['ink'], pitch=1.18)
        if item.get('text'):
            c.text(140, y + 26, 720, row_h - 28, item['text'], font=t['body'],
                   size_max=text_fits[i][0], size_min=text_fits[i][0], color=t['ink'], pitch=1.34)
        if i < n - 1:
            c.rect(60, y + row_h + gap / 2 - 0.4, 840, 0.8, t['ink'])
    _np_footer(c, meta)


def newspaper_quote(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _np_top(c, meta, right='МНЕНИЕ')
    c.text(196, 104, 620, 16, content['title'].upper(), font=t['mono'], size_max=9.5, size_min=9,
           color=t['accent_text'], pitch=1.1)
    c.text(60, 104, 126, 136, '“', font=t['display'], bold=True, size_max=110, size_min=80,
           color=t['accent'], pitch=0.95)
    c.text(196, 128, 664, 244, content['text'], font=t['display'], bold=True, size_max=32,
           size_min=18, color=t['ink'], pitch=1.16)
    if content.get('source'):
        c.text(196, 396, 664, 40, content['source'], font=t['body'], size_max=12.5, size_min=10,
               color=t['muted'], pitch=1.3)
    c.rect(196, 450, 120, 1.4, t['ink'])
    _np_footer(c, meta)


def newspaper_compare(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _np_head(c, content, meta)
    left, right = content['left'], content['right']
    c.rect(479, 202, 1.0, 292, t['ink'])
    panels = ((60, left, t['accent_text']), (510, right, t['ink']))
    title_fits = c.fit_group([left['title'], right['title']], 360, 34, family=t['display'],
                             bold=True, size_max=21, size_min=13, pitch=1.06)
    max_rows = max(len(left['items']), len(right['items']))
    row_h = (206 - (max_rows - 1) * 10) / max_rows
    item_fits = c.fit_group(left['items'] + right['items'], 334, row_h - 2, family=t['body'],
                            bold=False, size_max=13, size_min=10.5, pitch=1.34)
    for panel_index, (x, panel, color) in enumerate(panels):
        c.text(x, 202, 360, 34, panel['title'], font=t['display'], bold=True,
               size_max=title_fits[panel_index][0], size_min=title_fits[panel_index][0],
               color=color, pitch=1.06, align='c')
        c.rect(x, 244, 360, 1.0, t['ink'])
        offset = 0 if panel_index == 0 else len(left['items'])
        for i, text in enumerate(panel['items']):
            y = 264 + i * (row_h + 10)
            c.text(x, y, 20, 18, '—', font=t['body'], bold=False, size_max=12, size_min=12,
                   color=t['accent_text'], pitch=1.2)
            c.text(x + 26, y, 334, row_h, text, font=t['body'], size_max=item_fits[offset + i][0],
                   size_min=item_fits[offset + i][0], color=t['ink'], pitch=1.34)
    _np_footer(c, meta)


# ============================================================================= НЕОН
def _neon_frame(c, x, y, w, h, color, *, radius=16, width=1.4):
    for grow, weight, alpha in ((6.0, 6.0, 0.08), (3.0, 3.2, 0.18), (0.0, width, 1.0)):
        c.rect(x - grow, y - grow, w + 2 * grow, h + 2 * grow, None, radius=radius + grow,
               line=color, line_w=weight, line_alpha=alpha)


def _neon_page(c, meta, color=None):
    t = c.theme
    c.label(812, 508, 88, 14, f'{meta["number"]} / {meta["total"]}', font=t['mono'], size_max=9,
            size_min=9, color=color or t['accent2'], pitch=1.1, align='r')


def _neon_tag(c, meta, text='СЛАЙД'):
    t = c.theme
    c.rect(60, 52, 8, 8, t['accent'])
    c.text(78, 49, 400, 14, f'// {text} {meta["number"]}', font=t['mono'], size_max=9,
           size_min=9, color=t['accent2'], pitch=1.1)


def neon_cover(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.text(64, 108, 480, 16, '[ ПРЕЗЕНТАЦИЯ ]', font=t['mono'], size_max=10, size_min=9,
           color=t['accent2'], pitch=1.15)
    c.rect(64, 136, 72, 4, t['accent'])
    c.text(64, 156, 500, 210, content['title'], font=t['display'], bold=True, size_max=38,
           size_min=20, color=t['ink'], pitch=1.18)
    c.text(64, 384, 480, 100, content['subtitle'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.42)
    c.text(64, 496, 460, 14, (meta.get('subject') or 'Презентация').upper(), font=t['mono'],
           size_max=9.2, size_min=9, color=t['muted'], pitch=1.1)
    c.image(628, 78, 270, 400, data, mask='roundrect', radius=16)
    _neon_frame(c, 628, 78, 270, 400, t['accent2'], radius=16)
    _neon_page(c, meta)


def neon_closing(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _neon_tag(c, meta, 'ИТОГ')
    c.text(120, 82, 720, 110, content['title'], font=t['display'], bold=True, size_max=36,
           size_min=20, color=t['ink'], pitch=1.16, align='c')
    if content.get('subtitle'):
        c.text(140, 202, 680, 56, content['subtitle'], font=t['body'], size_max=14.5, size_min=10.5,
               color=t['muted'], pitch=1.38, align='c')
    items = content.get('bullets') or []
    n = len(items)
    if n:
        gap = 18
        cw = (840 - (n - 1) * gap) / n
        fits = c.fit_group(items, cw - 44, 76, family=t['body'], bold=False, size_max=12.5,
                           size_min=10, pitch=1.34)
        for i, (text, fit) in enumerate(zip(items, fits)):
            x = 60 + i * (cw + gap)
            color = t['accent'] if i % 2 == 0 else t['accent2']
            c.rect(x, 304, cw, 136, t['surface'], radius=14, line=color, line_w=1.2, line_alpha=0.85)
            c.rect(x - 2, 304 - 2, cw + 4, 140, None, radius=16, line=color, line_w=4, line_alpha=0.10)
            c.text(x + 20, 324, 22, 18, f'{i + 1:02d}', font=t['mono'], bold=True, size_max=10.5,
                   size_min=10, color=color, pitch=1.15)
            c.text(x + 20, 348, cw - 40, 78, text, font=t['body'], size_max=fit[0], size_min=fit[0],
                   color=t['ink'], pitch=1.34)
    _neon_page(c, meta)


def neon_section(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _neon_frame(c, 620, 110, 280, 280, t['accent'], radius=20)
    c.text(620, 154, 280, 190, f'{meta["index"] + 1:02d}', font=t['display'], bold=True,
           size_max=112, size_min=60, color=t['accent2'], pitch=1.0, align='c')
    c.text(64, 140, 500, 16, '// РАЗДЕЛ', font=t['mono'], size_max=9.5, size_min=9,
           color=t['accent2'], pitch=1.15)
    c.rect(64, 168, 60, 4, t['accent'])
    c.text(64, 190, 500, 150, content['title'], font=t['display'], bold=True, size_max=34,
           size_min=18, color=t['ink'], pitch=1.18)
    c.text(64, 358, 470, 110, content['subtitle'], font=t['body'], size_max=15, size_min=10.5,
           color=t['muted'], pitch=1.42)
    _neon_page(c, meta)


def neon_statement(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    # viewfinder corner brackets
    for (x, y, dx, dy) in ((44, 44, 1, 1), (916, 44, -1, 1), (44, 496, 1, -1), (916, 496, -1, -1)):
        c.rect(min(x, x + dx * 22), y if dy > 0 else y - 1.5, 22, 1.5, t['accent2'], alpha=0.55)
        c.rect(x if dx > 0 else x - 1.5, min(y, y + dy * 22), 1.5, 22, t['accent2'], alpha=0.55)
    c.text(64, 112, 40, 34, '>', font=t['mono'], bold=True, size_max=24, size_min=20,
           color=t['accent2'], pitch=1.1)
    c.rect(64, 154, 4, 132, t['accent2'])
    c.text(92, 148, 780, 196, content['title'], font=t['display'], bold=True, size_max=32,
           size_min=18, color=t['ink'], pitch=1.2)
    c.text(92, 372, 740, 110, content['text'], font=t['body'], size_max=15, size_min=10.5,
           color=t['muted'], pitch=1.42)
    _neon_page(c, meta)


def neon_bullets(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _neon_tag(c, meta)
    c.text(60, 70, 840, 92, content['title'], font=t['display'], bold=True, size_max=30,
           size_min=18, color=t['ink'], pitch=1.18)
    top = 182
    if content.get('lead'):
        c.text(60, 164, 780, 46, content['lead'], font=t['body'], size_max=14, size_min=10.5,
               color=t['muted'], pitch=1.36)
        top += 56
    items = content.get('bullets') or []
    gap = 8
    row_h = (482 - top - (len(items) - 1) * gap) / max(1, len(items))
    fits = c.fit_group(items, 720, row_h - 2, family=t['body'], bold=False, size_max=14.5,
                       size_min=10.5, pitch=1.36)
    c.rect(60, top, 2, 482 - top, t['accent'], alpha=0.8)
    for i, (text, fit) in enumerate(zip(items, fits)):
        y = top + i * (row_h + gap)
        c.text(84, y + 2, 56, 18, f'▸ {i + 1:02d}', font=t['mono'], bold=True, size_max=11,
               size_min=10, color=t['accent2'], pitch=1.15)
        c.text(152, y, 720, row_h, text, font=t['body'], size_max=fit[0], size_min=fit[0],
               color=t['ink'], pitch=1.36)
        if i < len(items) - 1:
            c.rect(84, y + row_h + gap / 2 - 0.4, 816, 0.8, t['line'])
    _neon_page(c, meta)


def _neon_split(c, slide, layout, meta, data, *, image_right=True):
    t = c.theme
    content = slide['content']
    c.backdrop()
    if image_right:
        c.image(600, 0, 360, 540, data, mask='rect')
        c.rect(595, 0, 5, 540, t['accent'])
        c.rect(590, 0, 2, 540, t['accent2'])
        tx, tw = 64, 470
    else:
        c.image(0, 0, 360, 540, data, mask='rect')
        c.rect(360, 0, 5, 540, t['accent'])
        c.rect(365, 0, 2, 540, t['accent2'])
        tx, tw = 404, 470
    c.text(tx, 78, tw, 16, f'// СЛАЙД {meta["number"]}', font=t['mono'], size_max=9.5,
           size_min=9, color=t['accent2'], pitch=1.15)
    c.text(tx, 104, tw, 200, content['title'], font=t['display'], bold=True, size_max=32,
           size_min=18, color=t['ink'], pitch=1.18)
    c.rect(tx, 322, 52, 4, t['accent'])
    c.text(tx, 342, tw, 152, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.42)
    if image_right:
        c.label(64, 508, 88, 14, f'{meta["number"]} / {meta["total"]}', font=t['mono'], size_max=9,
                size_min=9, color=t['accent2'], pitch=1.1, align='l')
    else:
        _neon_page(c, meta)


def neon_split_photo(c, slide, layout, meta, data):
    _neon_split(c, slide, layout, meta, data, image_right=True)


def neon_photo_bleed_left(c, slide, layout, meta, data):
    _neon_split(c, slide, layout, meta, data, image_right=False)


def neon_photo_circle(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _neon_tag(c, meta)
    c.text(60, 82, 460, 92, content['title'], font=t['display'], bold=True, size_max=30,
           size_min=18, color=t['ink'], pitch=1.18)
    c.rect(60, 188, 52, 4, t['accent'])
    c.text(60, 208, 452, 262, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.42)
    c.image(580, 120, 300, 300, data, mask='roundrect', radius=18)
    _neon_frame(c, 580, 120, 300, 300, t['accent2'], radius=18)
    c.rect(560, 100, 34, 4, t['accent'])
    c.rect(560, 100, 4, 34, t['accent'])
    c.rect(866, 436, 34, 4, t['accent'])
    c.rect(896, 406, 4, 34, t['accent'])
    _neon_page(c, meta)


def neon_photo_full(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.image(0, 0, 960, 540, data, mask='rect')
    c.rect(0, 0, 960, 540, '000000', alpha=0.38)
    c.rect(0, 0, 640, 540, '000000', alpha=0.34)
    for (x, y, sx, sy) in ((44, 44, 1, 1), (916, 44, -1, 1), (44, 496, 1, -1), (916, 496, -1, -1)):
        c.rect(min(x, x + sx * 26), y if sy > 0 else y - 2, 26, 2, t['accent2'])
        c.rect(x if sx > 0 else x - 2, min(y, y + sy * 26), 2, 26, t['accent2'])
    c.text(64, 66, 400, 16, f'// КАДР {meta["number"]}', font=t['mono'], size_max=9.5,
           size_min=9, color=t['accent2'], pitch=1.15)
    c.rect(64, 152, 56, 4, t['accent'])
    c.text(64, 172, 600, 180, content['title'], font=t['display'], bold=True, size_max=40,
           size_min=22, color='FFFFFF', pitch=1.16)
    c.text(64, 372, 540, 96, content['subtitle'], font=t['body'], size_max=16, size_min=11,
           color='E4E8F4', pitch=1.4)
    _neon_page(c, meta, 'FFFFFF')


def neon_cards(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _neon_tag(c, meta)
    c.text(60, 70, 840, 92, content['title'], font=t['display'], bold=True, size_max=30,
           size_min=18, color=t['ink'], pitch=1.18)
    items = content['cards']
    n = len(items)
    gap = 22
    cw = (840 - (n - 1) * gap) / n
    cy, ch = 188, 298
    title_fits = c.fit_group([i.get('title', '') for i in items], cw - 44, 46, family=t['display'],
                             bold=True, size_max=14, size_min=10, pitch=1.2)
    text_fits = c.fit_group([i.get('text', '') for i in items], cw - 44, ch - 160, family=t['body'],
                            bold=False, size_max=12.5, size_min=10, pitch=1.38)
    for i, item in enumerate(items):
        x = 60 + i * (cw + gap)
        color = t['accent2'] if i % 2 == 0 else t['accent']
        c.rect(x, cy, cw, ch, t['surface'], radius=14, line=color, line_w=1.2, line_alpha=0.9)
        c.ellipse(x + 22, cy + 22, 44, color, alpha=0.16)
        c.icon(item.get('icon') or base._CARD_ICONS[i % len(base._CARD_ICONS)], x + 33, cy + 33, 22,
               color, 1.7)
        if item.get('title'):
            fit = title_fits[i]
            c.text(x + 22, cy + 82, cw - 44, 46, item['title'], font=t['display'], bold=True,
                   size_max=fit[0], size_min=fit[0], color=t['ink'], pitch=1.2)
        if item.get('text'):
            fit = text_fits[i]
            c.text(x + 22, cy + 136, cw - 44, ch - 158, item['text'], font=t['body'],
                   size_max=fit[0], size_min=fit[0], color=t['muted'], pitch=1.38)
    _neon_page(c, meta)


def neon_stats(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _neon_tag(c, meta)
    c.text(60, 70, 840, 92, content['title'], font=t['display'], bold=True, size_max=30,
           size_min=18, color=t['ink'], pitch=1.18)
    items = content['metrics']
    n = len(items)
    gap = 28
    cw = (840 - (n - 1) * gap) / n
    value_fits = c.fit_group([m['value'] for m in items], cw - 20, 90, family=t['display'],
                             bold=True, size_max=46, size_min=22, pitch=1.05)
    label_fits = c.fit_group([m['label'] for m in items], cw - 20, 96, family=t['body'],
                             bold=False, size_max=13.5, size_min=10, pitch=1.36)
    for i, item in enumerate(items):
        x = 60 + i * (cw + gap)
        color = t['accent2'] if i % 2 == 0 else t['accent']
        if i:
            c.rect(x - gap / 2 - 0.7, 210, 1.4, 220, t['line'])
        c.rect(x, 214, 44, 3, color)
        c.text(x, 232, cw - 20, 90, item['value'], font=t['display'], bold=True,
               size_max=value_fits[i][0], size_min=value_fits[i][0], color=color, pitch=1.05)
        c.text(x, 342, cw - 20, 96, item['label'], font=t['body'], size_max=label_fits[i][0],
               size_min=label_fits[i][0], color=t['muted'], pitch=1.36)
    _neon_page(c, meta)


def neon_steps(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _neon_tag(c, meta)
    c.text(60, 70, 840, 92, content['title'], font=t['display'], bold=True, size_max=30,
           size_min=18, color=t['ink'], pitch=1.18)
    items = content['steps']
    n = len(items)
    gap = 8
    top, bottom = 186, 482
    row_h = (bottom - top - (n - 1) * gap) / n
    title_fits = c.fit_group([i.get('title', '') for i in items], 680, 26, family=t['body'],
                             bold=True, size_max=15.5, size_min=11, pitch=1.2)
    text_fits = c.fit_group([i.get('text', '') for i in items], 680, row_h - 30, family=t['body'],
                            bold=False, size_max=12.5, size_min=10, pitch=1.36)
    c.rect(88, top + 14, 1.5, bottom - top - 28, t['accent'], alpha=0.55)
    for i, item in enumerate(items):
        y = top + i * (row_h + gap)
        c.ellipse(82, y + 8, 13, t['accent'])
        c.text(118, y, 56, 18, f'{i + 1:02d}', font=t['mono'], bold=True, size_max=12,
               size_min=10.5, color=t['accent2'], pitch=1.15)
        if item.get('title'):
            c.text(178, y, 680, 26, item['title'], font=t['body'], bold=True,
                   size_max=title_fits[i][0], size_min=title_fits[i][0], color=t['ink'], pitch=1.2)
        if item.get('text'):
            c.text(178, y + 26, 680, row_h - 28, item['text'], font=t['body'],
                   size_max=text_fits[i][0], size_min=text_fits[i][0], color=t['muted'], pitch=1.36)
        if i < n - 1:
            c.rect(118, y + row_h + gap / 2 - 0.3, 742, 0.6, t['line'])
    _neon_page(c, meta)


def neon_quote(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.text(60, 88, 100, 100, '“', font=t['display'], bold=True, size_max=96, size_min=70,
           color=t['accent'], pitch=0.95)
    c.text(176, 104, 680, 16, content['title'].upper(), font=t['mono'], size_max=9.5, size_min=9,
           color=t['accent2'], pitch=1.15)
    c.text(176, 130, 720, 236, content['text'], font=t['display'], bold=True, size_max=28,
           size_min=17, color=t['ink'], pitch=1.24)
    c.rect(176, 390, 44, 3, t['accent'])
    if content.get('source'):
        c.text(176, 404, 700, 40, content['source'], font=t['mono'], size_max=10.5, size_min=9,
               color=t['muted'], pitch=1.2)
    _neon_page(c, meta)


def neon_compare(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _neon_tag(c, meta)
    c.text(60, 70, 840, 92, content['title'], font=t['display'], bold=True, size_max=30,
           size_min=18, color=t['ink'], pitch=1.18)
    left, right = content['left'], content['right']
    pw, py, ph = 402, 190, 296
    panels = ((60, left, t['accent']), (498, right, t['accent2']))
    title_fits = c.fit_group([left['title'], right['title']], pw - 52, 40, family=t['display'],
                             bold=True, size_max=15, size_min=11, pitch=1.2)
    max_rows = max(len(left['items']), len(right['items']))
    row_h = (196 - (max_rows - 1) * 10) / max_rows
    item_fits = c.fit_group(left['items'] + right['items'], pw - 76, row_h - 2, family=t['body'],
                            bold=False, size_max=12.5, size_min=10, pitch=1.36)
    for panel_index, (x, panel, color) in enumerate(panels):
        c.rect(x, py, pw, ph, t['surface'], radius=16, line=color, line_w=1.3, line_alpha=0.9)
        c.rect(x - 2, py - 2, pw + 4, ph + 4, None, radius=18, line=color, line_w=4, line_alpha=0.10)
        c.text(x + 26, py + 26, pw - 52, 40, panel['title'], font=t['display'], bold=True,
               size_max=title_fits[panel_index][0], size_min=title_fits[panel_index][0],
               color=color, pitch=1.2)
        c.rect(x + 26, py + 72, pw - 52, 0.8, t['line'])
        offset = 0 if panel_index == 0 else len(left['items'])
        for i, text in enumerate(panel['items']):
            y = py + 86 + i * (row_h + 10)
            c.rect(x + 28, y + 6, 6, 6, color)
            c.text(x + 46, y, pw - 72, row_h, text, font=t['body'], size_max=item_fits[offset + i][0],
                   size_min=item_fits[offset + i][0], color=t['ink'], pitch=1.36)
    _neon_page(c, meta)


# =========================================================================== АФИША
def _ps_page(c, meta, *, light=False):
    t = c.theme
    c.text(816, 502, 84, 26, meta['number'], font=t['display'], bold=True, size_max=19,
           size_min=14, color=t['bg'] if light else t['ink'], pitch=1.0, align='r')


def _ps_tag(c, meta, color=None, *, light=False):
    t = c.theme
    c.rect(60, 46, 10, 10, t['accent'])
    c.text(80, 42, 500, 16, f'АФИША · {meta["number"]}', font=t['mono'], bold=True, size_max=9.5,
           size_min=9, color=color or (t['bg'] if light else t['ink']), pitch=1.15)


def _ps_head(c, content, meta, *, light=False, size_max=44):
    t = c.theme
    _ps_tag(c, meta, light=light)
    c.text(60, 66, 840, 112, content['title'], font=t['display'], bold=True, size_max=size_max,
           size_min=20, color=t['bg'] if light else t['ink'], pitch=0.98, upper=True)
    c.rect(60, 186, 840, 3.2, t['bg'] if light else t['ink'])


def poster_cover(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.text(60, 92, 520, 16, (meta.get('subject') or 'Презентация').upper(), font=t['mono'],
           bold=True, size_max=10, size_min=9, color=t['accent_text'], pitch=1.15)
    c.text(60, 118, 540, 250, content['title'], font=t['display'], bold=True, size_max=56,
           size_min=26, color=t['ink'], pitch=0.96, upper=True)
    c.rect(60, 380, 510, 3.2, t['ink'])
    c.text(60, 396, 500, 100, content['subtitle'], font=t['body'], size_max=15, size_min=10.5,
           color=t['ink'], pitch=1.42)
    c.rect(640, 0, 320, 540, t['ink'])
    c.image(672, 110, 256, 340, data, mask='rect')
    c.rect(630, 88, 36, 36, t['accent'])
    c.text(672, 468, 256, 42, meta['number'], font=t['display'], bold=True, size_max=30,
           size_min=22, color=t['accent'], pitch=1.0)
    c.text(60, 504, 500, 14, 'ЛЕКТОРСКИЙ КУРС', font=t['mono'], bold=True, size_max=9.2,
           size_min=9, color=t['muted'], pitch=1.15)


def poster_closing(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _ps_tag(c, meta, light=True)
    c.text(60, 76, 780, 128, content['title'], font=t['display'], bold=True, size_max=50,
           size_min=24, color=t['bg'], pitch=0.98, upper=True)
    c.rect(60, 216, 480, 3.2, t['accent'])
    if content.get('subtitle'):
        c.text(60, 234, 420, 90, content['subtitle'], font=t['body'], size_max=14, size_min=10.5,
               color=t['surface_muted'], pitch=1.4)
    items = content.get('bullets') or []
    n = len(items)
    if n:
        gap = 12
        top = 232 if content.get('subtitle') else 240
        row_h = (476 - top - (n - 1) * gap) / n
        fits = c.fit_group(items, 390, row_h - 2, family=t['body'], bold=False, size_max=13,
                           size_min=10.5, pitch=1.36)
        c.rect(486, top, 1.2, 476 - top, t['surface_muted'])
        for i, (text, fit) in enumerate(zip(items, fits)):
            y = top + i * (row_h + gap)
            c.text(510, y - 2, 62, 44, f'{i + 1:02d}', font=t['display'], bold=True, size_max=30,
                   size_min=20, color=t['accent'], pitch=0.98)
            c.text(582, y, 318, row_h, text, font=t['body'], size_max=fit[0], size_min=fit[0],
                   color=t['bg'], pitch=1.36)
    _ps_page(c, meta, light=True)


def poster_section(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _ps_tag(c, meta, light=True)
    c.text(56, 106, 360, 250, f'{meta["index"] + 1:02d}', font=t['display'], bold=True,
           size_max=190, size_min=100, color=t['accent'], pitch=0.98)
    c.rect(440, 126, 3.2, 300, t['accent'])
    c.text(476, 130, 430, 170, content['title'], font=t['display'], bold=True, size_max=42,
           size_min=22, color=t['bg'], pitch=0.98, upper=True)
    c.text(476, 330, 390, 100, content['subtitle'], font=t['body'], size_max=14, size_min=10.5,
           color=t['surface_muted'], pitch=1.4)
    _ps_page(c, meta, light=True)


def poster_statement(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.text(52, 86, 130, 130, '*', font=t['display'], bold=True, size_max=120, size_min=84,
           color=t['accent'], pitch=0.95)
    c.text(190, 100, 720, 220, content['title'], font=t['display'], bold=True, size_max=46,
           size_min=22, color=t['ink'], pitch=1.0, upper=True)
    c.rect(190, 348, 710, 3.2, t['ink'])
    c.text(190, 366, 660, 100, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['ink'], pitch=1.42)
    _ps_page(c, meta)


def poster_bullets(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _ps_head(c, content, meta, size_max=42)
    if content.get('lead'):
        c.text(60, 200, 840, 44, content['lead'], font=t['body'], size_max=14, size_min=10.5,
               color=t['muted'], pitch=1.34)
    top = 264 if content.get('lead') else 208
    items = content.get('bullets') or []
    middle = (len(items) + 1) // 2
    columns = [items[:middle], items[middle:]]
    for column_index, (x, column) in enumerate(((60, columns[0]), (500, columns[1]))):
        if not column:
            continue
        rows = len(column)
        gap = 10
        row_h = (486 - top - (rows - 1) * gap) / rows
        fits = c.fit_group(column, 330, row_h - 2, family=t['body'], bold=False, size_max=13.5,
                           size_min=10.5, pitch=1.36)
        for i, (text, fit) in enumerate(zip(column, fits)):
            y = top + i * (row_h + gap)
            number = column_index * middle + i + 1
            c.text(x, y - 2, 60, 40, f'{number:02d}', font=t['display'], bold=True, size_max=30,
                   size_min=20, color=t['accent_text'], pitch=0.98)
            c.text(x + 74, y, 330, row_h, text, font=t['body'], size_max=fit[0], size_min=fit[0],
                   color=t['ink'], pitch=1.36)
    _ps_page(c, meta)


def _ps_split(c, slide, layout, meta, data, *, image_left=True):
    t = c.theme
    content = slide['content']
    c.backdrop()
    if image_left:
        c.image(0, 0, 400, 540, data, mask='rect')
        c.rect(400, 0, 14, 540, t['accent'])
        tx, tw = 450, 450
    else:
        c.image(560, 0, 400, 540, data, mask='rect')
        c.rect(546, 0, 14, 540, t['accent'])
        tx, tw = 60, 450
    c.text(tx, 68, tw, 16, f'// {meta["number"]} · {meta.get("subject") or "ДОКЛАД"}'.upper(),
           font=t['mono'], bold=True, size_max=9.5, size_min=9, color=t['accent_text'], pitch=1.15)
    c.text(tx, 94, tw, 168, content['title'], font=t['display'], bold=True, size_max=40,
           size_min=20, color=t['ink'], pitch=0.98, upper=True)
    c.rect(tx, 272, tw - 30, 2.6, t['ink'])
    c.text(tx, 288, tw, 190, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['ink'], pitch=1.42)
    if image_left:
        _ps_page(c, meta)
    else:
        c.text(60, 502, 84, 26, meta['number'], font=t['display'], bold=True, size_max=19,
               size_min=14, color=t['ink'], pitch=1.0)


def poster_split_photo(c, slide, layout, meta, data):
    _ps_split(c, slide, layout, meta, data, image_left=True)


def poster_photo_bleed_left(c, slide, layout, meta, data):
    _ps_split(c, slide, layout, meta, data, image_left=False)


def poster_photo_circle(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.rect(604, 132, 300, 300, t['accent'])
    c.image(580, 110, 300, 300, data, mask='rect')
    c.text(60, 68, 470, 16, f'// {meta["number"]} · {meta.get("subject") or "ДОКЛАД"}'.upper(),
           font=t['mono'], bold=True, size_max=9.5, size_min=9, color=t['accent_text'], pitch=1.15)
    c.text(60, 94, 470, 168, content['title'], font=t['display'], bold=True, size_max=38,
           size_min=20, color=t['ink'], pitch=0.98, upper=True)
    c.rect(60, 276, 400, 2.6, t['ink'])
    c.text(60, 292, 450, 190, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['ink'], pitch=1.42)
    _ps_page(c, meta)


def poster_photo_full(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.image(0, 0, 960, 540, data, mask='rect')
    c.rect(0, 0, 960, 540, '000000', alpha=0.18)
    c.rect(60, 336, 700, 144, t['accent'])
    c.text(84, 352, 652, 62, content['title'], font=t['display'], bold=True, size_max=36,
           size_min=20, color=t['ink'], pitch=0.98, upper=True)
    c.text(84, 420, 640, 46, content['subtitle'], font=t['body'], size_max=13.5, size_min=10,
           color=t['ink'], pitch=1.3)
    c.rect(56, 42, 320, 30, '000000', alpha=0.45)
    c.rect(60, 52, 10, 10, t['accent'])
    c.text(80, 48, 290, 16, f'АФИША · {meta["number"]}', font=t['mono'], bold=True, size_max=9.2,
           size_min=9, color='FFFFFF', pitch=1.15)
    _ps_page(c, meta)


def poster_cards(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _ps_head(c, content, meta, size_max=42)
    items = content['cards']
    n = len(items)
    gap = 20
    cw = (840 - (n - 1) * gap) / n
    cy, ch = 212, 272
    title_fits = c.fit_group([i.get('title', '') for i in items], cw - 44, 46, family=t['display'],
                             bold=True, size_max=18, size_min=12, pitch=1.04)
    text_fits = c.fit_group([i.get('text', '') for i in items], cw - 44, ch - 154, family=t['body'],
                            bold=False, size_max=12.5, size_min=10.5, pitch=1.38)
    for i, item in enumerate(items):
        x = 60 + i * (cw + gap)
        c.rect(x, cy, cw, ch, t['surface'])
        c.rect(x + 22, cy + 22, 36, 36, t['accent'])
        c.icon(item.get('icon') or base._CARD_ICONS[i % len(base._CARD_ICONS)], x + 30, cy + 30, 20,
               t['ink'], 1.8)
        if item.get('title'):
            fit = title_fits[i]
            c.text(x + 22, cy + 76, cw - 44, 46, item['title'], font=t['display'], bold=True,
                   size_max=fit[0], size_min=fit[0], color=t['surface_ink'], pitch=1.04, upper=True)
        if item.get('text'):
            fit = text_fits[i]
            c.text(x + 22, cy + 128, cw - 44, ch - 150, item['text'], font=t['body'],
                   size_max=fit[0], size_min=fit[0], color=t['surface_muted'], pitch=1.38)
    _ps_page(c, meta)


def poster_stats(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _ps_head(c, content, meta, size_max=42)
    items = content['metrics']
    n = len(items)
    gap = 28
    cw = (840 - (n - 1) * gap) / n
    value_fits = c.fit_group([m['value'] for m in items], cw - 20, 110, family=t['display'],
                             bold=True, size_max=70, size_min=30, pitch=1.0)
    label_fits = c.fit_group([m['label'] for m in items], cw - 20, 96, family=t['body'],
                             bold=False, size_max=13.5, size_min=10.5, pitch=1.36)
    for i, item in enumerate(items):
        x = 60 + i * (cw + gap)
        if i:
            c.rect(x - gap / 2 - 0.8, 218, 1.6, 230, t['ink'])
        c.rect(x, 214, 56, 5, t['accent'])
        c.text(x, 236, cw - 20, 112, item['value'], font=t['display'], bold=True,
               size_max=value_fits[i][0], size_min=value_fits[i][0], color=t['accent_text'], pitch=1.0)
        c.text(x, 362, cw - 20, 96, item['label'], font=t['body'], size_max=label_fits[i][0],
               size_min=label_fits[i][0], color=t['ink'], pitch=1.36)
    _ps_page(c, meta)


def poster_steps(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _ps_head(c, content, meta, size_max=42)
    items = content['steps']
    n = len(items)
    gap = 24
    cw = (840 - (n - 1) * gap) / n
    cy = 208
    title_fits = c.fit_group([i.get('title', '') for i in items], cw, 50, family=t['display'],
                             bold=True, size_max=20, size_min=12, pitch=1.02)
    text_fits = c.fit_group([i.get('text', '') for i in items], cw, 160, family=t['body'],
                            bold=False, size_max=12.5, size_min=10.5, pitch=1.38)
    for i, item in enumerate(items):
        x = 60 + i * (cw + gap)
        c.rect(x, cy, cw, 40, t['ink'])
        c.text(x + 12, cy + 7, 52, 24, f'{i + 1:02d}', font=t['mono'], bold=True, size_max=14,
               size_min=12, color=t['accent'], pitch=1.0)
        if item.get('title'):
            c.text(x, cy + 54, cw, 50, item['title'], font=t['display'], bold=True,
                   size_max=title_fits[i][0], size_min=title_fits[i][0], color=t['ink'], pitch=1.02,
                   upper=True)
        if item.get('text'):
            c.text(x, cy + 108, cw, 160, item['text'], font=t['body'], size_max=text_fits[i][0],
                   size_min=text_fits[i][0], color=t['ink'], pitch=1.38)
    _ps_page(c, meta)


def poster_quote(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.text(56, 84, 130, 120, '«', font=t['display'], bold=True, size_max=110, size_min=80,
           color=t['accent'], pitch=0.95)
    c.text(200, 120, 710, 240, content['text'], font=t['display'], bold=True, size_max=36,
           size_min=20, color=t['ink'], pitch=1.02)
    c.rect(200, 398, 710, 3.2, t['ink'])
    if content.get('source'):
        c.text(200, 414, 660, 36, content['source'].upper(), font=t['mono'], bold=True,
               size_max=11, size_min=9.5, color=t['ink'], pitch=1.2)
    _ps_page(c, meta)


def poster_compare(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _ps_head(c, content, meta, size_max=42)
    left, right = content['left'], content['right']
    pw, py, ph = 402, 210, 266
    title_fits = c.fit_group([left['title'], right['title']], pw - 52, 40, family=t['display'],
                             bold=True, size_max=22, size_min=13, pitch=1.02)
    max_rows = max(len(left['items']), len(right['items']))
    row_h = (180 - (max_rows - 1) * 8) / max_rows
    item_fits = c.fit_group(left['items'] + right['items'], pw - 76, row_h - 2, family=t['body'],
                            bold=False, size_max=13, size_min=10.5, pitch=1.34)
    for panel_index, (x, panel) in enumerate(((60, left), (498, right))):
        dark = panel_index == 1
        if dark:
            c.rect(x, py, pw, ph, t['surface'])
            head_color, body_color = t['accent'], t['surface_ink']
        else:
            c.rect(x, py, pw, ph, None, line=t['ink'], line_w=2.0)
            head_color, body_color = t['ink'], t['ink']
        c.text(x + 26, py + 22, pw - 52, 40, panel['title'], font=t['display'], bold=True,
               size_max=title_fits[panel_index][0], size_min=title_fits[panel_index][0],
               color=head_color, pitch=1.02, upper=True)
        c.rect(x + 26, py + 66, 48, 4, t['accent'])
        offset = 0 if panel_index == 0 else len(left['items'])
        for i, text in enumerate(panel['items']):
            y = py + 82 + i * (row_h + 8)
            c.rect(x + 28, y + 7, 7, 7, t['accent'])
            c.text(x + 48, y, pw - 74, row_h, text, font=t['body'], size_max=item_fits[offset + i][0],
                   size_min=item_fits[offset + i][0], color=body_color, pitch=1.34)
    _ps_page(c, meta)


# =========================================================================== ЖУРНАЛ
def _mg_page(c, meta, *, y=36, color=None):
    t = c.theme
    c.label(804, y, 96, 50, meta['number'], font=t['display'], size_max=40, size_min=26,
            color=color or t['accent2'], pitch=1.0, align='r')


def _mg_head(c, content, meta, *, size_max=38, height=130):
    t = c.theme
    c.text(60, 48, 520, 14, (meta.get('subject') or 'Презентация').upper(), font=t['mono'],
           size_max=9.2, size_min=9, color=t['muted'], pitch=1.15)
    _mg_page(c, meta)
    c.rect(60, 100, 840, 1.0, t['line'])
    c.text(60, 116, 750, height, content['title'], font=t['display'], bold=False, size_max=size_max,
           size_min=19, color=t['ink'], pitch=1.1)


def magazine_cover(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.text(60, 48, 380, 14, 'ЖУРНАЛ · ПРЕЗЕНТАЦИЯ', font=t['mono'], size_max=9.2, size_min=9,
           color=t['muted'], pitch=1.15)
    c.label(470, 44, 180, 44, '№ ' + meta['number'], font=t['display'], size_max=30, size_min=22,
            color=t['accent2'], pitch=1.0, align='r')
    c.rect(60, 100, 580, 1.0, t['line'])
    c.image(690, 0, 270, 540, data, mask='rect')
    c.rect(676, 0, 1.4, 540, t['accent2'])
    c.text(60, 128, 590, 250, content['title'], font=t['display'], bold=False, size_max=46,
           size_min=24, color=t['ink'], pitch=1.08)
    c.rect(60, 392, 120, 1.6, t['accent2'])
    c.text(60, 410, 520, 76, content['subtitle'], font=t['body'], size_max=15, size_min=10.5,
           color=t['muted'], pitch=1.42)
    c.text(60, 500, 500, 28, meta.get('subject') or 'Презентация', font=t['accent_font'],
           size_max=24, size_min=18, color=t['accent_text'], pitch=1.1)


def magazine_closing(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _mg_page(c, meta)
    c.rect(60, 100, 840, 1.0, t['line'])
    c.text(120, 122, 720, 110, content['title'], font=t['display'], bold=False, size_max=40,
           size_min=22, color=t['ink'], pitch=1.1, align='c')
    if content.get('subtitle'):
        c.text(150, 240, 660, 78, content['subtitle'], font=t['accent_font'], size_max=26,
               size_min=16, color=t['accent_text'], pitch=1.18, align='c')
    c.rect(420, 334, 120, 1.4, t['accent2'])
    items = content.get('bullets') or []
    middle = (len(items) + 1) // 2
    columns = [items[:middle], items[middle:]]
    c.rect(480, 358, 1.0, 130, t['line'])
    for column_index, (x, column) in enumerate(((60, columns[0]), (510, columns[1]))):
        if not column:
            continue
        rows = len(column)
        gap = 8
        row_h = (130 - (rows - 1) * gap) / rows
        fits = c.fit_group(column, 360, row_h - 2, family=t['body'], bold=False, size_max=12.5,
                           size_min=10.5, pitch=1.36)
        for i, (text, fit) in enumerate(zip(column, fits)):
            y = 358 + i * (row_h + gap)
            number = column_index * middle + i + 1
            c.text(x, y, 46, 22, f'{number:02d}', font=t['accent_font'], size_max=19, size_min=15,
                   color=t['accent2'], pitch=1.1)
            c.text(x + 50, y, 340, row_h, text, font=t['body'], size_max=fit[0], size_min=fit[0],
                   color=t['ink'], pitch=1.36)


def magazine_section(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.text(600, 96, 264, 290, f'{meta["index"] + 1:02d}', font=t['display'], bold=False,
           size_max=190, size_min=100, color=base.blend(t['accent2'], t['bg'], 0.42), pitch=1.0,
           align='r')
    c.text(60, 120, 500, 14, 'РАЗДЕЛ', font=t['mono'], size_max=9.2, size_min=9,
           color=t['accent2'], pitch=1.15)
    c.text(60, 148, 500, 180, content['title'], font=t['display'], bold=False, size_max=42,
           size_min=22, color=t['ink'], pitch=1.1)
    c.rect(60, 350, 120, 1.6, t['accent2'])
    c.text(60, 368, 500, 100, content['subtitle'], font=t['accent_font'], size_max=26, size_min=16,
           color=t['accent_text'], pitch=1.18)
    _mg_page(c, meta)


def magazine_statement(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.rect(340, 96, 280, 1.0, t['accent2'])
    c.text(110, 114, 740, 216, content['title'], font=t['display'], bold=False, size_max=40,
           size_min=21, color=t['ink'], pitch=1.14, align='c')
    c.rect(440, 344, 80, 1.4, t['accent2'])
    c.text(170, 364, 620, 112, content['text'], font=t['body'], size_max=15, size_min=10.5,
           color=t['muted'], pitch=1.42, align='c')
    _mg_page(c, meta)


def magazine_bullets(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _mg_head(c, content, meta, height=120)
    top = 276
    if content.get('lead'):
        c.text(60, 256, 820, 46, content['lead'], font=t['body'], size_max=14.5, size_min=10.5,
               color=t['muted'], pitch=1.38)
        top = 314
    items = content.get('bullets') or []
    gap = 12
    row_h = (492 - top - (len(items) - 1) * gap) / max(1, len(items))
    fits = c.fit_group(items, 700, row_h - 2, family=t['body'], bold=False, size_max=14.5,
                       size_min=10.5, pitch=1.36)
    for i, (text, fit) in enumerate(zip(items, fits)):
        y = top + i * (row_h + gap)
        c.text(60, y - 2, 62, 34, f'{i + 1:02d}', font=t['display'], bold=False, size_max=26,
               size_min=18, color=t['accent2'], pitch=1.0)
        c.text(136, y, 700, row_h, text, font=t['body'], size_max=fit[0], size_min=fit[0],
               color=t['ink'], pitch=1.36)
        if i < len(items) - 1:
            c.rect(60, y + row_h + gap / 2 - 0.3, 840, 0.8, t['line'])


def _mg_split(c, slide, layout, meta, data, *, image_left=True):
    t = c.theme
    content = slide['content']
    c.backdrop()
    if image_left:
        c.image(0, 0, 400, 540, data, mask='rect')
        c.rect(424, 0, 1.2, 540, t['accent2'])
        tx, tw = 458, 442
    else:
        c.image(560, 0, 400, 540, data, mask='rect')
        c.rect(536, 0, 1.2, 540, t['accent2'])
        tx, tw = 60, 442
    c.text(tx, 58, 360, 14, (meta.get('subject') or 'Презентация').upper(), font=t['mono'],
           size_max=9.2, size_min=9, color=t['muted'], pitch=1.15)
    c.label(tx + tw - 60, 44, 60, 38, meta['number'], font=t['display'], size_max=30, size_min=22,
            color=t['accent2'], pitch=1.0, align='r')
    c.text(tx, 96, tw, 168, content['title'], font=t['display'], bold=False, size_max=34,
           size_min=19, color=t['ink'], pitch=1.1)
    c.rect(tx, 276, 120, 1.4, t['accent2'])
    c.text(tx, 294, tw - 16, 190, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['ink'], pitch=1.42)


def magazine_split_photo(c, slide, layout, meta, data):
    _mg_split(c, slide, layout, meta, data, image_left=True)


def magazine_photo_bleed_left(c, slide, layout, meta, data):
    _mg_split(c, slide, layout, meta, data, image_left=False)


def magazine_photo_circle(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.ellipse(604, 148, 300, None, line=t['accent2'], line_w=1.4)
    c.image(590, 134, 300, 300, data, mask='circle')
    c.text(60, 48, 460, 14, (meta.get('subject') or 'Презентация').upper(), font=t['mono'],
           size_max=9.2, size_min=9, color=t['muted'], pitch=1.15)
    _mg_page(c, meta, color=t['accent2'])
    c.rect(60, 100, 500, 1.0, t['line'])
    c.text(60, 116, 500, 140, content['title'], font=t['display'], bold=False, size_max=34,
           size_min=19, color=t['ink'], pitch=1.1)
    c.text(60, 286, 470, 190, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['ink'], pitch=1.42)


def magazine_photo_full(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.image(0, 0, 960, 540, data, mask='rect')
    c.rect(0, 0, 960, 540, '000000', alpha=0.30)
    c.rect(0, 0, 640, 540, '000000', alpha=0.30)
    c.rect(64, 150, 48, 3, t['accent2'])
    c.text(64, 170, 580, 176, content['title'], font=t['display'], bold=False, size_max=44,
           size_min=24, color='FFFFFF', pitch=1.08)
    c.text(64, 366, 520, 104, content['subtitle'], font=t['accent_font'], size_max=30, size_min=17,
           color='F3EFE6', pitch=1.2)
    c.label(804, 484, 96, 36, meta['number'], font=t['display'], size_max=26, size_min=20,
            color='FFFFFF', pitch=1.0, align='r')


def magazine_cards(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _mg_head(c, content, meta, height=120)
    items = content['cards']
    n = len(items)
    gap = 30
    cw = (840 - (n - 1) * gap) / n
    cy, ch = 284, 212
    title_fits = c.fit_group([i.get('title', '') for i in items], cw, 54, family=t['display'],
                             bold=False, size_max=21, size_min=13, pitch=1.1)
    text_fits = c.fit_group([i.get('text', '') for i in items], cw, ch - 92, family=t['body'],
                            bold=False, size_max=12.5, size_min=10.5, pitch=1.38)
    for i, item in enumerate(items):
        x = 60 + i * (cw + gap)
        c.rect(x, cy, 44, 1.6, t['accent2'])
        c.icon(item.get('icon') or base._CARD_ICONS[i % len(base._CARD_ICONS)], x, cy + 14, 22,
               t['accent_text'], 1.6)
        if item.get('title'):
            fit = title_fits[i]
            c.text(x, cy + 46, cw, 54, item['title'], font=t['display'], bold=False,
                   size_max=fit[0], size_min=fit[0], color=t['ink'], pitch=1.1)
        if item.get('text'):
            fit = text_fits[i]
            c.text(x, cy + 106, cw, ch - 110, item['text'], font=t['body'], size_max=fit[0],
                   size_min=fit[0], color=t['muted'], pitch=1.38)


def magazine_stats(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _mg_head(c, content, meta, height=120)
    items = content['metrics']
    n = len(items)
    gap = 30
    cw = (840 - (n - 1) * gap) / n
    value_fits = c.fit_group([m['value'] for m in items], cw, 96, family=t['display'], bold=False,
                             size_max=56, size_min=26, pitch=1.0)
    label_fits = c.fit_group([m['label'] for m in items], cw, 96, family=t['body'], bold=False,
                             size_max=13.5, size_min=10.5, pitch=1.36)
    for i, item in enumerate(items):
        x = 60 + i * (cw + gap)
        c.rect(x, 280, cw, 1.2, t['accent2'])
        c.text(x, 298, cw, 96, item['value'], font=t['display'], bold=False,
               size_max=value_fits[i][0], size_min=value_fits[i][0], color=t['accent'], pitch=1.0)
        c.text(x, 402, cw, 96, item['label'], font=t['body'], size_max=label_fits[i][0],
               size_min=label_fits[i][0], color=t['muted'], pitch=1.36)


def magazine_steps(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _mg_head(c, content, meta, height=120)
    items = content['steps']
    n = len(items)
    gap = 10
    top, bottom = 274, 494
    row_h = (bottom - top - (n - 1) * gap) / n
    title_fits = c.fit_group([i.get('title', '') for i in items], 720, 26, family=t['body'],
                             bold=True, size_max=15.5, size_min=11, pitch=1.2)
    text_fits = c.fit_group([i.get('text', '') for i in items], 720, row_h - 28, family=t['body'],
                            bold=False, size_max=12.5, size_min=10.5, pitch=1.36)
    for i, item in enumerate(items):
        y = top + i * (row_h + gap)
        c.text(60, y - 2, 62, 34, f'{i + 1:02d}', font=t['display'], bold=False, size_max=26,
               size_min=18, color=t['accent2'], pitch=1.0)
        if item.get('title'):
            c.text(136, y, 720, 26, item['title'], font=t['body'], bold=True,
                   size_max=title_fits[i][0], size_min=title_fits[i][0], color=t['ink'], pitch=1.2)
        if item.get('text'):
            c.text(136, y + 26, 720, row_h - 28, item['text'], font=t['body'],
                   size_max=text_fits[i][0], size_min=text_fits[i][0], color=t['muted'], pitch=1.36)
        if i < n - 1:
            c.rect(60, y + row_h + gap / 2 - 0.3, 840, 0.8, t['line'])


def magazine_quote(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _mg_page(c, meta)
    c.text(96, 74, 660, 14, content['title'].upper(), font=t['mono'], size_max=9.2, size_min=9,
           color=t['accent2'], pitch=1.15)
    c.text(100, 120, 760, 240, content['text'], font=t['accent_font'], size_max=44, size_min=22,
           color=t['accent'], pitch=1.14, align='c')
    c.rect(420, 388, 120, 1.4, t['accent2'])
    if content.get('source'):
        c.text(180, 406, 600, 40, content['source'], font=t['display'], bold=False,
               size_max=17, size_min=12, color=t['ink'], pitch=1.16, align='c')


def magazine_compare(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _mg_head(c, content, meta, height=120)
    left, right = content['left'], content['right']
    c.rect(479, 268, 1.0, 224, t['accent2'])
    title_fits = c.fit_group([left['title'], right['title']], 360, 44, family=t['display'],
                             bold=False, size_max=24, size_min=14, pitch=1.08)
    max_rows = max(len(left['items']), len(right['items']))
    row_h = (168 - (max_rows - 1) * 8) / max_rows
    item_fits = c.fit_group(left['items'] + right['items'], 350, row_h - 2, family=t['body'],
                            bold=False, size_max=13, size_min=10.5, pitch=1.34)
    for panel_index, (x, panel, color) in enumerate(((60, left, t['accent_text']), (510, right, t['ink']))):
        c.text(x, 270, 360, 44, panel['title'], font=t['display'], bold=False,
               size_max=title_fits[panel_index][0], size_min=title_fits[panel_index][0],
               color=color, pitch=1.08)
        c.rect(x, 320, 360, 1.0, t['line'])
        offset = 0 if panel_index == 0 else len(left['items'])
        for i, text in enumerate(panel['items']):
            y = 336 + i * (row_h + 8)
            c.ellipse(x, y + 6, 5, t['accent2'])
            c.text(x + 18, y, 350, row_h, text, font=t['body'], size_max=item_fits[offset + i][0],
                   size_min=item_fits[offset + i][0], color=t['ink'], pitch=1.34)


# ========================================================================== ЧЕРТЁЖ
def _bp_marks(c, x, y, w, h, color, *, size=12, thickness=1.4, alpha=1.0):
    """Corner registration marks (non-pointing) around a frame."""
    for (cx, cy, dx, dy) in ((x, y, 1, 1), (x + w, y, -1, 1), (x, y + h, 1, -1), (x + w, y + h, -1, -1)):
        c.rect(min(cx, cx + dx * size), cy if dy > 0 else cy - thickness, size, thickness, color, alpha=alpha)
        c.rect(cx if dx > 0 else cx - thickness, min(cy, cy + dy * size), thickness, size, color, alpha=alpha)


def _bp_page(c, meta, *, x=792, align='r'):
    t = c.theme
    c.label(x, 508, 108, 14, f'{meta["number"]} / {meta["total"]}', font=t['mono'], size_max=9,
            size_min=9, color=t['accent'], pitch=1.1, align=align)


def _bp_head(c, content, meta, *, size_max=28, label=None):
    t = c.theme
    c.text(60, 42, 640, 14, label or f'FIG. {meta["number"]} / {meta.get("subject") or "ДОКЛАД"}'.upper(),
           font=t['mono'], size_max=9.2, size_min=9, color=t['accent'], pitch=1.15)
    c.text(60, 64, 840, 88, content['title'], font=t['display'], bold=True, size_max=size_max,
           size_min=17, color=t['ink'], pitch=1.12)
    c.rect(60, 160, 840, 1.0, t['accent'], alpha=0.7)
    c.rect(60, 160, 64, 3, t['accent'])


def blueprint_cover(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.rect(40, 40, 880, 460, None, line=t['line'], line_w=1.0)
    c.text(64, 58, 560, 14, f'FIG. 01 / {meta.get("subject") or "ПРЕЗЕНТАЦИЯ"}'.upper(),
           font=t['mono'], size_max=9.2, size_min=9, color=t['accent'], pitch=1.15)
    c.text(64, 132, 520, 210, content['title'], font=t['display'], bold=True, size_max=34,
           size_min=18, color=t['ink'], pitch=1.16)
    c.rect(64, 360, 84, 3, t['accent'])
    c.text(64, 376, 480, 104, content['subtitle'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.42)
    c.image(616, 96, 280, 392, data, mask='rect')
    _bp_marks(c, 616, 96, 280, 392, t['accent'])
    c.text(616, 500, 160, 14, 'ИЛЛЮСТРАЦИЯ 01', font=t['mono'], size_max=9, size_min=9,
           color=t['muted'], pitch=1.1)
    _bp_page(c, meta)


def blueprint_closing(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.rect(40, 40, 880, 460, None, line=t['line'], line_w=1.0)
    _bp_head(c, content, meta, label=f'FIG. {meta["number"]} / ВЫВОДЫ', size_max=30)
    items = content.get('bullets') or []
    top, bottom, gap = 196, 478, 10
    row_h = (bottom - top - (len(items) - 1) * gap) / max(1, len(items))
    fits = c.fit_group(items, 740, row_h - 2, family=t['body'], bold=False, size_max=14,
                       size_min=10.5, pitch=1.36)
    for i, (text, fit) in enumerate(zip(items, fits)):
        y = top + i * (row_h + gap)
        c.icon('check', 64, y + 2, 15, t['accent'], 1.8)
        c.text(96, y, 740, row_h, text, font=t['body'], size_max=fit[0], size_min=fit[0],
               color=t['ink'], pitch=1.36)
        if i < len(items) - 1:
            c.rect(64, y + row_h + gap / 2 - 0.3, 800, 0.6, t['line'])
    _bp_page(c, meta)


def blueprint_section(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.rect(60, 150, 232, 220, None, line=t['accent'], line_w=1.4)
    c.text(60, 194, 232, 160, f'{meta["index"] + 1:02d}', font=t['display'], bold=True,
           size_max=120, size_min=70, color=t['accent'], pitch=1.0, align='c')
    c.text(60, 382, 232, 14, 'РАЗДЕЛ', font=t['mono'], size_max=9.2, size_min=9,
           color=t['accent2'], pitch=1.15, align='c')
    c.text(336, 150, 560, 14, f'FIG. {meta["number"]} / SECTION', font=t['mono'], size_max=9.2,
           size_min=9, color=t['accent'], pitch=1.15)
    c.text(336, 176, 560, 140, content['title'], font=t['display'], bold=True, size_max=32,
           size_min=17, color=t['ink'], pitch=1.14)
    c.rect(336, 324, 64, 2.4, t['accent'])
    c.text(336, 340, 520, 86, content['subtitle'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.4)
    _bp_page(c, meta)


def blueprint_statement(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.rect(60, 128, 840, 316, None, line=t['accent'], line_w=1.2)
    _bp_marks(c, 60, 128, 840, 316, t['accent2'], size=16, thickness=2)
    c.text(88, 148, 400, 14, 'ТЕЗИС', font=t['mono'], size_max=9.2, size_min=9, color=t['accent'],
           pitch=1.15)
    c.text(88, 174, 780, 150, content['title'], font=t['body'], bold=True, size_max=32,
           size_min=18, color=t['ink'], pitch=1.28)
    c.text(88, 340, 720, 84, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.42)
    _bp_page(c, meta)


def blueprint_bullets(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _bp_head(c, content, meta)
    top = 180
    if content.get('lead'):
        c.text(60, 176, 800, 44, content['lead'], font=t['body'], size_max=14, size_min=10.5,
               color=t['muted'], pitch=1.36)
        top = 232
    items = content.get('bullets') or []
    gap = 8
    row_h = (482 - top - (len(items) - 1) * gap) / max(1, len(items))
    fits = c.fit_group(items, 690, row_h - 2, family=t['body'], bold=False, size_max=14,
                       size_min=10.5, pitch=1.36)
    for i, (text, fit) in enumerate(zip(items, fits)):
        y = top + i * (row_h + gap)
        c.text(60, y + 2, 48, 16, f'{i + 1:02d}', font=t['mono'], bold=True, size_max=10.5,
               size_min=9.5, color=t['accent'], pitch=1.15)
        c.rect(112, y + 6, 6, 6, t['accent'])
        c.text(136, y, 690, row_h, text, font=t['body'], size_max=fit[0], size_min=fit[0],
               color=t['ink'], pitch=1.36)
        if i < len(items) - 1:
            c.rect(60, y + row_h + gap / 2 - 0.3, 840, 0.6, t['line'])
    _bp_page(c, meta)


def _bp_split(c, slide, layout, meta, data, *, image_right=True):
    t = c.theme
    content = slide['content']
    c.backdrop()
    if image_right:
        c.image(600, 0, 360, 540, data, mask='rect')
        _bp_marks(c, 600, 0, 360, 540, t['accent'])
        c.rect(598, 0, 2, 540, t['accent'])
        tx, tw = 60, 490
    else:
        c.image(0, 0, 360, 540, data, mask='rect')
        _bp_marks(c, 0, 0, 360, 540, t['accent'])
        c.rect(360, 0, 2, 540, t['accent'])
        tx, tw = 410, 490
    c.text(tx, 56, 460, 14, f'FIG. {meta["number"]} / {meta.get("subject") or "ДОКЛАД"}'.upper(),
           font=t['mono'], size_max=9.2, size_min=9, color=t['accent'], pitch=1.15)
    c.text(tx, 78, tw, 190, content['title'], font=t['display'], bold=True, size_max=28,
           size_min=17, color=t['ink'], pitch=1.16)
    c.rect(tx, 282, 64, 2.4, t['accent'])
    c.text(tx, 300, tw - 10, 174, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.42)
    if image_right:
        _bp_page(c, meta, x=60, align='l')
    else:
        _bp_page(c, meta)


def blueprint_split_photo(c, slide, layout, meta, data):
    _bp_split(c, slide, layout, meta, data, image_right=True)


def blueprint_photo_bleed_left(c, slide, layout, meta, data):
    _bp_split(c, slide, layout, meta, data, image_right=False)


def blueprint_photo_circle(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _bp_head(c, content, meta)
    c.text(60, 206, 470, 250, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.42)
    c.ellipse(586, 178, 308, None, line=t['accent'], line_w=1.2)
    c.image(590, 182, 300, 300, data, mask='circle')
    for (x, y, w, h) in ((730, 162, 20, 2.2), (730, 500, 20, 2.2), (570, 322, 2.2, 20), (908, 322, 2.2, 20)):
        c.rect(x, y, w, h, t['accent2'])
    _bp_page(c, meta)


def blueprint_photo_full(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.image(0, 0, 960, 540, data, mask='rect')
    c.rect(0, 0, 960, 540, t['bg'], alpha=0.52)
    c.rect(0, 0, 640, 540, t['bg'], alpha=0.30)
    _bp_marks(c, 36, 36, 888, 468, t['accent'], size=22, thickness=2)
    c.text(64, 64, 480, 14, f'FIG. {meta["number"]} / FULL FRAME', font=t['mono'], size_max=9,
           size_min=9, color=t['accent'], pitch=1.15)
    c.rect(60, 314, 660, 156, None, line=t['accent'], line_w=1.4)
    c.text(84, 330, 612, 74, content['title'], font=t['display'], bold=True, size_max=28,
           size_min=17, color='FFFFFF', pitch=1.14)
    c.text(84, 410, 580, 46, content['subtitle'], font=t['body'], size_max=13.5, size_min=10,
           color='D7E3F8', pitch=1.3)
    _bp_page(c, meta)


def blueprint_cards(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _bp_head(c, content, meta)
    items = content['cards']
    n = len(items)
    gap = 22
    cw = (840 - (n - 1) * gap) / n
    cy, ch = 190, 290
    title_fits = c.fit_group([i.get('title', '') for i in items], cw - 44, 46, family=t['display'],
                             bold=True, size_max=14.5, size_min=10, pitch=1.16)
    text_fits = c.fit_group([i.get('text', '') for i in items], cw - 44, ch - 162, family=t['body'],
                            bold=False, size_max=12.5, size_min=10, pitch=1.38)
    for i, item in enumerate(items):
        x = 60 + i * (cw + gap)
        c.rect(x, cy, cw, ch, t['surface'], line=t['line'], line_w=1.0)
        c.rect(x + 20, cy + 20, 40, 40, None, line=t['accent'], line_w=1.2)
        c.icon(item.get('icon') or base._CARD_ICONS[i % len(base._CARD_ICONS)], x + 29, cy + 29, 22,
               t['accent'], 1.6)
        c.text(x + cw - 58, cy + 24, 38, 16, f'{i + 1:02d}', font=t['mono'], bold=True,
               size_max=10, size_min=9, color=t['accent2'], pitch=1.15, align='r')
        if item.get('title'):
            fit = title_fits[i]
            c.text(x + 22, cy + 76, cw - 44, 46, item['title'], font=t['display'], bold=True,
                   size_max=fit[0], size_min=fit[0], color=t['ink'], pitch=1.16)
        if item.get('text'):
            fit = text_fits[i]
            c.text(x + 22, cy + 130, cw - 44, ch - 154, item['text'], font=t['body'],
                   size_max=fit[0], size_min=fit[0], color=t['muted'], pitch=1.38)
    _bp_page(c, meta)


def blueprint_stats(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _bp_head(c, content, meta)
    items = content['metrics']
    n = len(items)
    gap = 22
    cw = (840 - (n - 1) * gap) / n
    value_fits = c.fit_group([m['value'] for m in items], cw - 36, 96, family=t['display'],
                             bold=True, size_max=52, size_min=24, pitch=1.08)
    label_fits = c.fit_group([m['label'] for m in items], cw - 36, 96, family=t['body'],
                             bold=False, size_max=13, size_min=10, pitch=1.36)
    for i, item in enumerate(items):
        x = 60 + i * (cw + gap)
        c.rect(x, 210, cw, 230, t['surface'], line=t['line'], line_w=1.0)
        _bp_marks(c, x, 210, cw, 230, t['accent2'], size=10, thickness=1.6)
        c.text(x + 18, 228, cw - 36, 96, item['value'], font=t['display'], bold=True,
               size_max=value_fits[i][0], size_min=value_fits[i][0], color=t['accent'], pitch=1.08)
        c.rect(x + 18, 332, 36, 2, t['accent2'])
        c.text(x + 18, 344, cw - 36, 84, item['label'], font=t['body'], size_max=label_fits[i][0],
               size_min=label_fits[i][0], color=t['muted'], pitch=1.36)
    _bp_page(c, meta)


def blueprint_steps(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _bp_head(c, content, meta)
    items = content['steps']
    n = len(items)
    gap = 24
    cw = (840 - (n - 1) * gap) / n
    cy = 206
    title_fits = c.fit_group([i.get('title', '') for i in items], cw - 10, 46, family=t['display'],
                             bold=True, size_max=15, size_min=10.5, pitch=1.16)
    text_fits = c.fit_group([i.get('text', '') for i in items], cw - 10, 160, family=t['body'],
                            bold=False, size_max=12.5, size_min=10.5, pitch=1.38)
    if n > 1:
        c.rect(60 + 19, cy + 18, 840 - 38, 1.0, t['line'])
    for i, item in enumerate(items):
        x = 60 + i * (cw + gap)
        c.rect(x, cy, 38, 38, t['bg'], line=t['accent'], line_w=1.4)
        c.text(x, cy, 38, 38, f'{i + 1:02d}', font=t['mono'], bold=True, size_max=12,
               size_min=10, color=t['accent'], pitch=1.0, align='c', anchor='m')
        if item.get('title'):
            c.text(x, cy + 54, cw - 10, 46, item['title'], font=t['display'], bold=True,
                   size_max=title_fits[i][0], size_min=title_fits[i][0], color=t['ink'], pitch=1.16)
        if item.get('text'):
            c.text(x, cy + 106, cw - 10, 164, item['text'], font=t['body'],
                   size_max=text_fits[i][0], size_min=text_fits[i][0], color=t['muted'], pitch=1.38)
    _bp_page(c, meta)


def blueprint_quote(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.rect(60, 120, 840, 300, None, line=t['court'] if 'court' in t else t['line'], line_w=1.0)
    c.text(84, 96, 50, 70, '“', font=t['display'], bold=True, size_max=60, size_min=44,
           color=t['accent'], pitch=0.95)
    c.text(150, 104, 700, 16, content['title'].upper(), font=t['mono'], size_max=9.2,
           size_min=9, color=t['accent'], pitch=1.15)
    c.text(150, 132, 706, 222, content['text'], font=t['body'], bold=True, size_max=29,
           size_min=17, color=t['ink'], pitch=1.34)
    c.rect(150, 366, 44, 2.4, t['accent'])
    if content.get('source'):
        c.text(150, 382, 660, 28, content['source'], font=t['mono'], size_max=10, size_min=9,
               color=t['accent2'], pitch=1.2)
    _bp_page(c, meta)


def blueprint_compare(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _bp_head(c, content, meta)
    left, right = content['left'], content['right']
    pw, py, ph = 402, 190, 296
    title_fits = c.fit_group([left['title'], right['title']], pw - 80, 40, family=t['display'],
                             bold=True, size_max=14.5, size_min=10.5, pitch=1.16)
    max_rows = max(len(left['items']), len(right['items']))
    row_h = (196 - (max_rows - 1) * 10) / max_rows
    item_fits = c.fit_group(left['items'] + right['items'], pw - 76, row_h - 2, family=t['body'],
                            bold=False, size_max=12.5, size_min=10, pitch=1.36)
    for panel_index, (x, panel, color, letter) in enumerate(((60, left, t['accent'], 'A'),
                                                              (498, right, t['accent2'], 'B'))):
        c.rect(x, py, pw, ph, t['surface'], line=t['line'], line_w=1.0)
        _bp_marks(c, x, py, pw, ph, color, size=10, thickness=1.6)
        c.rect(x + 24, py + 22, 28, 28, None, line=color, line_w=1.2)
        c.text(x + 24, py + 22, 28, 28, letter, font=t['mono'], bold=True, size_max=12, size_min=10,
               color=color, pitch=1.0, align='c', anchor='m')
        c.text(x + 64, py + 24, pw - 88, 40, panel['title'], font=t['display'], bold=True,
               size_max=title_fits[panel_index][0], size_min=title_fits[panel_index][0],
               color=color, pitch=1.16)
        c.rect(x + 24, py + 68, pw - 48, 0.8, t['line'])
        offset = 0 if panel_index == 0 else len(left['items'])
        for i, text in enumerate(panel['items']):
            y = py + 82 + i * (row_h + 10)
            c.rect(x + 26, y + 7, 6, 6, color)
            c.text(x + 44, y, pw - 72, row_h, text, font=t['body'], size_max=item_fits[offset + i][0],
                   size_min=item_fits[offset + i][0], color=t['ink'], pitch=1.36)
    _bp_page(c, meta)


# ---------------------------------------------------------------------- registries
RENDERERS = {
    'newspaper': {
        'cover': newspaper_cover, 'closing': newspaper_closing, 'section': newspaper_section,
        'statement': newspaper_statement, 'bullets': newspaper_bullets, 'split_photo': newspaper_split_photo,
        'photo_bleed_left': newspaper_photo_bleed_left, 'photo_circle': newspaper_photo_circle,
        'photo_full': newspaper_photo_full, 'cards': newspaper_cards, 'stats': newspaper_stats,
        'steps': newspaper_steps, 'quote': newspaper_quote, 'compare': newspaper_compare,
    },
    'neon': {
        'cover': neon_cover, 'closing': neon_closing, 'section': neon_section,
        'statement': neon_statement, 'bullets': neon_bullets, 'split_photo': neon_split_photo,
        'photo_bleed_left': neon_photo_bleed_left, 'photo_circle': neon_photo_circle,
        'photo_full': neon_photo_full, 'cards': neon_cards, 'stats': neon_stats,
        'steps': neon_steps, 'quote': neon_quote, 'compare': neon_compare,
    },
    'poster': {
        'cover': poster_cover, 'closing': poster_closing, 'section': poster_section,
        'statement': poster_statement, 'bullets': poster_bullets, 'split_photo': poster_split_photo,
        'photo_bleed_left': poster_photo_bleed_left, 'photo_circle': poster_photo_circle,
        'photo_full': poster_photo_full, 'cards': poster_cards, 'stats': poster_stats,
        'steps': poster_steps, 'quote': poster_quote, 'compare': poster_compare,
    },
    'magazine': {
        'cover': magazine_cover, 'closing': magazine_closing, 'section': magazine_section,
        'statement': magazine_statement, 'bullets': magazine_bullets, 'split_photo': magazine_split_photo,
        'photo_bleed_left': magazine_photo_bleed_left, 'photo_circle': magazine_photo_circle,
        'photo_full': magazine_photo_full, 'cards': magazine_cards, 'stats': magazine_stats,
        'steps': magazine_steps, 'quote': magazine_quote, 'compare': magazine_compare,
    },
    'blueprint': {
        'cover': blueprint_cover, 'closing': blueprint_closing, 'section': blueprint_section,
        'statement': blueprint_statement, 'bullets': blueprint_bullets, 'split_photo': blueprint_split_photo,
        'photo_bleed_left': blueprint_photo_bleed_left, 'photo_circle': blueprint_photo_circle,
        'photo_full': blueprint_photo_full, 'cards': blueprint_cards, 'stats': blueprint_stats,
        'steps': blueprint_steps, 'quote': blueprint_quote, 'compare': blueprint_compare,
    },
}

PORTRAIT = ('1024x1536', '2:3')
SQUARE = ('1024x1024', '1:1')
WIDE = ('1536x864', '16:9')
IMAGE_SPECS = {}
for _variant in ('newspaper', 'neon', 'poster', 'magazine', 'blueprint'):
    IMAGE_SPECS[(_variant, 'cover')] = PORTRAIT + ('вертикальный портретный кадр 2:3 на обложке',)
    IMAGE_SPECS[(_variant, 'split_photo')] = PORTRAIT + ('вертикальный кадр 2:3 в соседней колонке',)
    IMAGE_SPECS[(_variant, 'photo_bleed_left')] = PORTRAIT + (
        ('широкий кадр 16:9 верхней полосой через весь слайд' if _variant == 'newspaper'
         else 'вертикальный кадр 2:3 во всю высоту рядом с текстом'),)
    IMAGE_SPECS[(_variant, 'photo_circle')] = SQUARE + ('квадратный кадр 1:1 в рамке рядом с текстом',)
    IMAGE_SPECS[(_variant, 'photo_full')] = WIDE + ('широкий кадр 16:9 на весь слайд под затемнением',)
# newspaper uses a wide top band on its bleed layout
IMAGE_SPECS[('newspaper', 'photo_bleed_left')] = WIDE + ('широкая полоса 16:9 во всю ширину сверху',)
IMAGE_SPECS[('newspaper', 'photo_full')] = WIDE + ('широкий кадр 16:9 верхней частью слайда',)

# three structurally new variants: cinema, swiss, atlas
from .deck_variants_modern import RENDERERS as _MODERN_RENDERERS, IMAGE_SPECS as _MODERN_SPECS

RENDERERS.update(_MODERN_RENDERERS)
IMAGE_SPECS.update(_MODERN_SPECS)

# redesigned editorial/grid/neon/magazine/blueprint and targeted layout overrides
from .deck_design_a import RENDERERS as _DA_RENDERERS, IMAGE_SPECS as _DA_SPECS
from .deck_design_b import RENDERERS as _DB_RENDERERS, IMAGE_SPECS as _DB_SPECS
from .deck_design_c import RENDERERS as _DC_RENDERERS, IMAGE_SPECS as _DC_SPECS, OVERRIDES as _DC_OVERRIDES

RENDERERS.update(_DA_RENDERERS)
RENDERERS.update(_DB_RENDERERS)
RENDERERS.update(_DC_RENDERERS)
for _variant, _entries in _DC_OVERRIDES.items():
    RENDERERS[_variant].update(_entries)
IMAGE_SPECS.update(_DA_SPECS)
IMAGE_SPECS.update(_DB_SPECS)
IMAGE_SPECS.update(_DC_SPECS)

from .deck_design_glass import RENDERERS as _GLASS_RENDERERS, IMAGE_SPECS as _GLASS_SPECS
RENDERERS.update(_GLASS_RENDERERS)
IMAGE_SPECS.update(_GLASS_SPECS)

from .deck_design_atlas import RENDERERS as _ATLAS_RENDERERS, IMAGE_SPECS as _ATLAS_SPECS
RENDERERS.update(_ATLAS_RENDERERS)
IMAGE_SPECS.update(_ATLAS_SPECS)
