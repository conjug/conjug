import json
from hashlib import sha256
from pathlib import Path
from typing import Any, cast

import pytest
from sqlalchemy import Engine, Table, create_engine, delete, func, select
from sqlalchemy.orm import Session

from conjug_api.models import metadata
from conjug_api.modules.linguistics.__main__ import main
from conjug_api.modules.linguistics.importer import (
    LanguagePackImporter,
    LanguagePackVersionConflict,
    LanguagePackVersionNotFound,
)
from conjug_api.modules.linguistics.models import (
    ActiveLanguagePack,
    ConjugationSlot,
    InflectedForm,
    Language,
    LanguagePackVersion,
    Lexeme,
    Translation,
)
from conjug_api.modules.linguistics.pack import (
    FeatureCatalog,
    FormCatalog,
    LanguagePack,
    LexemeCatalog,
    PackManifest,
)


def language_pack(
    *,
    language: str = "es",
    version: str = "1.0.0",
    lemma: str = "hablar",
) -> LanguagePack:
    manifest = PackManifest.model_validate(
        {
            "schema_version": 1,
            "language": language,
            "version": version,
            "default_locale": "fr",
            "license": "CC-BY-4.0",
            "feature_standard": "UD-V2",
            "answer_policy": {
                "unicode_normalization": "NFC",
                "case_sensitive": False,
                "diacritics_sensitive": True,
                "whitespace": "collapse",
            },
            "sources": [
                {
                    "id": "synthetic-source",
                    "title": "Synthetic source",
                    "license": "CC-BY-4.0",
                }
            ],
            "files": {
                name: {
                    "path": "ATTRIBUTION.md" if name == "attribution" else f"{name}.json",
                    "sha256": "0" * 64,
                }
                for name in ("features", "lexemes", "forms", "attribution")
            },
        }
    )
    features = FeatureCatalog.model_validate(
        {
            "schema_version": 1,
            "features": [
                {
                    "name": "Mood",
                    "labels": {"fr": "Mode"},
                    "values": [{"id": "Ind", "labels": {"fr": "Indicatif"}}],
                }
            ],
            "slots": [
                {
                    "id": "indicative",
                    "labels": {"fr": "Indicatif"},
                    "features": {"Mood": "Ind"},
                }
            ],
            "groups": [{"id": "first-conjugation", "labels": {"fr": "Premier groupe"}}],
            "variants": [{"id": "regional", "labels": {"fr": "Régional"}}],
        }
    )
    lexemes = LexemeCatalog.model_validate(
        {
            "schema_version": 1,
            "lexemes": [
                {
                    "id": lemma,
                    "lemma": lemma,
                    "group_id": "first-conjugation",
                    "translations": {"fr": ["parler" if lemma == "hablar" else "manger"]},
                    "source_ids": ["synthetic-source"],
                }
            ],
        }
    )
    forms = FormCatalog.model_validate(
        {
            "schema_version": 1,
            "forms": [
                {
                    "lexeme_id": lemma,
                    "slot_id": "indicative",
                    "forms": [
                        {
                            "value": "hablo" if lemma == "hablar" else "como",
                            "variant_ids": ["regional"],
                        }
                    ],
                    "source_ids": ["synthetic-source"],
                }
            ],
        }
    )
    return LanguagePack(
        manifest=manifest,
        features=features,
        lexemes=lexemes,
        forms=forms,
        attribution="# Attribution\n\nSynthetic test data.\n",
    )


def target_engine(url: str = "sqlite+pysqlite:///:memory:") -> Engine:
    engine = create_engine(url)
    with engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys = ON")
    metadata.create_all(engine)
    return engine


def write_pack(directory: Path, pack: LanguagePack) -> None:
    directory.mkdir()
    documents = {
        "features": pack.features.model_dump(mode="json"),
        "lexemes": pack.lexemes.model_dump(mode="json"),
        "forms": pack.forms.model_dump(mode="json"),
    }
    manifest = pack.manifest.model_dump(mode="json")
    for name, document in documents.items():
        content = f"{json.dumps(document, ensure_ascii=False, sort_keys=True)}\n"
        (directory / f"{name}.json").write_text(content, encoding="utf-8")
        manifest["files"][name]["sha256"] = sha256(content.encode()).hexdigest()
    (directory / "ATTRIBUTION.md").write_text(pack.attribution, encoding="utf-8")
    manifest["files"]["attribution"]["sha256"] = sha256(pack.attribution.encode()).hexdigest()
    (directory / "manifest.json").write_text(
        f"{json.dumps(manifest, ensure_ascii=False, sort_keys=True)}\n",
        encoding="utf-8",
    )


def test_models_define_version_and_activation_constraints() -> None:
    version_table = cast(Table, LanguagePackVersion.__table__)
    active_table = cast(Table, ActiveLanguagePack.__table__)
    language_table = cast(Table, Language.__table__)

    assert language_table.name == "linguistics_languages"
    assert version_table.name == "linguistics_pack_versions"
    assert active_table.name == "linguistics_active_packs"
    assert {
        tuple(foreign_key.parent.name for foreign_key in constraint.elements)
        for constraint in active_table.foreign_key_constraints
    } == {("language_id",), ("language_id", "pack_version_id")}
    assert active_table.primary_key.columns.keys() == ["language_id"]


