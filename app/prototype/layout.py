"""Local document layout. Profile fields never enter the LLM settings or prompts."""
import io
import re
from datetime import datetime
from collections import Counter
import docx
from docx.shared import Cm, Pt, RGBColor
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls
from docx.opc.part import XmlPart
from docx.opc.packuri import PackURI
from docx.opc.constants import CONTENT_TYPE, RELATIONSHIP_TYPE
from app.docx_engine.handlers.footnote import render_footnote, setup_footnotes_separator
from docx.oxml.ns import qn
from app.docx_engine.handlers.table import render_table


def normalize(text):
    return str(text).translate(str.maketrans({c: '-' for c in '\u2010\u2011\u2012\u2013\u2014\u2015\u2212'})).strip()


# A bibliography belongs to exactly one place in a GOST paper: the final list.
# Models still leak source lists and "verify these references" caveats into the
# body, so the body text is filtered deterministically instead of trusting the prompt.
SOURCE_BLOCK = re.compile(
    r'(?im)(?:^|(?<=[.!?;])\s+)'
    r'(?:'
    r'(?:краткий\s+)?(?:список|перечень)\s+(?:использованных\s+)?(?:источников|литературы)'
    r'|источники\s+(?:для\s+(?:библиографии|проверки)(?:\s+сведений)?|использованные\s+при\s+подготовке)'
    r'|библиограф\w*(?:\s*\([^)]{0,80}\))?'
    r'|литература'
    r'|references'
    r')\s*(?::|$)')

SOURCE_SENTENCE = re.compile(
    r'(?i)(?:'
    r'библиограф|первоисточник\w*|'
    r'(?:список|перечень)\s+(?:использованных\s+)?(?:источников|литературы)|'
    r'источник\w*\s+(?:для|при)\s+(?:библиографии|проверк\w*|подготовк\w*)|'
    r'требует\s+проверки|требуют\s+проверки|требуют\s+уточнения|требуется\s+уточнение|'
    r'подлежат\s+проверке|нуждаются\s+в\s+проверке|'
    r'выходн\w+\s+данн\w*|'
    r'\b(?:руководств\w*|монографи\w*|учебник\w*|пособи\w*|энциклопед\w*|справочник\w*|издательств\w*|издани\w{1,2}\b)|'
    r'(?:сверить|сверять|сверк\w+)[^.;]{0,90}(?:рекомендаци\w*|источник\w*|издани\w*|первоисточник\w*)|'
    r'в\s+библиографии|для\s+библиографии|'
    r'(?:World|European|American)\s+(?:Society|Journal|Gastroenterology|Organisation)|'
    r'\bESGE\b|\bASGE\b|\bWGO\b|\bGuidelines?\b|'
    r'это\s+единственное\s+место'
    r')')

# Surname + initials and "et al." are citation markers, never part of the argument.
CITATION = re.compile(
    r'(?:^|[\s(])[А-ЯЁ][а-яё]{2,}\s+[А-ЯЁ]\.\s?[А-ЯЁ]\.'
    r'|(?:^|[\s(])[A-Z][a-z]{2,}\s+[A-Z]\.(?:\s?[A-Z]\.)?'
    r'|(?:^|[\s(])[А-ЯЁ]\.\s*:\s*'
    r'|\bet\s+al\b')

SENTENCE = re.compile(r'(?<=[.!?…])\s+(?=[«"(\[A-ZА-ЯЁ0-9])')
# "В. Т." and "Pennazio M." must not look like sentence ends, otherwise a citation
# is split in half and escapes the CITATION filter.
INITIAL = re.compile(r'(?<![А-ЯЁA-Zа-яёa-z])([А-ЯЁA-Z])\.(\s)')


def split_sentences(text):
    guarded = INITIAL.sub('\\1.\u200d\\2', text)
    return [part.replace('\u200d', '') for part in SENTENCE.split(guarded)]


def is_latin_reference(sentence):
    """A whole sentence without Cyrillic is a foreign bibliographic entry, not prose."""
    return len(sentence.split()) >= 2 and not re.search(r'[а-яёА-ЯЁ]', sentence)


def strip_sources(text):
    """Drop an inline bibliography block and meta sentences about sources.

    A paragraph that starts with a bibliography label is a pure source list, so it
    goes away whole. A list glued to the middle of a paragraph is removed sentence
    by sentence, because real prose may continue after it.
    """
    text = str(text)
    block = SOURCE_BLOCK.search(text)
    signal = block or SOURCE_SENTENCE.search(text) or CITATION.search(text)
    if not signal and re.search(r'[а-яёА-ЯЁ]', text):
        # Clean prose keeps its original line breaks and punctuation untouched.
        return text
    if block and not text[:block.start()].strip():
        return ''
    kept, in_reference = [], False
    for sentence in split_sentences(text):
        if not sentence.strip():
            continue
        reference = SOURCE_SENTENCE.search(sentence) or CITATION.search(sentence) or is_latin_reference(sentence)
        # A bare "Endoscopy." right after a dropped entry is a journal name, not prose.
        if reference or (in_reference and not re.search(r'[а-яёА-ЯЁ]', sentence)):
            in_reference = True
            continue
        in_reference = False
        kept.append(sentence)
    return ' '.join(kept).strip()


