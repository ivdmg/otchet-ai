"""Redesigned «Чертёж» (blueprint) layouts and targeted layout overrides
for «Свисс», «Атлас», «Газета», «Афиша» and «Кино» (no big numerals, new section
with a photo, card/image fixes)."""
from __future__ import annotations
from . import native_presentations as base
from . import deck_variants_modern as modern


def _bp_page(c, meta, color=None, *, x=792, align='r'):
    t = c.theme
    c.text(x, 508, 108, 14, f'{meta["number"]} / {meta["total"]}', font=t['mono'], size_max=9.2,
           size_min=9, color=color or t['ink'], pitch=1.1, align=align)


def _bp_panel(c, x, y, w, h, *, edge='right'):
    t = c.theme
    c.rect(x, y, w, h, '111111')
    if edge == 'right':
        c.rect(x + w - 2.0, y, 2.0, h, t['accent'])
        for yy in range(int(y) + 40, int(y + h) - 30, 72):
            c.rect(x + w - 11, yy, 11, 1.0, t['accent'], alpha=0.6)
    else:
        c.rect(x, y, 2.0, h, t['accent'])
        for yy in range(int(y) + 40, int(y + h) - 30, 72):
            c.rect(x, yy, 11, 1.0, t['accent'], alpha=0.6)


def _bp_marks(c, x, y, w, h, color, *, size=14, thickness=1.6):
    for (cx, cy, dx, dy) in ((x, y, 1, 1), (x + w, y, -1, 1), (x, y + h, 1, -1), (x + w, y + h, -1, -1)):
        c.rect(min(cx, cx + dx * size), cy if dy > 0 else cy - thickness, size, thickness, color)
        c.rect(cx if dx > 0 else cx - thickness, min(cy, cy + dy * size), thickness, size, color)


def _bp_art(c, meta, x, y, size):
    """Reserved zone in the dark panel for the generated topic illustration."""
    art = meta.get('theme_art')
    if not art:
        return False
    c.image(x, y, size, size, art, mask='rect')
    _bp_marks(c, x - 4, y - 4, size + 8, size + 8, c.theme['accent'], size=10, thickness=1.3)
    return True


def _bp_mesh(c, x, y, w, h, color, alpha=0.45):
    """Universal drafting-mesh motif: outlined triangle, hatch lines and a node."""
    apex = (x + w / 2, y)
    left = (x, y + h)
    right = (x + w, y + h)
    for a, b in ((left, apex), (right, apex), (left, right)):
        c.line(a[0], a[1], b[0], b[1], color, width=1.2, alpha=alpha)
    for frac in (0.2, 0.35, 0.5, 0.65, 0.8):
        height = h * (1 - abs(frac - 0.5) * 2)
        bx = x + w * frac
        c.line(bx, y + h, bx, y + h - height, color, width=0.9, alpha=alpha * 0.75)
    c.ellipse(x + w / 2 - 4, y - 4, 8, None, line=color, line_w=1.2, line_alpha=alpha)


