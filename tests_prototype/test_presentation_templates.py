"""Template catalogue, theme picker defaults and the legacy free-form fallback."""
import io
import json
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pypdf import PdfReader

from app.prototype import native_presentations as native
from app.prototype import presentations as p
from app.prototype.presentation_templates import TEMPLATES, role_for
from app.prototype.schemas import Draft, SlideContent
from .test_presentation_rendering import content, image_bytes


def test_template_catalogue_matches_server_and_previews_exist():
    public = json.loads(Path('public/presentation-templates/catalog.json').read_text())
    server = json.loads(Path('app/prototype/assets/native-template-catalog.json').read_text())
    assert public == server == native.catalog()
    assert len(public) == len(native.THEMES) == 11
    assert all(theme['id'].startswith('native-') for theme in public)
    assert not any(theme.get('hidden') for theme in public)
    for theme in public:
        assert theme['preview_format'] == 'webp' and theme['preview_count'] == native.PREVIEW_SLIDES
        for page in (1, theme['preview_count']):
            preview = Path(f'public/presentation-templates/{theme["id"]}-{page}.webp')
            assert preview.is_file() and preview.stat().st_size > 2000
            assert preview.read_bytes()[:4] == b'RIFF' and preview.read_bytes()[8:12] == b'WEBP'
    # There is no "no template" card: every new deck starts from a design.
    assert Draft(topic='Экологические технологии', doc_type='presentation',
                 anonymized=True).presentation_template == 'native-mono'
    with pytest.raises(ValueError):
        Draft(topic='Экологические технологии', doc_type='presentation',
              anonymized=True, presentation_template='not-a-theme')


def test_legacy_free_form_designer_still_exports_editable_deck():
    theme = TEMPLATES[0]['id']
    doc = SimpleNamespace(topic='Современные технологии очистки воды',
                          settings={'pages': 10, 'presentation_template': theme})
    data = content()
    for slide in data['slides']:
        slide.update(lead='Чёткая цель и понятная последовательность помогают находить решения.',
                     metrics=[{'value': '3', 'label': 'этапа: очистка, проверка и использование'},
                              {'value': '1', 'label': 'система контроля качества'}])
    images = [image_bytes()] * 10
    pptx = p.build_pptx(doc, data, images)
    pdf = p.build_pdf(doc, data, images)
    p.verify_pptx(pptx, 10)
    p.verify_pdf(pdf, 10)
    deck = Presentation(io.BytesIO(pptx))
    assert any(s.shape_type == MSO_SHAPE_TYPE.FREEFORM for slide in deck.slides for s in slide.shapes)
    with zipfile.ZipFile(io.BytesIO(pptx)) as package:
        fonts = [n for n in package.namelist() if n.startswith('ppt/fonts/')]
        assert len(fonts) >= 3
        assert b'embeddedFontLst' in package.read('ppt/presentation.xml')
    assert 'Современные технологии' in ' '.join(PdfReader(io.BytesIO(pdf)).pages[0].extract_text().split())
    assert len({role_for(i, 10, doc.settings) for i in range(10)}) >= 8


def test_compact_slide_accepts_lead_and_validated_metrics():
    value = SlideContent(title='Три этапа очистки', lead='От исходной воды к безопасному использованию',
                         image_prompt='Clean water in a laboratory, sunlight',
                         metrics=[{'value': '3', 'label': 'этапа обработки воды'}])
    assert not value.bullets and value.metrics[0].value == '3'
    with pytest.raises(ValueError):
        SlideContent(title='Проверка', image_prompt='Laboratory photo',
                     metrics=[{'value': '1' * 25, 'label': 'Слишком длинное число'}])
