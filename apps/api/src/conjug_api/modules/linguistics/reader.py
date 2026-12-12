from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import Engine, Select, case, exists, or_, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.sql.elements import ColumnElement

from conjug_api.modules.linguistics.models import (
    ActiveLanguagePack,
    ConjugationSlot,
    InflectedForm,
    Language,
    LanguagePackVersion,
    Lexeme,
    Translation,
)
from conjug_api.modules.linguistics.search import normalize_search_term


@dataclass(frozen=True, slots=True)
class TranslationView:
    locale: str
    value: str


@dataclass(frozen=True, slots=True)
class ActiveLanguageView:
    tag: str
    pack_version: str


@dataclass(frozen=True, slots=True)
class DictionarySummary:
    identifier: str
    lemma: str
    group_identifier: str | None
    group_labels: dict[str, Any] | None
    source_ids: tuple[str, ...]
    translations: tuple[TranslationView, ...]


@dataclass(frozen=True, slots=True)
class FormView:
    value: str
    slot_identifier: str
    slot_labels: dict[str, Any]
    features: dict[str, Any]
    variant_ids: tuple[str, ...]
    variant_labels: dict[str, Any]
    source_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class DictionaryEntry:
    identifier: str
    lemma: str
    group_identifier: str | None
    group_labels: dict[str, Any] | None
    source_ids: tuple[str, ...]
    translations: tuple[TranslationView, ...]
    forms: tuple[FormView, ...]


@dataclass(frozen=True, slots=True)
class LexemeIndexEntry:
    identifier: str
    lemma: str


class LinguisticReader:
    def __init__(self, engine: Engine) -> None:
        self._sessions = sessionmaker(bind=engine)

    def active_languages(self) -> tuple[ActiveLanguageView, ...]:
        with self._sessions() as session:
            rows = session.execute(
                select(Language.tag, LanguagePackVersion.version)
                .join(ActiveLanguagePack, ActiveLanguagePack.language_id == Language.id)
                .join(
                    LanguagePackVersion,
                    LanguagePackVersion.id == ActiveLanguagePack.pack_version_id,
                )
                .order_by(Language.tag)
            )
            return tuple(
                ActiveLanguageView(tag=tag, pack_version=pack_version) for tag, pack_version in rows
            )

    def is_active(self, language_tag: str) -> bool:
        with self._sessions() as session:
            return session.scalar(_active_pack_query(language_tag)) is not None

    def lexeme_index(self, language_tag: str) -> tuple[LexemeIndexEntry, ...] | None:
        with self._sessions() as session:
            pack_version_id = session.scalar(_active_pack_query(language_tag))
            if pack_version_id is None:
                return None
            rows = session.execute(
                select(Lexeme.identifier, Lexeme.lemma)
                .where(Lexeme.pack_version_id == pack_version_id)
                .order_by(Lexeme.lemma_key, Lexeme.identifier)
            )
            return tuple(
                LexemeIndexEntry(identifier=identifier, lemma=lemma) for identifier, lemma in rows
            )

    def search(
        self,
        language_tag: str,
        query: str,
        *,
        locale: str | None = None,
        limit: int = 20,
    ) -> tuple[DictionarySummary, ...]:
        if not 1 <= limit <= 100:
            raise ValueError("Search limit must be between 1 and 100.")
        search_key = normalize_search_term(query)
        if not search_key:
            return ()

        with self._sessions() as session:
            pack_version_id = session.scalar(_active_pack_query(language_tag))
            if pack_version_id is None:
                return ()

            translation_prefix = _translation_match(
                pack_version_id, search_key, locale, exact=False
            )
            translation_exact = _translation_match(pack_version_id, search_key, locale, exact=True)
            lexemes = tuple(
                session.scalars(
                    select(Lexeme)
                    .where(
                        Lexeme.pack_version_id == pack_version_id,
                        or_(
                            Lexeme.lemma_key.startswith(search_key, autoescape=True),
                            translation_prefix,
                        ),
                    )
                    .order_by(
                        case(
                            (Lexeme.lemma_key == search_key, 0),
                            (translation_exact, 1),
                            else_=2,
                        ),
                        Lexeme.lemma_key,
                        Lexeme.identifier,
                    )
                    .limit(limit)
                )
            )
            translations = _translations_by_lexeme(session, lexemes)
            return tuple(
                DictionarySummary(
                    identifier=lexeme.identifier,
                    lemma=lexeme.lemma,
                    group_identifier=lexeme.group_identifier,
                    group_labels=lexeme.group_labels,
                    source_ids=tuple(lexeme.source_ids),
                    translations=translations.get(lexeme.id, ()),
                )
                for lexeme in lexemes
            )

    def get(self, language_tag: str, identifier: str) -> DictionaryEntry | None:
        with self._sessions() as session:
            pack_version_id = session.scalar(_active_pack_query(language_tag))
            if pack_version_id is None:
                return None
            lexeme = session.scalar(
                select(Lexeme).where(
                    Lexeme.pack_version_id == pack_version_id,
                    Lexeme.identifier == identifier,
                )
            )
            if lexeme is None:
                return None

            translations = _translations_by_lexeme(session, (lexeme,))[lexeme.id]
            form_rows = session.execute(
                select(InflectedForm, ConjugationSlot)
                .join(
                    ConjugationSlot,
                    ConjugationSlot.id == InflectedForm.slot_id,
                )
                .where(InflectedForm.lexeme_id == lexeme.id)
                .order_by(ConjugationSlot.position, InflectedForm.position)
            )
            forms = tuple(
                FormView(
                    value=form.value,
                    slot_identifier=slot.identifier,
                    slot_labels=slot.labels,
                    features=slot.features,
                    variant_ids=tuple(form.variant_ids),
                    variant_labels=form.variant_labels,
                    source_ids=tuple(form.source_ids),
                )
                for form, slot in form_rows
            )
            return DictionaryEntry(
                identifier=lexeme.identifier,
                lemma=lexeme.lemma,
                group_identifier=lexeme.group_identifier,
                group_labels=lexeme.group_labels,
                source_ids=tuple(lexeme.source_ids),
                translations=translations,
                forms=forms,
            )


def _active_pack_query(language_tag: str) -> Select[UUID]:
    return (
        select(ActiveLanguagePack.pack_version_id)
        .join(Language, Language.id == ActiveLanguagePack.language_id)
        .where(Language.tag == language_tag)
    )


def _translation_match(
    pack_version_id: UUID,
    search_key: str,
    locale: str | None,
    *,
    exact: bool,
) -> ColumnElement[bool]:
    conditions = [
        Translation.pack_version_id == pack_version_id,
        Translation.lexeme_id == Lexeme.id,
        (
            Translation.search_key == search_key
            if exact
            else Translation.search_key.startswith(search_key, autoescape=True)
        ),
    ]
    if locale is not None:
        conditions.append(Translation.locale == locale)
    return exists(select(Translation.id).where(*conditions))


def _translations_by_lexeme(
    session: Session,
    lexemes: tuple[Lexeme, ...],
) -> dict[UUID, tuple[TranslationView, ...]]:
    if not lexemes:
        return {}
    grouped: dict[UUID, list[TranslationView]] = {lexeme.id: [] for lexeme in lexemes}
    translations = session.scalars(
        select(Translation)
        .where(Translation.lexeme_id.in_(grouped))
        .order_by(Translation.lexeme_id, Translation.position)
    )
    for translation in translations:
        grouped[translation.lexeme_id].append(
            TranslationView(locale=translation.locale, value=translation.value)
        )
    return {identifier: tuple(values) for identifier, values in grouped.items()}