def test_import_is_inactive_and_idempotent() -> None:
    engine = target_engine()
    importer = LanguagePackImporter(engine)

    first = importer.import_pack(language_pack())
    second = importer.import_pack(language_pack())

    assert first.created is True
    assert second.created is False
    assert second.pack_version_id == first.pack_version_id
    with Session(engine) as session:
        stored = session.scalar(select(LanguagePackVersion))
        assert stored is not None
        assert stored.id.version == 7
        assert stored.manifest_document["language"] == "es"
        assert stored.lexeme_document["lexemes"][0]["lemma"] == "hablar"
        assert stored.attribution.startswith("# Attribution")
        assert len(stored.content_digest) == 64
        assert session.scalar(select(func.count()).select_from(ActiveLanguagePack)) == 0
        assert session.scalar(select(func.count()).select_from(ConjugationSlot)) == 1
        assert session.scalar(select(func.count()).select_from(Lexeme)) == 1
        assert session.scalar(select(func.count()).select_from(Translation)) == 1
        assert session.scalar(select(func.count()).select_from(InflectedForm)) == 1
    engine.dispose()


def test_import_rejects_changed_content_for_an_existing_version() -> None:
    engine = target_engine()
    importer = LanguagePackImporter(engine)
    importer.import_pack(language_pack())

    with pytest.raises(LanguagePackVersionConflict):
        importer.import_pack(language_pack(lemma="comer"))

    with Session(engine) as session:
        stored = session.scalar(select(LanguagePackVersion))
        assert stored is not None
        assert stored.lexeme_document["lexemes"][0]["lemma"] == "hablar"
        assert session.scalar(select(func.count()).select_from(LanguagePackVersion)) == 1
    engine.dispose()


def test_reimport_backfills_a_snapshot_without_a_read_model() -> None:
    engine = target_engine()
    importer = LanguagePackImporter(engine)
    importer.import_pack(language_pack())
    with Session(engine) as session, session.begin():
        session.execute(delete(InflectedForm))
        session.execute(delete(Translation))
        session.execute(delete(Lexeme))
        session.execute(delete(ConjugationSlot))

    result = importer.import_pack(language_pack())

    assert result.created is False
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(ConjugationSlot)) == 1
        assert session.scalar(select(func.count()).select_from(Lexeme)) == 1
        assert session.scalar(select(func.count()).select_from(Translation)) == 1
        assert session.scalar(select(func.count()).select_from(InflectedForm)) == 1
    engine.dispose()


def test_activation_switches_versions_atomically_and_is_idempotent() -> None:
    engine = target_engine()
    importer = LanguagePackImporter(engine)
    first = importer.import_pack(language_pack())
    second = importer.import_pack(language_pack(version="2.0.0"))

    first_activation = importer.activate("es", "1.0.0")
    repeated_activation = importer.activate("es", "1.0.0")
    second_activation = importer.activate("es", "2.0.0")

    assert first_activation.changed is True
    assert repeated_activation.changed is False
    assert second_activation.changed is True
    assert first.pack_version_id != second.pack_version_id
    with Session(engine) as session:
        active = session.scalar(select(ActiveLanguagePack))
        assert active is not None
        assert active.pack_version_id == second.pack_version_id
        assert session.scalar(select(func.count()).select_from(ActiveLanguagePack)) == 1
    engine.dispose()


def test_activation_rejects_unknown_versions() -> None:
    engine = target_engine()

    with pytest.raises(LanguagePackVersionNotFound):
        LanguagePackImporter(engine).activate("es", "1.0.0")

    engine.dispose()


def test_cli_imports_then_activates_a_pack(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    database_path = tmp_path / "linguistics.sqlite"
    engine = target_engine(f"sqlite+pysqlite:///{database_path}")
    engine.dispose()
    directory = tmp_path / "pack"
    write_pack(directory, language_pack())
    monkeypatch.setenv("CONJUG_DATABASE_URL", f"sqlite+pysqlite:///{database_path}")

    import_exit_code = main(["import", str(directory)])
    import_output: dict[str, Any] = json.loads(capsys.readouterr().out)
    activate_exit_code = main(["activate", "es", "1.0.0"])
    activate_output: dict[str, Any] = json.loads(capsys.readouterr().out)

    assert import_exit_code == 0
    assert import_output["created"] is True
    assert import_output["language"] == "es"
    assert activate_exit_code == 0
    assert activate_output["changed"] is True
    assert activate_output["version"] == "1.0.0"


def test_cli_reports_invalid_database_configuration(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("CONJUG_DATABASE_URL", "invalid")

    exit_code = main(["activate", "es", "1.0.0"])

    assert exit_code == 2
    assert json.loads(capsys.readouterr().out) == {"error": "configuration_invalid"}
