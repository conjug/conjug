from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from conjug_api.modules.linguistics.pack import LanguageTag


class ApiModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LexemeSearchQuery(ApiModel):
    q: str = Field(min_length=1, max_length=500)
    locale: LanguageTag | None = None
    limit: int = Field(default=20, ge=1, le=100)


class TranslationResponse(ApiModel):
    locale: str
    value: str


class ActiveLanguageResponse(ApiModel):
    tag: str
    pack_version: str


class ActiveLanguagesResponse(ApiModel):
    languages: tuple[ActiveLanguageResponse, ...]


class LexemeSummaryResponse(ApiModel):
    identifier: str
    lemma: str
    group_identifier: str | None
    group_labels: dict[str, Any] | None
    source_ids: tuple[str, ...]
    translations: tuple[TranslationResponse, ...]


class LexemeSearchResponse(ApiModel):
    language: str
    query: str
    results: tuple[LexemeSummaryResponse, ...]


class LexemeIndexEntryResponse(ApiModel):
    identifier: str
    lemma: str


class LexemeIndexResponse(ApiModel):
    language: str
    lexemes: tuple[LexemeIndexEntryResponse, ...]


class FormResponse(ApiModel):
    value: str
    slot_identifier: str
    slot_labels: dict[str, Any]
    features: dict[str, Any]
    variant_ids: tuple[str, ...]
    variant_labels: dict[str, Any]
    source_ids: tuple[str, ...]


class LexemeResponse(LexemeSummaryResponse):
    forms: tuple[FormResponse, ...]
