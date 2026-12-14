"""Offline coverage of every art direction, native vectors and embedded fonts."""
import io,json,zipfile
from types import SimpleNamespace
from pathlib import Path
import pytest
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pypdf import PdfReader
from app.prototype import presentations as p
from app.prototype.presentation_templates import TEMPLATES,role_for
from app.prototype.schemas import Draft,SlideContent
from .test_presentation_rendering import image_bytes,content

@pytest.mark.parametrize('theme',[t['id'] for t in TEMPLATES])
def test_all_templates_export_editable_text_vectors_fonts_and_images(theme):
    doc=SimpleNamespace(topic='Современные технологии очистки воды',settings={'pages':10,'presentation_template':theme})
    data=content()
    for i,slide in enumerate(data['slides']):
        slide.update(lead='Чёткая цель и понятная последовательность помогают находить решения.',
                     metrics=[{'value':'3','label':'этапа: очистка, проверка и использование'},{'value':'1','label':'система контроля качества'}])
    images=[image_bytes()]*10
    pptx=p.build_pptx(doc,data,images);pdf=p.build_pdf(doc,data,images)
    p.verify_pptx(pptx,10);p.verify_pdf(pdf,10)
    deck=Presentation(io.BytesIO(pptx))
    assert any(s.shape_type==MSO_SHAPE_TYPE.FREEFORM for slide in deck.slides for s in slide.shapes)
    assert any(s.has_text_frame and s.text.strip() for slide in deck.slides for s in slide.shapes)
    with zipfile.ZipFile(io.BytesIO(pptx)) as package:
        fonts=[n for n in package.namelist() if n.startswith('ppt/fonts/')]
        assert len(fonts)>=3
        assert all(package.read(n)[34:36]==b'LP' for n in fonts)  # EOT MagicNumber0x504C
        assert b'embeddedFontLst' in package.read('ppt/presentation.xml')
    assert 'Современные технологии' in ' '.join(PdfReader(io.BytesIO(pdf)).pages[0].extract_text().split())
    assert len({role_for(i,10,doc.settings) for i in range(10)})>=8
    folder=Path('.local/presentation-review/templates');folder.mkdir(exist_ok=True,parents=True)
    (folder/(theme+'.pdf')).write_bytes(pdf)
    (folder/(theme+'.pptx')).write_bytes(pptx)


def test_template_catalog_and_previews_match_server():
    data=json.loads(Path('public/presentation-templates/catalog.json').read_text())
    native=json.loads(Path('app/prototype/assets/native-template-catalog.json').read_text())
    assert [t['id'] for t in data]==[t['id'] for t in native]
    assert data and all(theme['id'].startswith('native-') for theme in data)
    hidden={theme['id'] for theme in data if theme.get('hidden')}
    assert hidden=={'native-pitch'}
    assert len([theme for theme in data if not theme.get('hidden')])>=10
    for theme in data:
        assert theme['preview_format']=='webp' and theme['preview_count']>=8
        for page in (1,theme['preview_count']):
            preview=Path(f'public/presentation-templates/{theme["id"]}-{page}.webp')
            assert preview.is_file() and preview.stat().st_size>2000
            assert preview.read_bytes()[:4]==b'RIFF' and preview.read_bytes()[8:12]==b'WEBP'
    # The no-template card was removed: every new deck starts from a real design.
    assert Draft(topic='Экологические технологии',doc_type='presentation',anonymized=True).presentation_template=='native-mono'
    with pytest.raises(ValueError):
        Draft(topic='Экологические технологии',doc_type='presentation',anonymized=True,presentation_template='not-a-theme')


def test_compact_slide_accepts_lead_and_validated_metrics():
    value=SlideContent(title='Три этапа очистки',lead='От исходной воды к безопасному использованию',
        image_prompt='Clean water in a laboratory, sunlight',metrics=[{'value':'3','label':'этапа обработки воды'}])
    assert not value.bullets and value.metrics[0].value=='3'
    with pytest.raises(ValueError):
        SlideContent(title='Проверка',image_prompt='Laboratory photo',metrics=[{'value':'1'*25,'label':'Слишком длинное число'}])
