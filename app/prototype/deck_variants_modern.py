"""Three structurally new deck variants: cinema, swiss, atlas.

They change the composition itself, not only colour: full-bleed horizontal photos with
centred captions (cinema), a Swiss grid with a wide image strip and solid info panels
(swiss), and soft geometric shapes — pill photos, circle numbers, stacked cards (atlas).
Every layout follows the same rules as the rest of the engine: disjoint text boxes,
measured auto-fit (never truncated), labels >= 9 pt, page number on every slide.
"""
from __future__ import annotations
from . import native_presentations as base

W, H = 960.0, 540.0


# =============================================================== КИНО (cinema)
def _cn_page(c, meta, color=None, *, x=796, align='r'):
    t = c.theme
    c.text(x, 506, 100, 14, f'{meta["number"]} / {meta["total"]}', font=t['mono'], size_max=9.5,
           size_min=9, color=color or t['muted'], pitch=1.1, align=align)


def _cn_scrim(c, top, bottom, base_color, amount):
    c.rect(0, top, 960, bottom - top, base_color, alpha=amount)


def cinema_cover(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.image(0, 0, 960, 540, data, mask='rect')
    c.rect(0, 0, 960, 540, '0B0B0F', alpha=0.56)
    c.rect(0, 300, 960, 240, '0B0B0F', alpha=0.40)
    c.text(120, 54, 720, 16, (meta.get('subject') or 'Презентация').upper(), font=t['mono'],
           size_max=9.5, size_min=9, color=t['accent_text'], pitch=1.15, align='c')
    c.text(100, 150, 760, 150, content['title'], font=t['display'], size_max=40, size_min=22,
           color=t['ink'], pitch=1.2, align='c')
    c.rect(450, 318, 60, 2, t['accent'])
    c.text(180, 340, 600, 100, content['subtitle'], font=t['body'], size_max=15, size_min=10.5,
           color='E4DDD0', pitch=1.45, align='c')
    _cn_page(c, meta, 'FFFFFF')


def cinema_closing(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.rect(64, 43, 48, 3, t['accent'])
    c.rect(64, 44, 832, 1.0, t['line'])
    c.text(140, 96, 680, 100, content['title'], font=t['display'], size_max=38, size_min=22,
           color=t['ink'], pitch=1.2, align='c')
    c.rect(450, 216, 60, 2, t['accent'])
    if content.get('subtitle'):
        c.text(180, 236, 600, 54, content['subtitle'], font=t['body'], size_max=14.5,
               size_min=10.5, color=t['muted'], pitch=1.42, align='c')
    items = content.get('bullets') or []
    n = len(items)
    if n:
        gap = 28 if n <= 3 else 20
        cw = (832 - (n - 1) * gap) / n
        top = 312
        fits = c.fit_group(items, cw - 8, 132, family=t['body'], bold=False, size_max=12.5,
                           size_min=10, pitch=1.45)
        for i, (text, fit) in enumerate(zip(items, fits)):
            x = 64 + i * (cw + gap)
            c.text(x, top, cw, 34, f'{i + 1:02d}', font=t['display'], size_max=24, size_min=15,
                   color=t['accent_text'], pitch=1.05, align='c')
            c.text(x, top + 40, cw, 132, text, font=t['body'], size_max=fit[0], size_min=fit[0],
                   color=t['ink'], pitch=1.45, align='c')
    _cn_page(c, meta)


def cinema_section(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.rect(64, 110, 8, 8, t['accent'])
    c.text(64, 144, 420, 230, f'{meta["index"] + 1:02d}', font=t['display'], size_max=150,
           size_min=70, color=t['accent_text'], pitch=1.0)
    c.rect(486, 140, 2, 240, t['accent'], alpha=0.8)
    c.text(516, 140, 364, 14, 'РАЗДЕЛ', font=t['mono'], size_max=9.2, size_min=9,
           color=t['accent_text'], pitch=1.15)
    c.text(516, 166, 364, 150, content['title'], font=t['display'], size_max=32, size_min=18,
           color=t['ink'], pitch=1.18)
    c.text(516, 332, 360, 120, content['subtitle'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.42)
    _cn_page(c, meta)


def cinema_statement(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(180, 64, 600, 14, 'ТЕЗИС', font=t['mono'], size_max=9.5, size_min=9,
           color=t['accent_text'], pitch=1.15, align='c')
    c.text(90, 118, 780, 180, content['title'], font=t['display'], size_max=44, size_min=22,
           color=t['ink'], pitch=1.18, align='c')
    c.rect(450, 316, 60, 2, t['accent'])
    c.text(150, 340, 660, 126, content['text'], font=t['body'], size_max=15, size_min=10.5,
           color=t['muted'], pitch=1.45, align='c')
    _cn_page(c, meta)


def cinema_bullets(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.rect(64, 60, 40, 2, t['accent'])
    c.text(64, 76, 300, 14, 'СПИСОК', font=t['mono'], size_max=9.2, size_min=9,
           color=t['accent_text'], pitch=1.15)
    c.text(64, 100, 300, 190, content['title'], font=t['display'], size_max=30, size_min=18,
           color=t['ink'], pitch=1.18)
    c.rect(390, 64, 1.5, 400, t['line'])
    top = 84
    if content.get('lead'):
        c.text(420, 76, 476, 64, content['lead'], font=t['body'], size_max=14, size_min=10.5,
               color=t['muted'], pitch=1.42)
        top = 156
    items = content.get('bullets') or []
    n = len(items)
    if n:
        gap = 10
        row_h = (490 - top - (n - 1) * gap) / n
        fits = c.fit_group(items, 428, row_h - 4, family=t['body'], bold=False, size_max=14.5,
                           size_min=10.5, pitch=1.4)
        for i, (text, fit) in enumerate(zip(items, fits)):
            y = top + i * (row_h + gap)
            c.text(420, y + 2, 34, 18, f'{i + 1:02d}', font=t['mono'], bold=True, size_max=11,
                   size_min=10, color=t['accent_text'], pitch=1.15)
            c.text(468, y, 428, row_h, text, font=t['body'], size_max=fit[0], size_min=fit[0],
                   color=t['ink'], pitch=1.4)
            if i < n - 1:
                c.rect(420, y + row_h + gap / 2 - 0.3, 476, 0.8, t['line'])
    _cn_page(c, meta)


def cinema_split_photo(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.image(520, 0, 440, 540, data, mask='rect')
    c.rect(518, 0, 2, 540, t['accent'])
    c.text(64, 80, 392, 14, f'КАДР {meta["number"]}', font=t['mono'], size_max=9.2, size_min=9,
           color=t['accent_text'], pitch=1.15)
    c.text(64, 108, 396, 170, content['title'], font=t['display'], size_max=32, size_min=18,
           color=t['ink'], pitch=1.18)
    c.rect(64, 290, 48, 2, t['accent'])
    c.text(64, 310, 390, 176, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.45)
    _cn_page(c, meta, x=64, align='l')


def cinema_photo_bleed_left(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.image(0, 0, 440, 540, data, mask='rect')
    c.rect(438, 0, 2, 540, t['accent'])
    c.text(492, 80, 404, 14, f'КАДР {meta["number"]}', font=t['mono'], size_max=9.2, size_min=9,
           color=t['accent_text'], pitch=1.15)
    c.text(492, 108, 404, 170, content['title'], font=t['display'], size_max=32, size_min=18,
           color=t['ink'], pitch=1.18)
    c.rect(492, 290, 48, 2, t['accent'])
    c.text(492, 310, 400, 176, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.45)
    _cn_page(c, meta)


def cinema_photo_circle(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.ellipse(488, 72, 396, None, line=t['accent'], line_w=1.2)
    c.image(502, 86, 368, 368, data, mask='circle')
    c.text(64, 84, 384, 14, f'ЭПИЗОД {meta["number"]}', font=t['mono'], size_max=9.2, size_min=9,
           color=t['accent_text'], pitch=1.15)
    c.text(64, 112, 384, 168, content['title'], font=t['display'], size_max=32, size_min=18,
           color=t['ink'], pitch=1.18)
    c.rect(64, 294, 48, 2, t['accent'])
    c.text(64, 314, 384, 174, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.45)
    _cn_page(c, meta, x=64, align='l')


def cinema_photo_full(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.image(0, 0, 960, 540, data, mask='rect')
    c.rect(0, 0, 960, 540, '0B0B0F', alpha=0.42)
    c.rect(0, 300, 960, 240, '0B0B0F', alpha=0.62)
    c.rect(56, 46, 190, 26, '0B0B0F', alpha=0.55)
    c.text(64, 54, 170, 16, f'КАДР {meta["number"]}', font=t['mono'], size_max=9.5, size_min=9,
           color=t['accent_text'], pitch=1.15)
    c.rect(64, 320, 60, 2, t['accent'])
    c.text(64, 336, 740, 106, content['title'], font=t['display'], size_max=36, size_min=20,
           color=t['ink'], pitch=1.16)
    c.text(64, 448, 640, 42, content['subtitle'], font=t['body'], size_max=14.5, size_min=10.5,
           color='D9D2C5', pitch=1.4)
    _cn_page(c, meta, 'FFFFFF')


def cinema_cards(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(64, 44, 832, 64, content['title'], font=t['display'], size_max=30, size_min=17,
           color=t['ink'], pitch=1.16)
    c.rect(64, 130, 48, 3, t['accent'])
    c.rect(64, 132, 832, 1.5, t['line'])
    items = content['cards']
    n = len(items)
    top, gap = 148, 8
    row_h = (494 - top - (n - 1) * gap) / n
    title_fits = c.fit_group([i.get('title', '') for i in items], 250, 34, family=t['body'],
                             bold=True, size_max=16, size_min=11.5, pitch=1.25)
    text_fits = c.fit_group([i.get('text', '') for i in items], 468, row_h - 8, family=t['body'],
                            bold=False, size_max=13.5, size_min=10.5, pitch=1.42)
    for i, item in enumerate(items):
        y = top + i * (row_h + gap)
        d = 34
        cy = y + (row_h - d) / 2
        c.ellipse(64, cy, d, None, line=t['accent'], line_w=1.4)
        c.icon(item.get('icon') or base._CARD_ICONS[i % len(base._CARD_ICONS)], 64 + 9, cy + 9, 16,
               t['accent_text'], 1.6)
        c.text(112, y + row_h / 2 - 8, 34, 16, f'{i + 1:02d}', font=t['mono'], bold=True,
               size_max=10.5, size_min=9.5, color=t['accent_text'], pitch=1.15)
        if item.get('title'):
            fit = title_fits[i]
            c.text(154, y + 2, 250, row_h - 4, item['title'], font=t['body'], bold=True,
                   size_max=fit[0], size_min=fit[0], color=t['ink'], pitch=1.25, anchor='m')
        if item.get('text'):
            fit = text_fits[i]
            c.text(420, y + 2, 476, row_h - 4, item['text'], font=t['body'], size_max=fit[0],
                   size_min=fit[0], color=t['muted'], pitch=1.42, anchor='m')
        if i < n - 1:
            c.rect(64, y + row_h + gap / 2 - 0.4, 832, 0.8, t['line'])
    _cn_page(c, meta)


def cinema_stats(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(64, 46, 832, 64, content['title'], font=t['display'], size_max=30, size_min=17,
           color=t['ink'], pitch=1.16)
    c.rect(64, 114, 48, 3, t['accent'])
    c.rect(64, 116, 832, 1.5, t['line'])
    items = content['metrics']
    n = len(items)
    rows = (n + 1) // 2
    gap_x, gap_y = 32, 18
    cw = (832 - gap_x) / 2
    top, bottom = 142, 494
    row_h = (bottom - top - (rows - 1) * gap_y) / rows
    for i, item in enumerate(items):
        x = 64 + (i % 2) * (cw + gap_x)
        y = top + (i // 2) * (row_h + gap_y)
        c.rect(x, y + 6, 2, row_h - 12, t['accent'])
        value_h = row_h * 0.56
        c.text(x + 22, y + 2, cw - 34, value_h, item['value'], font=t['display'], size_max=54,
               size_min=28, color=t['accent_text'], pitch=1.05)
        c.text(x + 22, y + value_h + 4, cw - 34, row_h - value_h - 10, item['label'],
               font=t['body'], size_max=13.5, size_min=10.5, color=t['muted'], pitch=1.4)
    _cn_page(c, meta)


def cinema_steps(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(64, 48, 832, 60, content['title'], font=t['display'], size_max=30, size_min=17,
           color=t['ink'], pitch=1.16)
    items = content['steps']
    n = len(items)
    gap = 28
    cw = (832 - (n - 1) * gap) / n
    c.rect(64, 174, 832, 1.0, t['line'])
    title_fits = c.fit_group([i.get('title', '') for i in items], cw - 6, 48, family=t['body'],
                             bold=True, size_max=16, size_min=11.5, pitch=1.25)
    text_fits = c.fit_group([i.get('text', '') for i in items], cw - 6, 150, family=t['body'],
                            bold=False, size_max=12.8, size_min=10.5, pitch=1.42)
    for i, item in enumerate(items):
        x = 64 + i * (cw + gap)
        c.ellipse(x, 167, 14, t['accent'])
        c.text(x, 192, cw - 6, 34, f'{i + 1:02d}', font=t['display'], size_max=24, size_min=16,
               color=t['accent_text'], pitch=1.05)
        if item.get('title'):
            c.text(x, 234, cw - 6, 48, item['title'], font=t['body'], bold=True,
                   size_max=title_fits[i][0], size_min=title_fits[i][0], color=t['ink'], pitch=1.25)
        if item.get('text'):
            c.text(x, 288, cw - 6, 150, item['text'], font=t['body'], size_max=text_fits[i][0],
                   size_min=text_fits[i][0], color=t['muted'], pitch=1.42)
    _cn_page(c, meta)


def cinema_compare(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(64, 44, 832, 58, content['title'], font=t['display'], size_max=28, size_min=17,
           color=t['ink'], pitch=1.16)
    left, right = content['left'], content['right']
    panels = ((left, 116, t['accent'], t['accent_text']), (right, 300, t['accent2'], t['ink']))
    for panel, y, bar_color, title_color in panels:
        c.rect(64, y, 832, 170, t['surface'], radius=8)
        c.rect(64, y, 6, 170, bar_color)
        c.text(86, y + 16, 190, 70, panel['title'], font=t['body'], bold=True, size_max=19,
               size_min=13, color=title_color, pitch=1.2)
        items = panel['items']
        n = len(items)
        gap = 8
        row_h = (170 - 32 - (n - 1) * gap) / n
        fits = c.fit_group(items, 580, row_h - 2, family=t['body'], bold=False, size_max=13.5,
                           size_min=10.5, pitch=1.38)
        for j, (text, fit) in enumerate(zip(items, fits)):
            yy = y + 16 + j * (row_h + gap)
            c.rect(294, yy + 5, 6, 6, bar_color)
            c.text(310, yy, 560, row_h, text, font=t['body'], size_max=fit[0], size_min=fit[0],
                   color=t['ink'], pitch=1.38)
    _cn_page(c, meta)


def cinema_quote(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(422, 44, 116, 92, '“', font=t['display'], size_max=100, size_min=70,
           color=t['accent_text'], pitch=1.0, align='c')
    c.text(180, 144, 600, 14, content['title'].upper(), font=t['mono'], size_max=9.5, size_min=9,
           color=t['accent_text'], pitch=1.15, align='c')
    c.text(120, 172, 720, 186, content['text'], font=t['display'], size_max=30, size_min=18,
           color=t['ink'], pitch=1.3, align='c')
    c.rect(450, 374, 60, 2, t['accent'])
    if content.get('source'):
        c.text(200, 392, 560, 40, content['source'], font=t['body'], size_max=14, size_min=10.5,
               color=t['muted'], pitch=1.35, align='c')
    _cn_page(c, meta)


# ================================================================ СВИСС (swiss)
def _sw_page(c, meta, color=None):
    t = c.theme
    c.text(812, 508, 100, 14, f'{meta["number"]} / {meta["total"]}', font=t['mono'], size_max=9.5,
           size_min=9, color=color or t['ink'], pitch=1.1, align='r')


def swiss_cover(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.rect(48, 36, 864, 3, t['ink'])
    c.text(48, 50, 520, 14, (meta.get('subject') or 'Презентация').upper(), font=t['mono'],
           size_max=9.5, size_min=9, color=t['ink'], pitch=1.1)
    c.text(612, 50, 300, 14, 'ПРЕЗЕНТАЦИЯ', font=t['mono'], size_max=9.5, size_min=9,
           color=t['muted'], pitch=1.1, align='r')
    c.rect(868, 92, 44, 44, t['accent'])
    c.text(48, 88, 760, 150, content['title'], font=t['display'], bold=True, size_max=46,
           size_min=24, color=t['ink'], pitch=1.06)
    c.text(48, 244, 600, 60, content['subtitle'], font=t['body'], size_max=15, size_min=10.5,
           color=t['muted'], pitch=1.42)
    c.image(48, 318, 864, 178, data, mask='rect')
    _sw_page(c, meta)


def swiss_closing(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.rect(48, 36, 864, 3, t['ink'])
    c.text(48, 60, 760, 110, content['title'], font=t['display'], bold=True, size_max=44,
           size_min=22, color=t['ink'], pitch=1.06)
    if content.get('subtitle'):
        c.text(48, 178, 620, 54, content['subtitle'], font=t['body'], size_max=15, size_min=10.5,
               color=t['muted'], pitch=1.42)
    items = content.get('bullets') or []
    n = len(items)
    if n:
        top, gap = 250, 8
        row_h = (494 - top - (n - 1) * gap) / n
        fits = c.fit_group(items, 800, row_h - 4, family=t['body'], bold=False, size_max=14.5,
                           size_min=10.5, pitch=1.38)
        for i, (text, fit) in enumerate(zip(items, fits)):
            y = top + i * (row_h + gap)
            c.text(48, y + 2, 48, 16, f'{i + 1:02d}', font=t['mono'], bold=True, size_max=11,
                   size_min=10, color=t['accent_text'], pitch=1.15)
            c.text(112, y, 800, row_h, text, font=t['body'], size_max=fit[0], size_min=fit[0],
                   color=t['ink'], pitch=1.38)
            if i < n - 1:
                c.rect(48, y + row_h + gap / 2 - 0.4, 864, 0.8, t['line'])
    _sw_page(c, meta)


def swiss_section(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.rect(0, 0, 340, 540, t['accent'])
    c.text(40, 140, 260, 190, f'{meta["index"] + 1:02d}', font=t['display'], bold=True,
           size_max=140, size_min=80, color='FFFFFF', pitch=1.0)
    c.rect(420, 132, 60, 4, t['accent'])
    c.text(420, 152, 460, 14, 'РАЗДЕЛ', font=t['mono'], size_max=9.5, size_min=9,
           color=t['accent_text'], pitch=1.1)
    c.text(420, 178, 470, 170, content['title'], font=t['display'], bold=True, size_max=34,
           size_min=19, color=t['ink'], pitch=1.1)
    c.rect(420, 360, 492, 2, t['ink'])
    c.text(420, 376, 460, 90, content['subtitle'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.42)
    _sw_page(c, meta)


def swiss_statement(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(48, 44, 400, 14, f'ТЕЗИС {meta["number"]}', font=t['mono'], size_max=9.5, size_min=9,
           color=t['accent_text'], pitch=1.1)
    c.text(48, 72, 864, 170, content['title'], font=t['display'], bold=True, size_max=40,
           size_min=22, color=t['ink'], pitch=1.1)
    c.rect(48, 256, 864, 3, t['ink'])
    c.text(48, 280, 700, 180, content['text'], font=t['body'], size_max=16, size_min=11,
           color=t['muted'], pitch=1.45)
    c.rect(800, 296, 112, 112, t['accent'])
    c.text(800, 296, 112, 112, meta['number'], font=t['display'], bold=True, size_max=40,
           size_min=24, color='FFFFFF', pitch=1.0, align='c', anchor='m')
    _sw_page(c, meta)


def swiss_bullets(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(48, 44, 864, 64, content['title'], font=t['display'], bold=True, size_max=32,
           size_min=18, color=t['ink'], pitch=1.08)
    top = 92
    if content.get('lead'):
        c.text(48, 112, 760, 40, content['lead'], font=t['body'], size_max=14.5, size_min=10.5,
               color=t['muted'], pitch=1.38)
        top = 164
    items = content.get('bullets') or []
    n = len(items)
    if n:
        gap = 6
        row_h = (494 - top - (n - 1) * gap) / n
        fits = c.fit_group(items, 760, row_h - 4, family=t['body'], bold=False, size_max=14.5,
                           size_min=10.5, pitch=1.38)
        for i, (text, fit) in enumerate(zip(items, fits)):
            y = top + i * (row_h + gap)
            c.text(48, y + 2, 70, 34, f'{i + 1:02d}', font=t['display'], bold=True, size_max=26,
                   size_min=16, color=t['accent_text'], pitch=1.05)
            c.text(130, y + 2, 782, row_h - 4, text, font=t['body'], size_max=fit[0],
                   size_min=fit[0], color=t['ink'], pitch=1.38, anchor='m')
            if i < n - 1:
                c.rect(48, y + row_h + gap / 2 - 0.5, 864, 1.0, t['line'])
    _sw_page(c, meta)


def swiss_split_photo(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.image(0, 0, 960, 300, data, mask='rect')
    c.rect(0, 300, 960, 4, t['accent'])
    c.rect(48, 328, 48, 3, t['ink'])
    c.text(48, 344, 430, 130, content['title'], font=t['display'], bold=True, size_max=32,
           size_min=19, color=t['ink'], pitch=1.08)
    c.rect(500, 344, 2, 130, t['ink'])
    c.text(528, 344, 384, 156, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.45)
    _sw_page(c, meta)


def swiss_photo_bleed_left(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.image(0, 260, 960, 280, data, mask='rect')
    c.rect(0, 256, 960, 4, t['accent'])
    c.text(48, 48, 520, 120, content['title'], font=t['display'], bold=True, size_max=32,
           size_min=19, color=t['ink'], pitch=1.08)
    c.text(600, 50, 312, 186, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.45)
    c.text(812, 24, 100, 14, f'{meta["number"]} / {meta["total"]}', font=t['mono'], size_max=9.5,
           size_min=9, color=t['muted'], pitch=1.1, align='r')


def swiss_photo_circle(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.image(48, 56, 864, 300, data, mask='roundrect', radius=150)
    c.text(48, 382, 420, 62, content['title'], font=t['display'], bold=True, size_max=26,
           size_min=16, color=t['ink'], pitch=1.08)
    c.text(500, 384, 412, 108, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.42)
    _sw_page(c, meta)


def swiss_photo_full(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.image(0, 0, 960, 300, data, mask='rect')
    c.rect(0, 300, 960, 240, t['bg'])
    c.rect(48, 300, 96, 4, t['accent'])
    c.text(48, 324, 864, 104, content['title'], font=t['display'], bold=True, size_max=36,
           size_min=20, color=t['ink'], pitch=1.08)
    c.text(48, 436, 720, 52, content['subtitle'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.4)
    _sw_page(c, meta)


def swiss_cards(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(48, 42, 864, 62, content['title'], font=t['display'], bold=True, size_max=30,
           size_min=18, color=t['ink'], pitch=1.08)
    c.rect(48, 110, 864, 3, t['ink'])
    items = content['cards']
    cells = card_cells(len(items), 48, 130, 864, 366, 18)
    for i, (item, (x, y, cw, row_h)) in enumerate(zip(items, cells)):
        c.rect(x, y, cw, row_h, t['surface'])
        c.rect(x, y, cw, 4, t['accent'])
        c.icon(item.get('icon') or base._CARD_ICONS[i % len(base._CARD_ICONS)], x + 22, y + 20, 22,
               t['ink'], 1.6)
        c.text(x + cw - 70, y + 22, 48, 16, f'{i + 1:02d}', font=t['mono'], bold=True,
               size_max=10.5, size_min=9.5, color=t['accent_text'], pitch=1.15, align='r')
        if item.get('title'):
            fit = c.fit_group([item['title']], cw - 44, 44, family=t['body'], bold=True,
                              size_max=18, size_min=12, pitch=1.22)[0]
            c.text(x + 22, y + 54, cw - 44, 44, item['title'], font=t['body'], bold=True,
                   size_max=fit[0], size_min=fit[0], color=t['ink'], pitch=1.22)
        if item.get('text'):
            fit = c.fit_group([item['text']], cw - 44, row_h - 114, family=t['body'], bold=False,
                              size_max=13, size_min=10.5, pitch=1.42)[0]
            c.text(x + 22, y + 102, cw - 44, row_h - 114, item['text'], font=t['body'],
                   size_max=fit[0], size_min=fit[0], color=t['muted'], pitch=1.42)
    _sw_page(c, meta)



def swiss_stats(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(48, 44, 864, 60, content['title'], font=t['display'], bold=True, size_max=30,
           size_min=18, color=t['ink'], pitch=1.08)
    c.rect(48, 112, 864, 3, t['ink'])
    items = content['metrics']
    n = len(items)
    top, bottom, gap = 138, 496, 6
    row_h = (bottom - top - (n - 1) * gap) / n
    label_fits = c.fit_group([m['label'] for m in items], 420, row_h - 16, family=t['body'],
                             bold=False, size_max=15, size_min=11, pitch=1.38)
    value_fits = c.fit_group([m['value'] for m in items], 360, row_h - 6, family=t['display'],
                             bold=True, size_max=56, size_min=26, pitch=1.05)
    for i, item in enumerate(items):
        y = top + i * (row_h + gap)
        c.text(48, y + 6, 420, row_h - 12, item['label'], font=t['body'], size_max=label_fits[i][0],
               size_min=label_fits[i][0], color=t['ink'], pitch=1.38, anchor='m')
        c.text(540, y + 2, 372, row_h - 4, item['value'], font=t['display'], bold=True,
               size_max=value_fits[i][0], size_min=value_fits[i][0], color=t['accent_text'],
               pitch=1.05, align='r', anchor='m')
        if i < n - 1:
            c.rect(48, y + row_h + gap / 2 - 0.5, 864, 1.0, t['line'])
    _sw_page(c, meta)


def swiss_steps(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(48, 44, 864, 60, content['title'], font=t['display'], bold=True, size_max=30,
           size_min=18, color=t['ink'], pitch=1.08)
    c.rect(48, 110, 864, 3, t['ink'])
    items = content['steps']
    n = len(items)
    gap = 20
    cw = (864 - (n - 1) * gap) / n
    title_fits = c.fit_group([i.get('title', '') for i in items], cw - 4, 44, family=t['body'],
                             bold=True, size_max=16, size_min=11.5, pitch=1.25)
    text_fits = c.fit_group([i.get('text', '') for i in items], cw - 4, 210, family=t['body'],
                            bold=False, size_max=13, size_min=10.5, pitch=1.42)
    for i, item in enumerate(items):
        x = 48 + i * (cw + gap)
        if i:
            c.rect(x - gap / 2 - 0.5, 138, 1.0, 340, t['line'])
        c.text(x, 140, cw, 56, f'{i + 1:02d}', font=t['display'], bold=True, size_max=44,
               size_min=26, color=t['accent_text'], pitch=1.05)
        if item.get('title'):
            c.text(x, 200, cw, 44, item['title'], font=t['body'], bold=True,
                   size_max=title_fits[i][0], size_min=title_fits[i][0], color=t['ink'], pitch=1.25)
        if item.get('text'):
            c.text(x, 250, cw, 210, item['text'], font=t['body'], size_max=text_fits[i][0],
                   size_min=text_fits[i][0], color=t['muted'], pitch=1.42)
    _sw_page(c, meta)


def swiss_compare(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(48, 44, 864, 60, content['title'], font=t['display'], bold=True, size_max=28,
           size_min=17, color=t['ink'], pitch=1.08)
    left, right = content['left'], content['right']
    py, ph, pw = 120, 376, 420
    configs = ((48, left, t['ink'], 'F2F2EE', t['accent']),
               (492, right, t['surface'], t['ink'], t['accent']))
    max_rows = max(len(left['items']), len(right['items']))
    gap = 10
    row_h = (ph - 106 - (max_rows - 1) * gap) / max_rows
    item_fits = c.fit_group(left['items'] + right['items'], pw - 70, row_h - 2, family=t['body'],
                            bold=False, size_max=14.5, size_min=10.5, pitch=1.4)
    for panel_index, (x, panel, fill, fg, dot) in enumerate(configs):
        c.rect(x, py, pw, ph, fill)
        c.text(x + 24, py + 22, pw - 48, 40, panel['title'], font=t['display'], bold=True,
               size_max=24, size_min=15, color=fg, pitch=1.08)
        c.rect(x + 24, py + 68, 40, 4, dot)
        offset = 0 if panel_index == 0 else len(left['items'])
        for j, text in enumerate(panel['items']):
            yy = py + 86 + j * (row_h + gap)
            c.rect(x + 26, yy + 7, 6, 6, dot)
            c.text(x + 46, yy, pw - 74, row_h, text, font=t['body'], size_max=item_fits[offset + j][0],
                   size_min=item_fits[offset + j][0], color=fg, pitch=1.4)
    _sw_page(c, meta)


def swiss_quote(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(48, 44, 500, 14, content['title'].upper(), font=t['mono'], size_max=9.5, size_min=9,
           color=t['accent_text'], pitch=1.1)
    c.text(48, 72, 830, 230, content['text'], font=t['display'], bold=True, size_max=38,
           size_min=20, color=t['ink'], pitch=1.18)
    c.rect(48, 330, 864, 3, t['ink'])
    if content.get('source'):
        c.text(48, 350, 620, 40, content['source'], font=t['body'], size_max=14.5, size_min=10.5,
               color=t['muted'], pitch=1.35)
    c.rect(828, 342, 84, 84, t['accent'])
    c.text(828, 342, 84, 84, meta['number'], font=t['display'], bold=True, size_max=28,
           size_min=18, color='FFFFFF', pitch=1.0, align='c', anchor='m')
    _sw_page(c, meta)



def card_cells(count, x, y, width, height, gap):
    """Card grid positions: 2 cards share a row, 3 cards = two halves + one full-width."""
    if count <= 1:
        return [(x, y, width, height)]
    half = (width - gap) / 2
    if count == 2:
        return [(x, y, half, height), (x + half + gap, y, half, height)]
    if count == 4:
        hh = (height - gap) / 2
        return [(x, y, half, hh), (x + half + gap, y, half, hh),
                (x, y + hh + gap, half, hh), (x + half + gap, y + hh + gap, half, hh)]
    # Three cards (and any other count): two side-by-side on top, the rest full width.
    hh = (height - gap) / 2
    cells = [(x, y, half, hh), (x + half + gap, y, half, hh)]
    rest = count - 2
    rh = (hh - (rest - 1) * gap) / rest if rest else hh
    for index in range(rest):
        cells.append((x, y + hh + gap + index * (rh + gap), width, rh))
    return cells


# =================================================================== АТЛАС (atlas)
def _at_page(c, meta, color=None):
    t = c.theme
    c.text(812, 508, 100, 14, f'{meta["number"]} / {meta["total"]}', font=t['mono'], size_max=9.5,
           size_min=9, color=color or t['ink'], pitch=1.1, align='r')


def atlas_cover(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.ellipse(60, 60, 64, t['accent'], alpha=0.14)
    c.ellipse(836, 180, 48, t['accent2'], alpha=0.16)
    c.text(140, 42, 680, 14, (meta.get('subject') or 'Презентация').upper(), font=t['mono'],
           size_max=9.5, size_min=9, color=t['accent_text'], pitch=1.15, align='c')
    c.text(90, 68, 780, 150, content['title'], font=t['display'], bold=True, size_max=46,
           size_min=24, color=t['ink'], pitch=1.08, align='c')
    if content.get('subtitle'):
        c.text(180, 226, 600, 56, content['subtitle'], font=t['body'], size_max=15, size_min=10.5,
               color=t['muted'], pitch=1.42, align='c')
    c.rect(168, 312, 660, 190, t['accent2'], radius=95)
    c.image(150, 300, 660, 190, data, mask='roundrect', radius=95)
    _at_page(c, meta)


def atlas_closing(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.ellipse(456, 46, 48, t['accent'])
    c.text(140, 112, 680, 92, content['title'], font=t['display'], bold=True, size_max=38,
           size_min=22, color=t['ink'], pitch=1.1, align='c')
    if content.get('subtitle'):
        c.text(200, 212, 560, 50, content['subtitle'], font=t['body'], size_max=15, size_min=10.5,
               color=t['muted'], pitch=1.42, align='c')
    items = content.get('bullets') or []
    n = len(items)
    if n:
        gap = 20 if n <= 3 else 12
        cw = (832 - (n - 1) * gap) / n
        top = 286
        fits = c.fit_group(items, cw - 16, 148, family=t['body'], bold=False, size_max=13.2,
                           size_min=10.5, pitch=1.42)
        for i, (text, fit) in enumerate(zip(items, fits)):
            x = 64 + i * (cw + gap)
            c.ellipse(x + cw / 2 - 22, top, 44, t['accent'])
            c.text(x + cw / 2 - 22, top, 44, 44, f'{i + 1}', font=t['display'], bold=True,
                   size_max=18, size_min=13, color='F7F3E9', pitch=1.0, align='c', anchor='m')
            c.text(x, top + 58, cw, 148, text, font=t['body'], size_max=fit[0], size_min=fit[0],
                   color=t['ink'], pitch=1.42, align='c')
    _at_page(c, meta)


def atlas_section(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.ellipse(56, 136, 264, t['accent'])
    c.text(56, 136, 264, 264, f'{meta["index"] + 1:02d}', font=t['display'], bold=True,
           size_max=130, size_min=60, color='F7F3E9', pitch=1.0, align='c', anchor='m')
    c.text(380, 142, 480, 14, 'РАЗДЕЛ', font=t['mono'], size_max=9.5, size_min=9,
           color=t['accent_text'], pitch=1.15)
    c.text(380, 170, 500, 140, content['title'], font=t['display'], bold=True, size_max=36,
           size_min=20, color=t['ink'], pitch=1.12)
    c.rect(380, 326, 80, 4, t['accent2'])
    if content.get('subtitle'):
        c.text(380, 346, 480, 110, content['subtitle'], font=t['body'], size_max=14.5,
               size_min=10.5, color=t['muted'], pitch=1.42)
    _at_page(c, meta)


def atlas_statement(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.ellipse(462, 48, 36, t['accent'])
    c.text(110, 104, 740, 180, content['title'], font=t['display'], bold=True, size_max=42,
           size_min=22, color=t['ink'], pitch=1.12, align='c')
    c.rect(450, 298, 60, 4, t['accent2'])
    c.text(160, 320, 640, 130, content['text'], font=t['body'], size_max=15, size_min=10.5,
           color=t['muted'], pitch=1.45, align='c')
    _at_page(c, meta)


def atlas_bullets(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(64, 44, 700, 60, content['title'], font=t['display'], bold=True, size_max=30,
           size_min=18, color=t['ink'], pitch=1.1)
    top = 120
    if content.get('lead'):
        c.text(64, 108, 760, 44, content['lead'], font=t['body'], size_max=14.5, size_min=10.5,
               color=t['muted'], pitch=1.4)
        top = 166
    items = content.get('bullets') or []
    n = len(items)
    if n:
        gap = 10
        row_h = (494 - top - (n - 1) * gap) / n
        fits = c.fit_group(items, 700, row_h - 20, family=t['body'], bold=False, size_max=14.5,
                           size_min=10.5, pitch=1.4)
        for i, (text, fit) in enumerate(zip(items, fits)):
            y = top + i * (row_h + gap)
            c.rect(64, y, 832, row_h, t['surface'], radius=26)
            d = 44
            cy = y + (row_h - d) / 2
            c.ellipse(84, cy, d, t['accent'] if i % 2 == 0 else t['accent2'])
            c.text(84, cy, d, d, f'{i + 1}', font=t['display'], bold=True, size_max=18,
                   size_min=13, color='F7F3E9', pitch=1.0, align='c', anchor='m')
            c.text(146, y + 4, 724, row_h - 8, text, font=t['body'], size_max=fit[0],
                   size_min=fit[0], color=t['ink'], pitch=1.4, anchor='m')
    _at_page(c, meta)


def atlas_split_photo(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.ellipse(624, 36, 56, t['accent2'], alpha=0.92)
    c.image(576, 60, 320, 420, data, mask='roundrect', radius=160)
    c.text(64, 76, 452, 14, f'СЛАЙД {meta["number"]}', font=t['mono'], size_max=9.2, size_min=9,
           color=t['accent_text'], pitch=1.15)
    c.text(64, 104, 452, 150, content['title'], font=t['display'], bold=True, size_max=34,
           size_min=19, color=t['ink'], pitch=1.12)
    c.rect(64, 272, 64, 4, t['accent2'])
    c.text(64, 294, 448, 186, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.45)
    _at_page(c, meta)


def atlas_photo_bleed_left(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.ellipse(320, 420, 56, t['accent'], alpha=0.92)
    c.image(64, 60, 320, 420, data, mask='roundrect', radius=160)
    c.text(448, 76, 448, 14, f'СЛАЙД {meta["number"]}', font=t['mono'], size_max=9.2, size_min=9,
           color=t['accent_text'], pitch=1.15)
    c.text(448, 104, 448, 150, content['title'], font=t['display'], bold=True, size_max=34,
           size_min=19, color=t['ink'], pitch=1.12)
    c.rect(448, 272, 64, 4, t['accent2'])
    c.text(448, 294, 448, 186, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.45)
    _at_page(c, meta)


def atlas_photo_circle(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.ellipse(48, 92, 356, None, line=t['accent'], line_w=1.4)
    c.image(64, 108, 324, 324, data, mask='circle')
    c.text(472, 98, 424, 14, f'СЛАЙД {meta["number"]}', font=t['mono'], size_max=9.2, size_min=9,
           color=t['accent_text'], pitch=1.15)
    c.text(472, 126, 424, 136, content['title'], font=t['display'], bold=True, size_max=32,
           size_min=19, color=t['ink'], pitch=1.12)
    c.rect(472, 276, 64, 4, t['accent2'])
    c.text(472, 298, 424, 182, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.45)
    _at_page(c, meta)


def atlas_photo_full(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.image(0, 0, 960, 310, data, mask='rect')
    c.rect(0, 310, 960, 230, t['bg'])
    c.rect(480, 310, 56, 4, t['accent2'])
    c.text(140, 334, 680, 84, content['title'], font=t['display'], bold=True, size_max=32,
           size_min=19, color=t['ink'], pitch=1.12, align='c')
    if content.get('subtitle'):
        c.text(220, 426, 520, 50, content['subtitle'], font=t['body'], size_max=14.5,
               size_min=10.5, color=t['muted'], pitch=1.42, align='c')
    _at_page(c, meta)


def atlas_cards(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(64, 40, 620, 52, content['title'], font=t['display'], bold=True, size_max=28,
           size_min=17, color=t['ink'], pitch=1.1)
    c.rect(64, 100, 64, 4, t['accent2'])
    items = content['cards']
    cells = card_cells(len(items), 64, 122, 832, 374, 18)
    for i, (item, (x, y, cw, row_h)) in enumerate(zip(items, cells)):
        c.rect(x, y, cw, row_h, t['surface'], radius=20)
        c.ellipse(x + 20, y + 20, 44, t['accent'] if i % 2 == 0 else t['accent2'])
        c.icon(item.get('icon') or base._CARD_ICONS[i % len(base._CARD_ICONS)], x + 31, y + 31, 22,
               'F7F3E9', 1.7)
        c.text(x + cw - 70, y + 26, 48, 16, f'{i + 1:02d}', font=t['mono'], bold=True,
               size_max=10.5, size_min=9.5, color=t['accent_text'], pitch=1.15, align='r')
        if item.get('title'):
            fit = c.fit_group([item['title']], cw - 40, 40, family=t['display'], bold=True,
                              size_max=20, size_min=13, pitch=1.12)[0]
            c.text(x + 20, y + 72, cw - 40, 40, item['title'], font=t['display'], bold=True,
                   size_max=fit[0], size_min=fit[0], color=t['ink'], pitch=1.12)
        if item.get('text'):
            fit = c.fit_group([item['text']], cw - 40, row_h - 128, family=t['body'], bold=False,
                              size_max=12.8, size_min=10.5, pitch=1.42)[0]
            c.text(x + 20, y + 114, cw - 40, row_h - 128, item['text'], font=t['body'],
                   size_max=fit[0], size_min=fit[0], color=t['muted'], pitch=1.42)
    _at_page(c, meta)



def atlas_stats(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(64, 40, 700, 56, content['title'], font=t['display'], bold=True, size_max=28,
           size_min=17, color=t['ink'], pitch=1.1)
    c.rect(64, 104, 64, 4, t['accent2'])
    items = content['metrics']
    n = len(items)
    gap = 24
    cw = (832 - (n - 1) * gap) / n
    top = 150
    value_fits = c.fit_group([m['value'] for m in items], cw - 16, 84, family=t['display'],
                             bold=True, size_max=54, size_min=26, pitch=1.05)
    label_fits = c.fit_group([m['label'] for m in items], cw - 16, 140, family=t['body'],
                             bold=False, size_max=13.5, size_min=10.5, pitch=1.42)
    for i, item in enumerate(items):
        x = 64 + i * (cw + gap)
        c.ellipse(x + cw / 2 - 5, top, 10, t['accent'] if i % 2 == 0 else t['accent2'])
        c.text(x, top + 24, cw, 84, item['value'], font=t['display'], bold=True,
               size_max=value_fits[i][0], size_min=value_fits[i][0], color=t['accent_text'],
               pitch=1.05, align='c')
        c.text(x, top + 118, cw, 140, item['label'], font=t['body'], size_max=label_fits[i][0],
               size_min=label_fits[i][0], color=t['muted'], pitch=1.42, align='c')
    _at_page(c, meta)


def atlas_steps(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(64, 40, 700, 56, content['title'], font=t['display'], bold=True, size_max=28,
           size_min=17, color=t['ink'], pitch=1.1)
    c.rect(64, 104, 64, 4, t['accent2'])
    items = content['steps']
    n = len(items)
    gap = 16
    cw = (832 - (n - 1) * gap) / n
    top, ph = 132, 362
    title_fits = c.fit_group([i.get('title', '') for i in items], cw - 36, 44, family=t['body'],
                             bold=True, size_max=15.5, size_min=11, pitch=1.25)
    text_fits = c.fit_group([i.get('text', '') for i in items], cw - 36, 226, family=t['body'],
                            bold=False, size_max=12.8, size_min=10.5, pitch=1.42)
    for i, item in enumerate(items):
        x = 64 + i * (cw + gap)
        c.rect(x, top, cw, ph, t['surface'], radius=22)
        c.text(x + 18, top + 18, cw - 36, 44, f'{i + 1:02d}', font=t['display'], bold=True,
               size_max=34, size_min=20, color=t['accent_text'], pitch=1.05)
        if item.get('title'):
            c.text(x + 18, top + 68, cw - 36, 44, item['title'], font=t['body'], bold=True,
                   size_max=title_fits[i][0], size_min=title_fits[i][0], color=t['ink'], pitch=1.25)
        if item.get('text'):
            c.text(x + 18, top + 116, cw - 36, 226, item['text'], font=t['body'],
                   size_max=text_fits[i][0], size_min=text_fits[i][0], color=t['muted'], pitch=1.42)
    _at_page(c, meta)


def atlas_compare(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(64, 40, 832, 56, content['title'], font=t['display'], bold=True, size_max=28,
           size_min=17, color=t['ink'], pitch=1.1)
    c.rect(64, 102, 64, 4, t['accent2'])
    left, right = content['left'], content['right']
    py, ph, pw = 122, 372, 404
    configs = ((64, left, t['accent'], 'F7F3E9', t['accent2']),
               (492, right, t['surface'], t['ink'], t['accent']))
    max_rows = max(len(left['items']), len(right['items']))
    gap = 8
    row_h = (ph - 84 - 20 - (max_rows - 1) * gap) / max_rows
    item_fits = c.fit_group(left['items'] + right['items'], pw - 76, row_h - 2, family=t['body'],
                            bold=False, size_max=14, size_min=10.5, pitch=1.42)
    for panel_index, (x, panel, fill, fg, dot) in enumerate(configs):
        c.rect(x, py, pw, ph, fill, radius=22)
        c.text(x + 24, py + 20, pw - 48, 40, panel['title'], font=t['display'], bold=True,
               size_max=22, size_min=14, color=fg, pitch=1.12)
        c.rect(x + 24, py + 66, 44, 4, dot)
        offset = 0 if panel_index == 0 else len(left['items'])
        for j, text in enumerate(panel['items']):
            yy = py + 84 + j * (row_h + gap)
            c.ellipse(x + 24, yy + 7, 6, dot)
            c.text(x + 44, yy, pw - 68, row_h, text, font=t['body'], size_max=item_fits[offset + j][0],
                   size_min=item_fits[offset + j][0], color=fg, pitch=1.42)
    _at_page(c, meta)


def atlas_quote(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(64, 44, 832, 14, content['title'].upper(), font=t['mono'], size_max=9.5, size_min=9,
           color=t['accent_text'], pitch=1.15, align='c')
    c.text(100, 78, 760, 230, content['text'], font=t['display'], bold=True, size_max=34,
           size_min=19, color=t['ink'], pitch=1.22, align='c')
    c.rect(450, 330, 60, 4, t['accent2'])
    if content.get('source'):
        c.text(180, 350, 600, 40, content['source'], font=t['body'], size_max=14.5, size_min=10.5,
               color=t['accent_text'], pitch=1.4, align='c')
    _at_page(c, meta)


# ---------------------------------------------------------------------- registries
RENDERERS = {
    'cinema': {
        'cover': cinema_cover, 'closing': cinema_closing, 'section': cinema_section,
        'statement': cinema_statement, 'bullets': cinema_bullets, 'split_photo': cinema_split_photo,
        'photo_bleed_left': cinema_photo_bleed_left, 'photo_circle': cinema_photo_circle,
        'photo_full': cinema_photo_full, 'cards': cinema_cards, 'stats': cinema_stats,
        'steps': cinema_steps, 'quote': cinema_quote, 'compare': cinema_compare,
    },
    'swiss': {
        'cover': swiss_cover, 'closing': swiss_closing, 'section': swiss_section,
        'statement': swiss_statement, 'bullets': swiss_bullets, 'split_photo': swiss_split_photo,
        'photo_bleed_left': swiss_photo_bleed_left, 'photo_circle': swiss_photo_circle,
        'photo_full': swiss_photo_full, 'cards': swiss_cards, 'stats': swiss_stats,
        'steps': swiss_steps, 'quote': swiss_quote, 'compare': swiss_compare,
    },
    'atlas': {
        'cover': atlas_cover, 'closing': atlas_closing, 'section': atlas_section,
        'statement': atlas_statement, 'bullets': atlas_bullets, 'split_photo': atlas_split_photo,
        'photo_bleed_left': atlas_photo_bleed_left, 'photo_circle': atlas_photo_circle,
        'photo_full': atlas_photo_full, 'cards': atlas_cards, 'stats': atlas_stats,
        'steps': atlas_steps, 'quote': atlas_quote, 'compare': atlas_compare,
    },
}

WIDE = ('1536x864', '16:9')
TALL = ('1024x1368', '3:4')
SQUARE = ('1024x1024', '1:1')
IMAGE_SPECS = {}
for _variant in ('cinema', 'swiss', 'atlas'):
    IMAGE_SPECS[(_variant, 'cover')] = WIDE + ('широкий горизонтальный кадр 16:9 во всю ширину слайда',)
    IMAGE_SPECS[(_variant, 'split_photo')] = WIDE + ('широкий горизонтальный кадр 16:9 во всю ширину верхней части',)
    IMAGE_SPECS[(_variant, 'photo_bleed_left')] = WIDE + ('широкий горизонтальный кадр 16:9 во всю ширину',)
    IMAGE_SPECS[(_variant, 'photo_circle')] = WIDE + ('широкий горизонтальный кадр 16:9 в фигурной рамке',)
    IMAGE_SPECS[(_variant, 'photo_full')] = WIDE + ('панорамный горизонтальный кадр 16:9 во всю ширину',)
# cinema: vertical 4:5 side panels, full-bleed 16:9 cover/full
IMAGE_SPECS[('cinema', 'split_photo')] = TALL + ('вертикальный кадр 3:4 во всю высоту справа от текста',)
IMAGE_SPECS[('cinema', 'photo_bleed_left')] = TALL + ('вертикальный кадр 3:4 во всю высоту слева от текста',)
IMAGE_SPECS[('cinema', 'photo_circle')] = SQUARE + ('квадратный кадр 1:1 в круглой рамке',)
# atlas: vertical 3:4 pill and circle
ATLAS_TALL = ('1024x1368', '3:4')
IMAGE_SPECS[('atlas', 'split_photo')] = ATLAS_TALL + ('вертикальный кадр 3:4 в вытянутой капсуле справа',)
IMAGE_SPECS[('atlas', 'photo_bleed_left')] = ATLAS_TALL + ('вертикальный кадр 3:4 в вытянутой капсуле слева',)
IMAGE_SPECS[('atlas', 'photo_circle')] = SQUARE + ('квадратный кадр 1:1 в круглой рамке',)
# swiss: 16:9 photо band, pill and full-width panel
IMAGE_SPECS[('swiss', 'photo_circle')] = WIDE + ('широкий кадр 16:9 в форме вытянутой капсулы во всю ширину',)