def minimum_pages(chapters):
    # Title, contents, introduction, conclusion and references, plus each chapter.
    return 5 + chapters


def body_units(plan, settings):
    chapters = plan['chapters']
    count = max(len(chapters), settings.get('pages', minimum_pages(len(chapters))) - 5)
    units = []
    page = 4
    for i, chapter in enumerate(chapters):
        pages = count // len(chapters) + int(i < count % len(chapters))
        sections = chapter['sections']
        if len(sections) <= pages:
            for j, title in enumerate(sections):
                parts = pages // len(sections) + int(j < pages % len(sections))
                for part in range(parts):
                    units.append(dict(chapter=i, section=j, page=page, part=part,
                                      heading=f'{i+1}.{j+1} {chapter["title"]}: {title}' +
                                      (f' (продолжение {part+1}/{parts})' if parts > 1 else '')))
                    page += 1
        else:
            start = page
            for j, title in enumerate(sections):
                units.append(dict(chapter=i, section=j, page=start + j*pages//len(sections), part=0,
                                  heading=f'{i+1}.{j+1} {chapter["title"]}: {title}'))
            page += pages
    density = Counter(u['page'] for u in units)
    for n, unit in enumerate(units):
        # Reserve room for subsection headings and long Russian words at 14 pt.
        count = density[unit['page']]
        unit.update(key=f'section_{n}', target_words=round((260-15*count)/count))
    return units


def content_paragraphs(content, heading):
    """Remove only an echoed heading, never cut paragraphs to meet a page count."""
    clean_heading = re.sub(r'[\W_]+', '', normalize(heading).casefold())
    paragraphs = []
    bibliography = normalize(heading).casefold() == 'список использованных источников'
    for text in content['paragraphs']:
        if not bibliography:
            text = strip_sources(text)
            if not text:
                continue
        text = normalize(text)
        # A model may put its section heading on a separate line of one paragraph.
        lines = text.splitlines()
        if lines and re.sub(r'[\W_]+', '', lines[0].casefold()) == clean_heading:
            text = '\n'.join(lines[1:]).strip()
        if text:
            paragraphs.append(text)
    return paragraphs


def field(paragraph, instruction, cached='1'):
    for kind, value in [('begin', None), ('instruction', instruction), ('separate', None), ('text', cached), ('end', None)]:
        run = paragraph.add_run()
        if kind in ('begin', 'separate', 'end'):
            node = OxmlElement('w:fldChar'); node.set(qn('w:fldCharType'), kind)
        elif kind == 'instruction':
            node = OxmlElement('w:instrText'); node.set(qn('xml:space'), 'preserve'); node.text = ' '+value+' '
        else:
            node = OxmlElement('w:t'); node.text = value
        run._r.append(node)


def bookmark(paragraph, name, number):
    start = OxmlElement('w:bookmarkStart'); start.set(qn('w:id'), str(number)); start.set(qn('w:name'), name)
    end = OxmlElement('w:bookmarkEnd'); end.set(qn('w:id'), str(number))
    paragraph._p.insert(1 if paragraph._p.pPr is not None else 0, start); paragraph._p.append(end)


