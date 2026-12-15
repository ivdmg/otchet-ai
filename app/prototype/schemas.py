from typing import Literal
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator
import re


class Input(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Credentials(Input):
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)


class ProfileInput(Input):
    name: str = Field(default="", max_length=80)
    title_defaults: dict[str, str] = Field(default_factory=dict, max_length=12)
    # Either a curated preset ("preset:fox") or a small client-cropped image.
    avatar: str = Field(default="", max_length=20000)

    @field_validator("title_defaults")
    @classmethod
    def validate_defaults(cls, value):
        allowed = {"university", "faculty", "department", "specialty", "city", "course", "group", "studentName", "supervisor"}
        if set(value) - allowed or any(len(v) > 300 for v in value.values()):
            raise ValueError("invalid_title_defaults")
        return value

    @field_validator("avatar")
    @classmethod
    def validate_avatar(cls, value):
        value = value.strip()
        if not value:
            return ""
        if re.fullmatch(r"preset:[a-z]{2,20}", value):
            return value
        if re.fullmatch(r"data:image/(?:png|jpeg|webp);base64,[A-Za-z0-9+/=]{40,}", value):
            return value
        raise ValueError("invalid_avatar")


class Register(Credentials):
    name: str = Field(default="", max_length=80)
    referral_code: str | None = Field(None, max_length=64)


class TokenInput(Input):
    token: str = Field(min_length=20, max_length=128)


class Reset(TokenInput):
    password: str = Field(min_length=12, max_length=128)


class EmailInput(Input):
    email: EmailStr


def safe_text(v):
    if any(ord(x) < 32 for x in v) or re.search(r'@|https?://|\+?\d[\d ()-]{8,}\d', v):
        raise ValueError('Only anonymized educational topics; no contacts, URLs or control characters')
    return v.strip()


class Draft(Input):
    topic: str = Field(min_length=8, max_length=400)
    doc_type: Literal['abstract', 'coursework', 'vkr', 'presentation'] = 'abstract'
    anonymized: Literal[True]
    pages: int = Field(default=10, ge=1, strict=True)
    chapters: int = Field(default=2, ge=0, le=3, strict=True)
    subject: str = Field(default='', max_length=200)
    notes: str = Field(default='', max_length=4000)
    include_materials: bool = Field(default=False, strict=True)
    include_speech: bool = Field(default=False, strict=True)
    image_style: Literal['realistic', 'cartoon', 'graphic'] = 'realistic'
    presentation_template: str = 'native-mono'
    # Server-set cap when the image provider quota cannot cover every planned frame.
    image_limit: int = Field(default=-1, ge=-1, le=100, strict=True)
    input_version: str = 'personal-2026-11-v2'
    _safe = field_validator('topic')(safe_text)

    @model_validator(mode='after')
    def valid_volume(self):
        from .catalog import CATALOG, VERSION
        from .layout import minimum_pages
        if self.include_speech and self.doc_type != 'presentation':
            raise ValueError('invalid_presentation_settings')
        if self.doc_type == 'presentation':
            from .presentation_templates import BY_ID
            from .native_presentations import is_native
            if self.presentation_template != 'auto' and self.presentation_template not in BY_ID and not is_native(self.model_dump()):
                raise ValueError('unknown_presentation_template')
            if not 10 <= self.pages <= 30 or self.include_materials or self.input_version != VERSION:
                raise ValueError('invalid_presentation_settings')
            return self
        if self.chapters not in (2,3):
            raise ValueError('invalid_chapter_count')
        if not minimum_pages(self.chapters) <= self.pages <= CATALOG[self.doc_type]['max_pages'] or self.input_version != VERSION:
            raise ValueError('invalid_catalog_volume_or_version')
        return self


class Chapter(Input):
    title: str = Field(min_length=3, max_length=160)
    sections: list[str] = Field(min_length=1, max_length=4)
    _safe = field_validator('title')(safe_text)


class Plan(Input):
    chapters: list[Chapter] = Field(min_length=2, max_length=3)

    @model_validator(mode='after')
    def check(self):
        headings = [s for c in self.chapters for s in c.sections]
        if any(not 3 <= len(s.strip()) <= 160 for s in headings) or len(set(headings)) != len(headings):
            raise ValueError('invalid_or_duplicate_headings')
        for s in headings: safe_text(s)
        return self


class Buy(Input):
    method: Literal['cash', 'bonus']
    approval_hash: str = Field(min_length=64, max_length=64)


class MaterialOptions(Input):
    include_materials: bool | None = Field(default=None, strict=True)
    include_speech: bool | None = Field(default=None, strict=True)


class PresentationSlide(Input):
    title: str = Field(min_length=3, max_length=120)
    subtitle: str = Field(default='', max_length=180)
    purpose: str = Field(default='', max_length=220)
    _safe_title = field_validator('title')(safe_text)


class PresentationPlan(Input):
    slides: list[PresentationSlide] = Field(min_length=10, max_length=30)

    @model_validator(mode='after')
    def unique_titles(self):
        titles = [s.title.strip().casefold() for s in self.slides]
        if len(set(titles)) != len(titles):
            raise ValueError('duplicate_slide_titles')
        return self


class SlideMetric(Input):
    value: str = Field(min_length=1,max_length=24)
    label: str = Field(min_length=3,max_length=80)


class SlideContent(Input):
    title: str = Field(min_length=3, max_length=120)
    subtitle: str = Field(default='', max_length=180)
    bullets: list[str] = Field(default_factory=list, max_length=4)
    image_prompt: str = Field(min_length=12, max_length=600)
    notes: str = Field(default='', max_length=600)
    eyebrow: str = Field(default='',max_length=40)
    lead: str = Field(default='',max_length=240)
    metrics: list['SlideMetric'] = Field(default_factory=list,max_length=2)

    @model_validator(mode='after')
    def readable(self):
        if any(not isinstance(b, str) or not 3 <= len(b.strip()) <= 180 for b in self.bullets):
            raise ValueError('invalid_slide_bullets')
        values = [self.title, self.subtitle, self.image_prompt, self.notes, self.lead, self.eyebrow, *self.bullets,
                  *[value for metric in self.metrics for value in (metric.value,metric.label)]]
        if any(any(ord(c) < 32 and c not in '\n\t' for c in value) for value in values):
            raise ValueError('invalid_slide_characters')
        return self


class NativeSlideContent(Input):
    """Card content only; layout, geometry and typography never come from the model."""
    content: dict = Field(default_factory=dict)
    image: str = Field(default='', max_length=4000)
    notes: str = Field(default='', max_length=4000)

    @model_validator(mode='after')
    def checked(self):
        def strings(value):
            if isinstance(value, str):
                yield value
            elif isinstance(value, dict):
                for key, child in value.items():
                    yield str(key)
                    yield from strings(child)
            elif isinstance(value, list):
                for child in value:
                    yield from strings(child)
        if any(ord(c) < 32 and c not in '\n\t' for value in [*strings(self.content), self.image, self.notes] for c in value):
            raise ValueError('invalid_slide_characters')
        return self


def validate_plan(value, doc_type, pages=None):
    model = PresentationPlan if doc_type == 'presentation' else Plan
    result = model.model_validate(value).model_dump()
    if doc_type == 'presentation' and pages is not None and len(result['slides']) != pages:
        raise ValueError('slide_count_mismatch')
    return result
