import json
from dataclasses import asdict, dataclass
from hashlib import sha256
from typing import Any
from uuid import UUID

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session, sessionmaker

from conjug_api.modules.linguistics.models import (
    ActiveLanguagePack,
    ConjugationSlot,
    InflectedForm,
    Language,
    LanguagePackVersion,
    Lexeme,
    Translation,
)
from conjug_api.modules.linguistics.pack import LanguagePack
from conjug_api.modules.linguistics.search import normalize_search_term


class LanguagePackVersionConflict(RuntimeError):
    pass


class LanguagePackVersionNotFound(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class ImportResult:
    language: str
    version: str
    pack_version_id: UUID
    created: bool

    def as_dict(self) -> dict[str, object]:
        result = asdict(self)
        result["pack_version_id"] = str(self.pack_version_id)
        return result


@dataclass(frozen=True, slots=True)
class ActivationResult:
    language: str
    version: str
    pack_version_id: UUID
    changed: bool

    def as_dict(self) -> dict[str, object]:
        result = asdict(self)
        result["pack_version_id"] = str(self.pack_version_id)
        return result


class LanguagePackImporter:
    def __init__(self, engine: Engine) -> None:
        self._sessions = sessionmaker(bind=engine, expire_on_commit=False)

    def import_pack(self, pack: LanguagePack) -> ImportResult:
        documents = _pack_documents(pack)
        content_digest = _content_digest(documents, pack.attribution)
        with self._sessions.begin() as session:
            language = session.scalar(
                select(Language).where(Language.tag == pack.manifest.language)
            )
            if language is None:
                language = Language(tag=pack.manifest.language)
                session.add(language)
                session.flush()

            existing = session.scalar(
                select(LanguagePackVersion).where(
                    LanguagePackVersion.language_id == language.id,
                    LanguagePackVersion.version == pack.manifest.version,
                )
            )
            if existing is not None:
                if existing.content_digest != content_digest:
                    raise LanguagePackVersionConflict
                materialized_lexeme = session.scalar(
                    select(Lexeme.id).where(Lexeme.pack_version_id == existing.id).limit(1)
                )
                if materialized_lexeme is None:
                    _materialize_pack(session, existing.id, pack)
                return ImportResult(
                    language=language.tag,
                    version=existing.version,
                    pack_version_id=existing.id,
                    created=False,
                )

            pack_version = LanguagePackVersion(
                language_id=language.id,
                version=pack.manifest.version,
                schema_version=pack.manifest.schema_version,
                content_digest=content_digest,
                manifest_document=documents["manifest"],
                feature_document=documents["features"],
                lexeme_document=documents["lexemes"],
                form_document=documents["forms"],
                attribution=pack.attribution,
            )
            session.add(pack_version)
            session.flush()
            _materialize_pack(session, pack_version.id, pack)
            return ImportResult(
                language=language.tag,
                version=pack_version.version,
                pack_version_id=pack_version.id,
                created=True,
            )

    def activate(self, language_tag: str, version: str) -> ActivationResult:
        with self._sessions.begin() as session:
            pack_version = session.scalar(
                select(LanguagePackVersion)
                .join(Language, Language.id == LanguagePackVersion.language_id)
                .where(
                    Language.tag == language_tag,
                    LanguagePackVersion.version == version,
                )
            )
            if pack_version is None:
                raise LanguagePackVersionNotFound

            active = session.get(ActiveLanguagePack, pack_version.language_id)
            changed = active is None or active.pack_version_id != pack_version.id
            if active is None:
                session.add(
                    ActiveLanguagePack(
                        language_id=pack_version.language_id,
                        pack_version_id=pack_version.id,
                    )
                )
            elif changed:
                active.pack_version_id = pack_version.id

            return ActivationResult(
                language=language_tag,
                version=pack_version.version,
                pack_version_id=pack_version.id,
                changed=changed,
            )


def _pack_documents(pack: LanguagePack) -> dict[str, dict[str, Any]]:
    return {
        "manifest": pack.manifest.model_dump(mode="json"),
        "features": pack.features.model_dump(mode="json"),
        "lexemes": pack.lexemes.model_dump(mode="json"),
        "forms": pack.forms.model_dump(mode="json"),
    }


def _materialize_pack(session: Session, pack_version_id: UUID, pack: LanguagePack) -> None:
    groups = {group.id: group.labels for group in pack.features.groups}
    variants = {variant.id: variant.labels for variant in pack.features.variants}

    slots = {
        definition.id: ConjugationSlot(
            pack_version_id=pack_version_id,
            identifier=definition.id,
            position=position,
            labels=dict(definition.labels),
            features=dict(definition.features),
        )
        for position, definition in enumerate(pack.features.slots)
    }
    session.add_all(slots.values())
    session.flush()

    lexemes = {
        definition.id: Lexeme(
            pack_version_id=pack_version_id,
            identifier=definition.id,
            lemma=definition.lemma,
            lemma_key=normalize_search_term(definition.lemma),
            group_identifier=definition.group_id,
            group_labels=(
                dict(groups[definition.group_id]) if definition.group_id is not None else None
            ),
            source_ids=list(definition.source_ids),
            position=position,
        )
        for position, definition in enumerate(pack.lexemes.lexemes)
    }
    session.add_all(lexemes.values())
    session.flush()

    translations: list[Translation] = []
    for lexeme_definition in pack.lexemes.lexemes:
        position = 0
        for locale, values in lexeme_definition.translations.items():
            for value in values:
                translations.append(
                    Translation(
                        pack_version_id=pack_version_id,
                        lexeme_id=lexemes[lexeme_definition.id].id,
                        locale=locale,
                        value=value,
                        search_key=normalize_search_term(value),
                        position=position,
                    )
                )
                position += 1
    session.add_all(translations)

    forms: list[InflectedForm] = []
    position = 0
    for form_definition in pack.forms.forms:
        for surface in form_definition.forms:
            forms.append(
                InflectedForm(
                    pack_version_id=pack_version_id,
                    lexeme_id=lexemes[form_definition.lexeme_id].id,
                    slot_id=slots[form_definition.slot_id].id,
                    value=surface.value,
                    search_key=normalize_search_term(surface.value),
                    variant_ids=list(surface.variant_ids),
                    variant_labels={
                        variant_id: dict(variants[variant_id]) for variant_id in surface.variant_ids
                    },
                    source_ids=list(form_definition.source_ids),
                    position=position,
                )
            )
            position += 1
    session.add_all(forms)


def _content_digest(documents: dict[str, dict[str, Any]], attribution: str) -> str:
    canonical = json.dumps(
        {"attribution": attribution, "documents": documents},
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    return sha256(canonical.encode()).hexdigest()