def configure(output):
    section = output.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.top_margin = section.bottom_margin = Cm(2)
    section.left_margin, section.right_margin = Cm(3), Cm(1.5)
    section.header_distance = section.footer_distance = Cm(1)
    section.different_first_page_header_footer = True
    for name in ('Normal', 'GostSection', 'GostChapter', 'GostSubsection', 'GostContents', 'GostTitle', 'GostReferences', 'TOC 1', 'TOC 2', 'TOC 3'):
        style = output.styles[name] if name in output.styles else output.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        if name != 'Normal': style.base_style = output.styles['Normal']
        style.font.name, style.font.size, style.font.color.rgb = 'Times New Roman', Pt(14), RGBColor(0, 0, 0)
        fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
        for key in list(fonts.attrib):
            if 'theme' in key.lower(): del fonts.attrib[key]
        for script in ('ascii', 'hAnsi', 'eastAsia', 'cs'): fonts.set(qn('w:'+script), 'Times New Roman')
        f = style.paragraph_format
        f.line_spacing, f.space_before, f.space_after = 1.5, Pt(0), Pt(0)
        f.first_line_indent, f.alignment = Cm(1.25), WD_ALIGN_PARAGRAPH.JUSTIFY
        f.widow_control = True
        level = OxmlElement('w:outlineLvl'); level.set(qn('w:val'), '9')
        style.element.get_or_add_pPr().append(level)
        if name in ('GostSection', 'GostChapter', 'GostSubsection'):
            style.font.bold = True
            f.keep_with_next, f.space_after = True, Pt(12)
            f.alignment = WD_ALIGN_PARAGRAPH.LEFT
        if name in ('GostSection', 'GostContents', 'GostTitle'):
            f.first_line_indent = Cm(0)
        if name in ('GostSection', 'GostTitle'): f.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if name in ('GostContents', 'TOC 1', 'TOC 2', 'TOC 3', 'GostReferences'):
            f.line_spacing = 1.0
            f.first_line_indent = Cm(0)
            if name in ('TOC 2', 'TOC 3'): f.left_indent = Cm(0.6 if name == 'TOC 2' else 1.2)
            if name == 'GostReferences':
                f.alignment = WD_ALIGN_PARAGRAPH.LEFT
                f.left_indent, f.first_line_indent = Cm(1), Cm(-1)
                f.tab_stops.add_tab_stop(Cm(1))
                f.space_after = Pt(4)
            else:
                f.tab_stops.add_tab_stop(Cm(16.5), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer.paragraph_format.first_line_indent = Cm(0)
    field(footer, 'PAGE')


def title_page(output, document):
    data = getattr(document, 'title_data', None) or {}
    values = data.get('title_defaults', {})
    def title(text, before=0, after=0, right=False, bold=False, size=14):
        p = output.add_paragraph(normalize(text), 'GostTitle')
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(before), Pt(after)
        if right: p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        for r in p.runs: r.bold = bold; r.font.size = Pt(size)
        return p
    title('МИНИСТЕРСТВО НАУКИ И ВЫСШЕГО ОБРАЗОВАНИЯ РОССИЙСКОЙ ФЕДЕРАЦИИ', size=12, after=6)
    title('Федеральное государственное бюджетное образовательное учреждение высшего образования', size=12, after=6)
    title(values.get('university') or 'Наименование образовательной организации', bold=True, after=8)
    if values.get('faculty'): title(values['faculty'])
    title('Кафедра «'+values.get('department', 'Наименование кафедры')+'»')
    if values.get('specialty'): title('Направление подготовки: '+values['specialty'], size=12)
    kind = {'abstract':'РЕФЕРАТ', 'coursework':'КУРСОВАЯ РАБОТА', 'vkr':'ВЫПУСКНАЯ КВАЛИФИКАЦИОННАЯ РАБОТА'}[document.doc_type]
    title(kind, before=42, bold=True)
    if document.settings.get('subject'): title('по дисциплине «'+document.settings['subject']+'»', after=8)
    title('ТЕМА: «'+document.topic+'»', bold=True, after=42)
    group = values.get('group') or '________'
    course = (values.get('course')+' курса, ') if values.get('course') else ''
    title('Выполнил(а): студент(ка) '+course+'группы '+group, right=True)
    title(values.get('studentName') or data.get('name') or 'ФИО студента', right=True, after=12)
    title('Проверил(а):', right=True)
    title(values.get('supervisor') or 'ФИО руководителя', right=True)
    city = output.add_paragraph(normalize((values.get('city') or 'Город')+', '+str(data.get('year') or datetime.now().year)))
    city.alignment = WD_ALIGN_PARAGRAPH.CENTER
    city.paragraph_format.first_line_indent = Cm(0)
    # Position a body paragraph at the lower text margin without using a footer.
    frame = OxmlElement('w:framePr')
    for name, value in {'w':str(Cm(16.5).twips), 'xAlign':'center', 'yAlign':'bottom',
                        'hAnchor':'margin','vAnchor':'margin','wrap':'none'}.items():
        frame.set(qn('w:'+name), value)
    city._p.get_or_add_pPr().insert(0,frame)



def build(document, steps, units, content_model):
    output = docx.Document(); configure(output); title_page(output, document)
    # Word/Explorer show core properties, so the saved file carries the work's title.
    output.core_properties.title = document.topic
    if document.settings.get('subject'): output.core_properties.subject = document.settings['subject']
    frozen_body = [u for u in units if u['key'].startswith('section_')]
    body = frozen_body if frozen_body and all('page' in u for u in frozen_body) else body_units(document.approved_plan, document.settings)
    by_key = {u['key']:u for u in body}
    p = output.add_paragraph('СОДЕРЖАНИЕ', 'GostTitle')
    p.paragraph_format.page_break_before = True
    p.runs[0].bold = True
    toc = output.add_paragraph(style='GostContents')
    field(toc, r'TOC \h \z \t "GostSection,1,GostChapter,1,GostSubsection,2"', 'Обновите оглавление в Word')
    number, table_num, listing_num = 1, 0, 0
    footnotes = None
    note_number = 0
    seen_chapters, seen_sections = set(), set()
    for unit in units:
        key, heading = unit['key'], unit['heading']
        if key in ('validation', 'docx', 'pdf'): continue
        content = content_model.model_validate(steps[key]).checked().model_dump()
        detail = by_key.get(key)
        if detail:
            i, j = detail['chapter'], detail['section']
            if i not in seen_chapters:
                p = output.add_paragraph(normalize(f'{i+1} '+document.approved_plan['chapters'][i]['title']), 'GostChapter')
                p.paragraph_format.page_break_before = True
                bookmark(p, f'chapter_{i}', number); number += 1
                seen_chapters.add(i)
            if (i,j) not in seen_sections:
                text = normalize(f'{i+1}.{j+1} '+document.approved_plan['chapters'][i]['sections'][j])
                p = output.add_paragraph(text, 'GostSubsection')
                bookmark(p, f'part_{i}_{j}', number); number += 1
                seen_sections.add((i,j))
        else:
            p = output.add_paragraph(normalize(heading).upper(), 'GostSection')
            p.paragraph_format.page_break_before = True
            bookmark(p, key, number); number += 1
        for n, text in enumerate(content_paragraphs(content, heading)):
            if key == 'bibliography':
                text = f'{n+1}.\t' + re.sub(r'^\d+[.)]\s+', '', text)
                output.add_paragraph(text, 'GostReferences')
            else:
                paragraph = output.add_paragraph()
                note = content.get('footnote') if document.doc_type == 'vkr' and detail else None
                anchor = normalize(note['anchor']) if note else ''
                match = re.search(r'(?<!\w)'+re.escape(anchor)+r'(?!\w)', text) if anchor else None
                if match:
                    paragraph.add_run(text[:match.end()])
                    if footnotes is None:
                        footnotes = parse_xml(f'<w:footnotes {nsdecls("w")}/>')
                        footnotes.append(setup_footnotes_separator(output))
                        part = XmlPart(PackURI('/word/footnotes.xml'), CONTENT_TYPE.WML_FOOTNOTES, footnotes, output.part.package)
                        output.part.relate_to(part, RELATIONSHIP_TYPE.FOOTNOTES)
                    note_number += 1
                    marker, entry = render_footnote(paragraph, normalize(note['text']), note_number)
                    marker.font.superscript = True
                    footnotes.append(entry)
                    paragraph.add_run(text[match.end():])
                    content['footnote'] = None
                else:
                    paragraph.add_run(text)
        if content['table']:
            table_num += 1
            table = content['table']
            caption_text = re.sub(r'^Таблица\s*\d*(?:\.\d+)*\s*[-:]*\s*', '', normalize(table['caption']), flags=re.IGNORECASE)
            caption, rendered_table = render_table(output, headers=[normalize(s) for s in table['headers']],
                                    rows=[[normalize(s) for s in r] for r in table['rows']],
                                    caption=caption_text or f'Таблица {table_num}', table_num=str(table_num))
            for row in rendered_table.rows:
                for cell in row.cells:
                    for paragraph in cell.paragraphs:
                        paragraph.paragraph_format.line_spacing = 1.5
            if caption:
                caption.paragraph_format.first_line_indent = Cm(0)
                for r in caption.runs: r.text = normalize(r.text)
        if content.get('formula'):
            formula=content['formula']
            p=output.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.first_line_indent=Cm(0)
            math=OxmlElement('m:oMath');run=OxmlElement('m:r');text=OxmlElement('m:t')
            text.text=normalize(formula['expression']);run.append(text);math.append(run);p._p.append(math)
            for i,symbol in enumerate(formula['symbols']):
                output.add_paragraph(('где ' if i==0 else '')+normalize(symbol))
        if content.get('listing'):
            listing_num+=1;listing=content['listing']
            p=output.add_paragraph(f'Листинг {listing_num} - '+normalize(listing['caption']))
            p.alignment=WD_ALIGN_PARAGRAPH.RIGHT;p.paragraph_format.first_line_indent=Cm(0)
            p.paragraph_format.keep_with_next=True
            code=output.add_paragraph();code.paragraph_format.first_line_indent=Cm(0)
            code.paragraph_format.line_spacing=1.0;code.alignment=WD_ALIGN_PARAGRAPH.LEFT
            code.paragraph_format.keep_together=True
            run=code.add_run(normalize(listing['code']))
            run.font.name='Courier New';run.font.size=Pt(11)
    buf = io.BytesIO(); output.save(buf); return buf.getvalue()
