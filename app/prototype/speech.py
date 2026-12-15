"""План рассказа (speech script) for presentations: a ready-to-read Word scenario.

Each slide gets a bold switch cue (when to change the slide) followed by the speech
text generated for that slide. Built deterministically from the stored slide notes —
no extra AI calls.
"""
from __future__ import annotations

import io
import re

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

FONT = 'Times New Roman'
INK = RGBColor(0x1A, 0x1A, 0x1A)
MUTED = RGBColor(0x5A, 0x5A, 0x5A)
ACCENT = RGBColor(0x0F, 0x4D, 0x3A)


def _clean(value):
    return re.sub(r'\s+', ' ', str(value or '')).strip()


def _style_run(run, *, size: float = 13, bold=False, italic=False, color=INK, name=FONT):
    run.font.name = name
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    run.font.color.rgb = color
    rpr = run._element.get_or_add_rPr()
    fonts = rpr.find(qn('w:rFonts'))
    if fonts is None:
        fonts = rpr.makeelement(qn('w:rFonts'), {})
        rpr.insert(0, fonts)
    for attr in ('w:ascii', 'w:hAnsi', 'w:eastAsia', 'w:cs'):
        fonts.set(qn(attr), name)
    return run


def _paragraph(doc, *, align=None, before=0, after=4, spacing=1.32, keep_next=False):
    p = doc.add_paragraph()
    fmt = p.paragraph_format
    fmt.space_before = Pt(before)
    fmt.space_after = Pt(after)
    fmt.line_spacing = spacing
    if keep_next:
        fmt.keep_with_next = True
    if align is not None:
        p.alignment = align
    return p


def _add_text(doc, text, *, size: float = 13, bold=False, italic=False, color=INK, align=None,
              before=0, after=4, spacing=1.32, keep_next=False):
    p = _paragraph(doc, align=align, before=before, after=after, spacing=spacing, keep_next=keep_next)
    _style_run(p.add_run(_clean(text)), size=size, bold=bold, italic=italic, color=color)
    return p


def _add_bullet(doc, text):
    p = doc.add_paragraph(style='List Bullet')
    fmt = p.paragraph_format
    fmt.space_before = Pt(0)
    fmt.space_after = Pt(2)
    fmt.line_spacing = 1.25
    fmt.left_indent = Cm(0.9)
    _style_run(p.add_run(_clean(text)), size=12.5)
    return p


def slide_points(content):
    """Short on-slide cues for a slide, from whichever card schema it uses."""
    content = content or {}
    points = []
    for item in content.get('bullets') or []:
        if _clean(item):
            points.append(_clean(item))
    for item in content.get('cards') or []:
        title, text = _clean(item.get('title')), _clean(item.get('text'))
        if title and text:
            points.append(f'{title} — {text}')
        elif title or text:
            points.append(title or text)
    for number, item in enumerate(content.get('steps') or [], 1):
        title, text = _clean(item.get('title')), _clean(item.get('text'))
        if title and text:
            points.append(f'{number}. {title} — {text}')
        elif title or text:
            points.append(f'{number}. {title or text}')
    for item in content.get('metrics') or []:
        value, label = _clean(item.get('value')), _clean(item.get('label'))
        if value or label:
            points.append(f'{value} — {label}'.strip(' —'))
    for side in ('left', 'right'):
        panel = content.get(side) or {}
        if isinstance(panel, dict):
            title = _clean(panel.get('title'))
            for entry in panel.get('items') or []:
                entry = _clean(entry)
                if entry:
                    points.append(f'{title}: {entry}' if title else entry)
    source = _clean(content.get('source'))
    if source:
        points.append(f'Подпись: {source}')
    # Keep the list readable: at most eight cues per slide.
    return points[:8]


def build_docx(topic, subject, slides):
    """Render the speech scenario. `slides` = [{title, subtitle, notes, points}]."""
    doc = docx.Document()
    section = doc.sections[0]
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(1.8)
    normal = doc.styles['Normal']  # type: ignore[attr-defined]
    normal.font.name = FONT
    normal.font.size = Pt(14)
    normal.paragraph_format.line_spacing = 1.5
    normal.paragraph_format.space_after = Pt(6)

    _add_text(doc, 'Сценарий выступления', size=22, bold=True, color=ACCENT,
              align=WD_ALIGN_PARAGRAPH.CENTER, after=6, spacing=1.1)
    _add_text(doc, topic, size=16, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, after=4, spacing=1.2)
    subject = _clean(subject)
    if subject:
        _add_text(doc, f'Предмет: {subject}', size=12, color=MUTED,
                  align=WD_ALIGN_PARAGRAPH.CENTER, after=4)
    _add_text(doc, 'Готовый текст для чтения вслух. Читайте подряд; жирная строка перед '
                   'каждым абзацем подсказывает, когда переключить слайд.',
              size=11, italic=True, color=MUTED, align=WD_ALIGN_PARAGRAPH.CENTER,
              after=14, spacing=1.25)

    for number, slide in enumerate(slides, 1):
        title = _clean(slide.get('title')) or f'Слайд {number}'
        cue = (f'Слайд {number} — «{title}»' if number == 1
               else f'Переключите на слайд {number} — «{title}»')
        cue_para = _add_text(doc, cue, size=13.5, bold=True, color=ACCENT,
                             before=14 if number > 1 else 4, after=6, spacing=1.2, keep_next=True)
        cue_para.paragraph_format.keep_with_next = True
        notes = _clean(slide.get('notes'))
        if not notes:
            subtitle = _clean(slide.get('subtitle'))
            points = [_clean(point) for point in (slide.get('points') or []) if _clean(point)]
            notes = subtitle or 'Раскройте главную мысль слайда.'
            if points:
                notes += ' ' + ' '.join(points[:3])
        for chunk in _paragraphs(notes):
            _add_text(doc, chunk, size=14, color=INK, after=8, spacing=1.5)

    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


def _paragraphs(notes):
    """Keep the speech readable: 2–3 long sentences per paragraph."""
    sentences = re.split(r'(?<=[.!?…])\s+(?=[А-ЯЁA-Z«"0-9])', notes)
    if len(sentences) <= 3:
        return [notes]
    chunks, current = [], ''
    for sentence in sentences:
        if current and len(current) + len(sentence) > 420 and current.count('.') >= 2:
            chunks.append(current.strip())
            current = sentence
        else:
            current = (current + ' ' + sentence).strip()
    if current:
        chunks.append(current)
    return chunks


def verify_docx(data, slides):
    """The speech file must open and contain every slide heading and its notes."""
    if not 1000 <= len(data) <= 5 * 1024 * 1024:
        raise ValueError('speech_size_limit')
    word = docx.Document(io.BytesIO(data))
    chunks = [p.text for p in word.paragraphs] + [cell.text for table in word.tables
                                                 for row in table.rows for cell in row.cells]

    def norm(value):
        return re.sub(r'\s+', ' ', value).strip().casefold()

    full = norm(' '.join(chunks))
    if 'Сценарий выступления'.casefold() not in full:
        raise ValueError('speech_document_invalid')
    for number, slide in enumerate(slides, 1):
        title = _clean(slide.get('title'))
        if title and norm(f'слайд {number} — «{title}»') not in full:
            raise ValueError('speech_document_invalid')
        notes = _clean(slide.get('notes'))
        if notes and norm(notes[:100]) not in full:
            raise ValueError('speech_document_invalid')
    return True