def blueprint_cover(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _bp_panel(c, 0, 0, 352, 540, edge='right')
    c.text(40, 54, 272, 14, f'FIG. 01 / {(meta.get("subject") or "ДОКЛАД")}'.upper(), font=t['mono'],
           size_max=9.2, size_min=9, color=t['accent'], pitch=1.15)
    c.text(40, 100, 272, 198, content['title'], font=t['mono'], bold=True, size_max=30,
           size_min=18, color='F7F6F1', pitch=1.14)
    c.rect(40, 318, 56, 3, t['accent'])
    c.text(40, 334, 272, 86, content['subtitle'], font=t['body'], size_max=13.5, size_min=10.5,
           color='C9C5BC', pitch=1.4)
    _bp_art(c, meta, 204, 426, 100)
    c.image(392, 68, 504, 396, data, mask='rect')
    _bp_marks(c, 392, 68, 504, 396, t['accent'], size=16, thickness=1.8)
    c.text(392, 476, 260, 14, 'ИЛЛЮСТРАЦИЯ', font=t['mono'], size_max=9, size_min=9,
           color=t['muted'], pitch=1.15)
    _bp_page(c, meta)


def blueprint_closing(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _bp_panel(c, 0, 0, 300, 540, edge='right')
    c.text(36, 54, 232, 14, 'ВЫВОДЫ', font=t['mono'], size_max=9.2, size_min=9,
           color=t['accent'], pitch=1.15)
    c.text(36, 84, 232, 180, content['title'], font=t['mono'], bold=True, size_max=26,
           size_min=16, color='F7F6F1', pitch=1.14)
    c.rect(36, 280, 44, 3, t['accent'])
    if content.get('subtitle'):
        c.text(36, 296, 232, 84, content['subtitle'], font=t['body'], size_max=13, size_min=10.5,
               color='C9C5BC', pitch=1.4)
    _bp_art(c, meta, 94, 388, 112)
    items = content.get('bullets') or []
    n = len(items)
    if n:
        top, gap = 76, 10
        row_h = (492 - top - (n - 1) * gap) / n
        fits = c.fit_group(items, 500, row_h - 10, family=t['body'], bold=False, size_max=14,
                           size_min=10.5, pitch=1.4)
        for i, (text, fit) in enumerate(zip(items, fits)):
            y = top + i * (row_h + gap)
            c.icon('check', 342, y + row_h / 2 - 9, 18, t['accent'], 1.8)
            c.text(374, y + 2, 526, row_h - 4, text, font=t['body'], size_max=fit[0],
                   size_min=fit[0], color=t['ink'], pitch=1.4, anchor='m')
            if i < n - 1:
                c.rect(342, y + row_h + gap / 2 - 0.3, 558, 0.8, t['line'])
    _bp_page(c, meta)


def blueprint_section(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _bp_panel(c, 0, 0, 308, 540, edge='right')
    c.text(36, 54, 236, 14, 'РАЗДЕЛ', font=t['mono'], size_max=9.2, size_min=9,
           color=t['accent'], pitch=1.15)
    c.text(36, 84, 236, 150, content['title'], font=t['mono'], bold=True, size_max=26,
           size_min=16, color='F7F6F1', pitch=1.14)
    c.rect(36, 250, 44, 3, t['accent'])
    c.text(36, 266, 236, 112, content['subtitle'], font=t['body'], size_max=13, size_min=10.5,
           color='C9C5BC', pitch=1.4)
    _bp_art(c, meta, 96, 386, 116)
    c.image(360, 84, 528, 376, data, mask='rect')
    _bp_marks(c, 360, 84, 528, 376, t['accent2'], size=16, thickness=1.8)
    _bp_page(c, meta)


def blueprint_statement(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _bp_panel(c, 664, 0, 296, 540, edge='left')
    c.text(60, 56, 520, 14, 'ТЕЗИС', font=t['mono'], size_max=9.5, size_min=9,
           color=t['accent'], pitch=1.15)
    c.text(60, 86, 540, 210, content['title'], font=t['mono'], bold=True, size_max=30,
           size_min=18, color=t['ink'], pitch=1.14)
    c.rect(60, 312, 56, 3, t['accent2'])
    c.text(60, 330, 540, 150, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.45)
    art = meta.get('theme_art')
    if art:
        c.image(676, 138, 272, 272, art, mask='rect')
        _bp_marks(c, 668, 130, 288, 288, t['accent'], size=14, thickness=1.6)
        c.text(676, 424, 272, 14, f'FIG. {meta["number"]}', font=t['mono'], size_max=9.2,
               size_min=9, color=t['accent'], pitch=1.15)
    _bp_page(c, meta, 'F7F6F1')


def blueprint_bullets(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _bp_panel(c, 0, 0, 288, 540, edge='right')
    c.text(36, 54, 220, 14, 'СПИСОК', font=t['mono'], size_max=9.2, size_min=9,
           color=t['accent'], pitch=1.15)
    c.text(36, 84, 220, 140, content['title'], font=t['mono'], bold=True, size_max=24,
           size_min=15, color='F7F6F1', pitch=1.14)
    c.rect(36, 234, 44, 3, t['accent'])
    if content.get('lead'):
        c.text(36, 250, 220, 136, content['lead'], font=t['body'], size_max=13, size_min=10.5,
               color='C9C5BC', pitch=1.4)
    _bp_art(c, meta, 94, 400, 100)
    items = content.get('bullets') or []
    n = len(items)
    if n:
        top, gap = 92, 8
        row_h = (492 - top - (n - 1) * gap) / n
        fits = c.fit_group(items, 512, row_h - 8, family=t['body'], bold=False, size_max=14,
                           size_min=10.5, pitch=1.4)
        for i, (text, fit) in enumerate(zip(items, fits)):
            y = top + i * (row_h + gap)
            c.text(324, y + 2, 44, 14, f'{i + 1:02d}', font=t['mono'], bold=True, size_max=10.5,
                   size_min=9.5, color=t['accent'], pitch=1.15)
            c.rect(376, y + 6, 6, 6, t['accent2'])
            c.text(398, y, 502, row_h - 2, text, font=t['body'], size_max=fit[0],
                   size_min=fit[0], color=t['ink'], pitch=1.4, anchor='m')
            if i < n - 1:
                c.rect(324, y + row_h + gap / 2 - 0.3, 576, 0.8, t['line'])
    _bp_page(c, meta)


def blueprint_split_photo(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _bp_panel(c, 440, 0, 520, 540, edge='left')
    c.image(0, 0, 440, 540, data, mask='rect')
    _bp_marks(c, 0, 0, 440, 540, t['accent2'], size=16, thickness=1.8)
    c.text(476, 64, 424, 14, f'FIG. {meta["number"]} / КАДР', font=t['mono'], size_max=9.2,
           size_min=9, color=t['accent'], pitch=1.15)
    c.text(476, 90, 424, 160, content['title'], font=t['mono'], bold=True, size_max=28,
           size_min=17, color='F7F6F1', pitch=1.14)
    c.rect(476, 268, 56, 3, t['accent'])
    c.text(476, 288, 424, 180, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color='C9C5BC', pitch=1.45)
    _bp_page(c, meta, 'F7F6F1')


def blueprint_photo_bleed_left(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _bp_panel(c, 0, 0, 480, 540, edge='right')
    c.image(480, 0, 480, 540, data, mask='rect')
    _bp_marks(c, 480, 0, 480, 540, t['accent2'], size=16, thickness=1.8)
    c.text(36, 64, 400, 14, f'FIG. {meta["number"]} / КАДР', font=t['mono'], size_max=9.2,
           size_min=9, color=t['accent'], pitch=1.15)
    c.text(36, 90, 400, 160, content['title'], font=t['mono'], bold=True, size_max=28,
           size_min=17, color='F7F6F1', pitch=1.14)
    c.rect(36, 268, 56, 3, t['accent'])
    c.text(36, 288, 400, 180, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color='C9C5BC', pitch=1.45)
    _bp_page(c, meta, x=36, align='l')


def blueprint_photo_circle(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _bp_panel(c, 0, 0, 300, 540, edge='right')
    c.text(36, 54, 232, 14, f'FIG. {meta["number"]}', font=t['mono'], size_max=9.2, size_min=9,
           color=t['accent'], pitch=1.15)
    c.text(36, 82, 232, 160, content['title'], font=t['mono'], bold=True, size_max=24,
           size_min=15, color='F7F6F1', pitch=1.14)
    c.rect(36, 254, 44, 3, t['accent'])
    c.text(36, 270, 232, 150, content['text'], font=t['body'], size_max=13, size_min=10.5,
           color='C9C5BC', pitch=1.42)
    c.ellipse(536, 106, 332, None, line=t['accent'], line_w=1.4)
    c.ellipse(556, 126, 292, None, line=t['accent2'], line_w=1.0, line_alpha=0.6)
    c.image(566, 136, 272, 272, data, mask='circle')
    _bp_marks(c, 536, 106, 332, 332, t['accent'], size=14, thickness=1.6)
    _bp_page(c, meta)


def blueprint_photo_full(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.image(0, 0, 960, 540, data, mask='rect')
    c.rect(0, 0, 960, 540, '111111', alpha=0.50)
    _bp_panel(c, 0, 0, 356, 540, edge='right')
    c.text(36, 54, 280, 14, f'FIG. {meta["number"]} / FULL', font=t['mono'], size_max=9.2,
           size_min=9, color=t['accent'], pitch=1.15)
    c.text(36, 86, 280, 190, content['title'], font=t['mono'], bold=True, size_max=28,
           size_min=17, color='F7F6F1', pitch=1.14)
    c.rect(36, 290, 56, 3, t['accent'])
    c.text(36, 310, 280, 90, content['subtitle'], font=t['body'], size_max=13.5, size_min=10.5,
           color='C9C5BC', pitch=1.4)
    _bp_art(c, meta, 128, 408, 96)
    _bp_page(c, meta, 'FFFFFF')


def blueprint_cards(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _bp_panel(c, 0, 0, 288, 540, edge='right')
    c.text(36, 54, 220, 14, 'БЛОКИ', font=t['mono'], size_max=9.2, size_min=9,
           color=t['accent'], pitch=1.15)
    c.text(36, 84, 220, 160, content['title'], font=t['mono'], bold=True, size_max=24,
           size_min=15, color='F7F6F1', pitch=1.14)
    c.rect(36, 254, 44, 3, t['accent'])
    _bp_art(c, meta, 46, 282, 196)
    items = content['cards']
    n = len(items)
    top, gap = 68, 10
    row_h = (492 - top - (n - 1) * gap) / n
    for i, item in enumerate(items):
        y = top + i * (row_h + gap)
        c.rect(320, y, 580, row_h, 'FDFCF7', line=t['line'], line_w=1.0)
        _bp_marks(c, 320, y, 580, row_h, t['accent2'] if i % 2 else t['accent'], size=8, thickness=1.2)
        c.text(340, y + 12, 28, 14, f'{i + 1:02d}', font=t['mono'], bold=True, size_max=10,
               size_min=9.5, color=t['accent'], pitch=1.15)
        c.icon(item.get('icon') or base._CARD_ICONS[i % len(base._CARD_ICONS)], 372, y + 10, 22,
               t['accent'], 1.6)
        if item.get('title'):
            fit = c.fit_group([item['title']], 470, 26, family=t['body'], bold=True,
                              size_max=15.5, size_min=11, pitch=1.24)[0]
            c.text(404, y + 10, 470, 26, item['title'], font=t['body'], bold=True,
                   size_max=fit[0], size_min=fit[0], color=t['ink'], pitch=1.24)
        if item.get('text'):
            fit = c.fit_group([item['text']], 478, row_h - 48, family=t['body'], bold=False,
                              size_max=12.5, size_min=10, pitch=1.4)[0]
            c.text(404, y + 38, 478, row_h - 48, item['text'], font=t['body'], size_max=fit[0],
                   size_min=fit[0], color=t['muted'], pitch=1.4)
    _bp_page(c, meta)


def blueprint_stats(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _bp_panel(c, 0, 0, 272, 540, edge='right')
    c.text(36, 54, 204, 14, 'ЦИФРЫ', font=t['mono'], size_max=9.2, size_min=9,
           color=t['accent'], pitch=1.15)
    c.text(36, 84, 204, 140, content['title'], font=t['mono'], bold=True, size_max=24,
           size_min=15, color='F7F6F1', pitch=1.14)
    c.rect(36, 236, 44, 3, t['accent'])
    _bp_art(c, meta, 40, 258, 192)
    items = content['metrics']
    n = len(items)
    rows = (n + 1) // 2
    gap = 18
    cw = (596 - gap) / 2
    top, bottom = 74, 490
    row_h = (bottom - top - (rows - 1) * gap) / rows
    for i, item in enumerate(items):
        x = 304 + (i % 2) * (cw + gap)
        y = top + (i // 2) * (row_h + gap)
        c.rect(x, y, cw, row_h, 'FDFCF7', line=t['line'], line_w=1.0)
        _bp_marks(c, x, y, cw, row_h, t['accent'] if i % 2 else t['accent2'], size=9, thickness=1.3)
        c.text(x + 18, y + 14, cw - 36, 74, item['value'], font=t['mono'], bold=True,
               size_max=44, size_min=24, color=t['accent'], pitch=1.05)
        c.rect(x + 18, y + 92, 36, 2, t['accent'])
        c.text(x + 18, y + 104, cw - 36, row_h - 116, item['label'], font=t['body'],
               size_max=13, size_min=10.5, color=t['muted'], pitch=1.4)
    _bp_page(c, meta)


def blueprint_steps(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _bp_panel(c, 0, 0, 280, 540, edge='right')
    c.text(36, 54, 212, 14, 'ЭТАПЫ', font=t['mono'], size_max=9.2, size_min=9,
           color=t['accent'], pitch=1.15)
    c.text(36, 84, 212, 150, content['title'], font=t['mono'], bold=True, size_max=24,
           size_min=15, color='F7F6F1', pitch=1.14)
    c.rect(36, 246, 44, 3, t['accent'])
    _bp_art(c, meta, 42, 266, 196)
    items = content['steps']
    n = len(items)
    top, gap = 70, 10
    row_h = (492 - top - (n - 1) * gap) / n
    if n > 1:
        c.rect(336.4, top + 30, 1.2, 492 - top - 60, t['accent'], alpha=0.5)
    for i, item in enumerate(items):
        y = top + i * (row_h + gap)
        c.rect(326, y + 4, 22, 22, 'FDFCF7', line=t['accent'], line_w=1.2)
        c.text(326, y + 4, 22, 22, f'{i + 1:02d}', font=t['mono'], bold=True, size_max=9,
               size_min=9, color=t['accent'], pitch=1.0, align='c', anchor='m')
        if item.get('title'):
            c.text(370, y, 530, 26, item['title'], font=t['body'], bold=True, size_max=15.5,
                   size_min=11, color=t['ink'], pitch=1.24)
        if item.get('text'):
            c.text(370, y + 28, 530, row_h - 34, item['text'], font=t['body'], size_max=12.8,
                   size_min=10.5, color=t['muted'], pitch=1.42)
        if i < n - 1:
            c.rect(370, y + row_h + gap / 2 - 0.3, 530, 0.8, t['line'])
    _bp_page(c, meta)


def blueprint_compare(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _bp_panel(c, 0, 0, 264, 540, edge='right')
    c.text(36, 54, 196, 14, 'СРАВНЕНИЕ', font=t['mono'], size_max=9.2, size_min=9,
           color=t['accent'], pitch=1.15)
    c.text(36, 84, 196, 170, content['title'], font=t['mono'], bold=True, size_max=24,
           size_min=15, color='F7F6F1', pitch=1.14)
    c.rect(36, 266, 44, 3, t['accent'])
    _bp_art(c, meta, 39, 282, 186)
    left, right = content['left'], content['right']
    for panel_index, (panel, y, color) in enumerate(((left, 68, t['accent']),
                                                      (right, 286, t['accent2']))):
        x, w, ph = 296, 604, 204
        c.rect(x, y, w, ph, 'FDFCF7', line=t['line'], line_w=1.0)
        _bp_marks(c, x, y, w, ph, color, size=10, thickness=1.4)
        c.rect(x + 18, y + 16, 28, 28, None, line=color, line_w=1.2)
        c.text(x + 18, y + 16, 28, 28, 'A' if panel_index == 0 else 'B', font=t['mono'], bold=True,
               size_max=12, size_min=10, color=color, pitch=1.0, align='c', anchor='m')
        c.text(x + 58, y + 18, w - 80, 28, panel['title'], font=t['body'], bold=True,
               size_max=18, size_min=12, color=t['ink'], pitch=1.18)
        c.rect(x + 18, y + 58, w - 36, 0.8, t['line'])
        entries = panel['items']
        n = len(entries)
        gap = 6
        row_h = (ph - 72 - 16 - (n - 1) * gap) / n
        fits = c.fit_group(entries, w - 64, row_h - 2, family=t['body'], bold=False,
                           size_max=13.5, size_min=10.5, pitch=1.4)
        for j, (text, fit) in enumerate(zip(entries, fits)):
            yy = y + 72 + j * (row_h + gap)
            c.rect(x + 20, yy + 6, 5, 5, color)
            c.text(x + 34, yy, w - 54, row_h, text, font=t['body'], size_max=fit[0],
                   size_min=fit[0], color=t['ink'], pitch=1.4)
    _bp_page(c, meta)


def blueprint_quote(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.backdrop()
    _bp_panel(c, 0, 0, 276, 540, edge='right')
    c.text(36, 54, 204, 14, 'ЦИТАТА', font=t['mono'], size_max=9.2, size_min=9,
           color=t['accent'], pitch=1.15)
    c.text(36, 84, 204, 150, content['title'], font=t['mono'], bold=True, size_max=24,
           size_min=15, color='F7F6F1', pitch=1.14)
    c.rect(36, 246, 44, 3, t['accent'])
    _bp_art(c, meta, 43, 266, 190)
    c.text(316, 86, 560, 230, content['text'], font=t['display'], bold=True, size_max=26,
           size_min=15, color=t['ink'], pitch=1.34)
    c.rect(316, 338, 80, 2, t['accent2'])
    if content.get('source'):
        c.text(316, 356, 520, 40, content['source'], font=t['mono'], size_max=10.5, size_min=9,
               color=t['muted'], pitch=1.3)
    _bp_page(c, meta)


# ------------------------------------------------------------------------ overrides
def swiss_quote_new(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(48, 44, 520, 14, content['title'].upper(), font=t['mono'], size_max=9.5, size_min=9,
           color=t['accent_text'], pitch=1.1)
    c.rect(48, 82, 8, 232, t['accent'])
    c.text(76, 76, 790, 230, content['text'], font=t['display'], bold=True, size_max=38,
           size_min=20, color=t['ink'], pitch=1.18)
    c.rect(76, 330, 836, 3, t['ink'])
    if content.get('source'):
        c.text(76, 350, 620, 40, content['source'], font=t['body'], size_max=14.5,
               size_min=10.5, color=t['muted'], pitch=1.35)
    c.rect(780, 352, 132, 6, t['accent'])
    modern._sw_page(c, meta)


def swiss_statement_new(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(48, 44, 400, 14, 'ТЕЗИС', font=t['mono'], size_max=9.5, size_min=9,
           color=t['accent_text'], pitch=1.1)
    c.text(48, 72, 864, 170, content['title'], font=t['display'], bold=True, size_max=40,
           size_min=22, color=t['ink'], pitch=1.1)
    c.rect(48, 256, 864, 3, t['ink'])
    c.rect(48, 280, 8, 170, t['accent'])
    c.text(76, 280, 640, 180, content['text'], font=t['body'], size_max=16, size_min=11,
           color=t['muted'], pitch=1.45)
    for index, (width, color) in enumerate(((112, t['accent']), (76, t['ink']),
                                            (96, t['line']), (60, t['ink']))):
        c.rect(800, 288 + index * 18, width, 2, color)
    modern._sw_page(c, meta)


def swiss_section_new(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.image(0, 0, 380, 540, data, mask='rect')
    c.rect(380, 0, 8, 540, t['accent'])
    c.text(428, 132, 452, 14, 'РАЗДЕЛ', font=t['mono'], size_max=9.5, size_min=9,
           color=t['accent_text'], pitch=1.1)
    c.text(428, 158, 452, 170, content['title'], font=t['display'], bold=True, size_max=34,
           size_min=19, color=t['ink'], pitch=1.1)
    c.rect(428, 342, 452, 3, t['ink'])
    c.text(428, 360, 420, 100, content['subtitle'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.42)
    modern._sw_page(c, meta)


def atlas_photo_full_new(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.image(0, 0, 960, 540, data, mask='rect')
    c.rect(0, 0, 960, 540, '12241D', alpha=0.18)
    c.rect(48, 298, 620, 198, t['bg'], radius=28)
    c.text(76, 320, 560, 14, (meta.get('subject') or 'Презентация').upper(), font=t['mono'],
           size_max=9.2, size_min=9, color=t['accent_text'], pitch=1.2)
    c.text(76, 342, 560, 86, content['title'], font=t['display'], bold=True, size_max=30,
           size_min=19, color=t['ink'], pitch=1.1)
    c.text(76, 434, 560, 42, content['subtitle'], font=t['body'], size_max=14, size_min=10.5,
           color=t['muted'], pitch=1.38)
    c.rect(758, 494, 154, 30, t['bg'], radius=15)
    c.text(758, 494, 154, 30, f'{meta["number"]} / {meta["total"]}', font=t['mono'],
           size_max=9.2, size_min=9, color=t['ink'], pitch=1.1, align='c', anchor='m')


def atlas_stats_new(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(64, 44, 700, 54, content['title'], font=t['display'], bold=True, size_max=28,
           size_min=17, color=t['ink'], pitch=1.1)
    c.rect(64, 104, 64, 4, t['accent2'])
    items = content['metrics']
    n = len(items)
    gap = 16
    cw = (832 - (n - 1) * gap) / n
    top = 136
    for i, item in enumerate(items):
        x = 64 + i * (cw + gap)
        filled = i % 2 == 0
        fill = t['accent'] if filled else t['surface']
        fg = 'F7F3E9' if filled else t['ink']
        c.rect(x, top, cw, 328, fill, radius=28)
        c.text(x + 18, top + 30, cw - 36, 96, item['value'], font=t['display'], bold=True,
               size_max=50, size_min=24, color=fg, pitch=1.05, align='c')
        c.text(x + 18, top + 142, cw - 36, 160, item['label'], font=t['body'], size_max=13.5,
               size_min=10.5, color=fg, pitch=1.42, align='c')
    modern._at_page(c, meta)


def atlas_photo_bleed_left_new(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.image(0, 0, 380, 540, data, mask='rect')
    c.rect(380, 0, 6, 540, t['accent2'])
    c.text(424, 76, 472, 14, f'СЛАЙД {meta["number"]}', font=t['mono'], size_max=9.2,
           size_min=9, color=t['accent_text'], pitch=1.15)
    c.text(424, 104, 472, 150, content['title'], font=t['display'], bold=True, size_max=34,
           size_min=19, color=t['ink'], pitch=1.12)
    c.rect(424, 272, 64, 4, t['accent2'])
    c.text(424, 294, 472, 186, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['muted'], pitch=1.45)
    modern._at_page(c, meta)


def atlas_section_new(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.rect(80, 96, 360, 360, t['accent2'], radius=32)
    c.image(64, 80, 360, 360, data, mask='roundrect', radius=28)
    c.text(472, 90, 424, 14, 'РАЗДЕЛ', font=t['mono'], size_max=9.5, size_min=9,
           color=t['accent_text'], pitch=1.15)
    c.text(472, 118, 424, 170, content['title'], font=t['display'], bold=True, size_max=36,
           size_min=20, color=t['ink'], pitch=1.12)
    c.rect(472, 306, 64, 4, t['accent'])
    c.text(472, 326, 424, 150, content['subtitle'], font=t['body'], size_max=14.5,
           size_min=10.5, color=t['muted'], pitch=1.42)
    modern._at_page(c, meta)


def newspaper_cover_fix(c, slide, layout, meta, data):
    from . import deck_variants as dv
    t = c.theme
    content = slide['content']
    c.backdrop()
    dv._np_top(c, meta, right='ПРЕЗЕНТАЦИЯ')
    c.image(640, 110, 260, 372, data, mask='rect')
    c.rect(634.5, 104.5, 271, 383, None, line=t['ink'], line_w=1.2)
    c.text(60, 110, 540, 178, content['title'], font=t['display'], bold=True, size_max=42,
           size_min=22, color=t['ink'], pitch=1.02)
    c.rect(60, 300, 240, 1.4, t['ink'])
    c.text(60, 316, 516, 150, content['subtitle'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['ink'], pitch=1.42)
    dv._np_footer(c, meta)


def newspaper_split_fix(c, slide, layout, meta, data):
    from . import deck_variants as dv
    t = c.theme
    content = slide['content']
    c.backdrop()
    dv._np_top(c, meta)
    c.image(60, 96, 300, 384, data, mask='rect')
    c.rect(54.5, 90.5, 311, 395, None, line=t['ink'], line_w=1.2)
    c.rect(400, 96, 0.8, 384, t['ink'])
    c.text(430, 92, 470, 148, content['title'], font=t['display'], bold=True, size_max=32,
           size_min=19, color=t['ink'], pitch=1.04)
    c.rect(430, 252, 120, 1.4, t['ink'])
    c.text(430, 268, 470, 218, content['text'], font=t['body'], size_max=14.5, size_min=10.5,
           color=t['ink'], pitch=1.42)
    dv._np_footer(c, meta)


def newspaper_section_new(c, slide, layout, meta, data):
    from . import deck_variants as dv
    t = c.theme
    content = slide['content']
    c.backdrop()
    c.text(180, 52, 600, 14, 'РАЗДЕЛ', font=t['mono'], size_max=9.2, size_min=9,
           color=t['accent_text'], pitch=1.2, align='c')
    c.text(100, 74, 760, 84, content['title'], font=t['display'], bold=True, size_max=36,
           size_min=20, color=t['ink'], pitch=1.04, align='c')
    c.text(180, 162, 600, 44, content['subtitle'], font=t['body'], size_max=14, size_min=10.5,
           color=t['muted'], pitch=1.35, align='c')
    c.image(66, 226, 828, 238, data, mask='rect')
    c.rect(60.5, 220.5, 839, 249, None, line=t['ink'], line_w=1.2)
    dv._np_footer(c, meta)


def poster_section_new(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.text(60, 96, 480, 14, 'РАЗДЕЛ', font=t['mono'], bold=True, size_max=9.5, size_min=9,
           color=t['accent'], pitch=1.2)
    c.text(60, 122, 520, 150, content['title'], font=t['display'], bold=True, size_max=44,
           size_min=22, color='F2EFE6', pitch=0.98, upper=True)
    c.rect(60, 286, 480, 3.2, t['accent'])
    c.text(60, 304, 480, 100, content['subtitle'], font=t['body'], size_max=14.5, size_min=10.5,
           color='CFC9BB', pitch=1.42)
    c.rect(612, 84, 18, 392, t['accent'])
    c.image(644, 84, 264, 392, data, mask='rect')
    c.text(816, 502, 84, 26, meta['number'], font=t['display'], bold=True, size_max=19,
           size_min=14, color='F2EFE6', pitch=1.0, align='r')


def cinema_section_new(c, slide, layout, meta, data):
    t = c.theme
    content = slide['content']
    c.image(0, 0, 960, 540, data, mask='rect')
    c.rect(0, 0, 960, 540, '0B0B0F', alpha=0.54)
    c.rect(0, 300, 960, 240, '0B0B0F', alpha=0.36)
    c.text(180, 60, 600, 16, 'РАЗДЕЛ', font=t['mono'], size_max=9.5, size_min=9,
           color=t['accent_text'], pitch=1.15, align='c')
    c.rect(450, 300, 60, 2, t['accent'])
    c.text(100, 124, 760, 164, content['title'], font=t['display'], size_max=38, size_min=22,
           color=t['ink'], pitch=1.2, align='c')
    c.text(180, 330, 600, 90, content['subtitle'], font=t['body'], size_max=15, size_min=10.5,
           color=t['muted'], pitch=1.42, align='c')
    modern._cn_page(c, meta, 'FFFFFF')


RENDERERS = {
    'blueprint': {
        'cover': blueprint_cover, 'closing': blueprint_closing, 'section': blueprint_section,
        'statement': blueprint_statement, 'bullets': blueprint_bullets,
        'split_photo': blueprint_split_photo, 'photo_bleed_left': blueprint_photo_bleed_left,
        'photo_circle': blueprint_photo_circle, 'photo_full': blueprint_photo_full,
        'cards': blueprint_cards, 'stats': blueprint_stats, 'steps': blueprint_steps,
        'compare': blueprint_compare, 'quote': blueprint_quote,
    },
}

OVERRIDES = {
    'swiss': {'quote': swiss_quote_new, 'statement': swiss_statement_new,
              'section': swiss_section_new},
    'atlas': {'photo_full': atlas_photo_full_new, 'stats': atlas_stats_new,
              'photo_bleed_left': atlas_photo_bleed_left_new, 'section': atlas_section_new},
    'newspaper': {'cover': newspaper_cover_fix, 'split_photo': newspaper_split_fix,
                  'section': newspaper_section_new},
    'poster': {'section': poster_section_new},
    'cinema': {'section': cinema_section_new},
}

WIDE = ('1536x864', '16:9')
PORTRAIT = ('1024x1368', '3:4')
TALL23 = ('1024x1536', '2:3')
R43 = ('1368x1024', '4:3')
SQUARE = ('1024x1024', '1:1')
IMAGE_SPECS = {
    ('blueprint', 'cover'): R43 + ('горизонтальный технический кадр 4:3',),
    ('blueprint', 'section'): R43 + ('горизонтальный технический кадр 4:3',),
    ('blueprint', 'split_photo'): PORTRAIT + ('вертикальный кадр 3:4 во всю высоту слева',),
    ('blueprint', 'photo_bleed_left'): PORTRAIT + ('вертикальный кадр 3:4 во всю высоту справа',),
    ('blueprint', 'photo_circle'): SQUARE + ('квадратный кадр 1:1 в круге',),
    ('blueprint', 'photo_full'): WIDE + ('панорамный кадр 16:9 под затемнением',),
    ('swiss', 'section'): PORTRAIT + ('вертикальный кадр 3:4 во всю высоту слева',),
    ('atlas', 'photo_full'): WIDE + ('панорамный кадр 16:9 с карточкой текста',),
    ('atlas', 'photo_bleed_left'): TALL23 + ('вертикальный кадр 2:3 во всю высоту слева',),
    ('atlas', 'section'): SQUARE + ('квадратный кадр 1:1 в скруглённой рамке слева',),
    ('newspaper', 'section'): WIDE + ('широкий кадр 16:9 под заголовком раздела',),
    ('poster', 'section'): TALL23 + ('вертикальный плакатный кадр 2:3 справа',),
    ('cinema', 'section'): WIDE + ('панорамный кадр 16:9 на весь слайд под затемнением',),
}
