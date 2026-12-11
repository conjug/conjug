import json
from dataclasses import asdict, dataclass
from hashlib import sha256
from typing import Any
from uuid import UUID

from sqlalchemy import Engine, select
from sqlalchemy.orm import sessionmaker

from conjug_api.modules.linguistics.models import (
    ActiveLanguagePack,
    Language,
    LanguagePackVersion,
)
from conjug_api.modules.linguistics.pack import LanguagePack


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


def _content_digest(documents: dict[str, dict[str, Any]], attribution: str) -> str:
    canonical = json.dumps(
        {"attribution": attribution, "documents": documents},
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    return sha256(canonical.encode()).hexdigest()
