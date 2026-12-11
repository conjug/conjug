import argparse
import json
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy import Engine, create_engine
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from conjug_api.config import Settings
from conjug_api.modules.linguistics.importer import (
    LanguagePackImporter,
    LanguagePackVersionConflict,
    LanguagePackVersionNotFound,
)
from conjug_api.modules.linguistics.pack import (
    LanguagePackLoader,
    LanguagePackValidationError,
    language_pack_schemas,
)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command", required=True)
    validate_parser = subparsers.add_parser("validate")
    validate_parser.add_argument("directory", type=Path)
    schema_parser = subparsers.add_parser("schema")
    schema_parser.add_argument("directory", type=Path)
    import_parser = subparsers.add_parser("import")
    import_parser.add_argument("directory", type=Path)
    activate_parser = subparsers.add_parser("activate")
    activate_parser.add_argument("language")
    activate_parser.add_argument("version")
    arguments = parser.parse_args(argv)

    if arguments.command == "schema":
        _write_schemas(arguments.directory)
        return 0
    if arguments.command == "validate":
        return _validate(arguments.directory)
    if arguments.command == "import":
        return _import(arguments.directory)
    return _activate(arguments.language, arguments.version)


def _validate(directory: Path) -> int:
    try:
        pack = LanguagePackLoader().load(directory)
    except LanguagePackValidationError as error:
        _write_validation_error(error)
        return 2
    _write_json(
        {
            "valid": True,
            "language": pack.manifest.language,
            "version": pack.manifest.version,
            "counts": {
                "features": len(pack.features.features),
                "slots": len(pack.features.slots),
                "lexemes": len(pack.lexemes.lexemes),
                "forms": len(pack.forms.forms),
            },
            "issues": [],
        }
    )
    return 0


def _import(directory: Path) -> int:
    try:
        pack = LanguagePackLoader().load(directory)
    except LanguagePackValidationError as error:
        _write_validation_error(error)
        return 2

    engine = _create_database_engine()
    if engine is None:
        return 2
    try:
        result = LanguagePackImporter(engine).import_pack(pack)
    except LanguagePackVersionConflict:
        _write_error("pack_version_conflict")
        return 2
    except IntegrityError:
        _write_error("database_write_failed")
        return 2
    except SQLAlchemyError:
        _write_error("database_unavailable")
        return 2
    finally:
        engine.dispose()

    _write_json(result.as_dict())
    return 0


def _activate(language: str, version: str) -> int:
    engine = _create_database_engine()
    if engine is None:
        return 2
    try:
        result = LanguagePackImporter(engine).activate(language, version)
    except LanguagePackVersionNotFound:
        _write_error("pack_version_not_found")
        return 2
    except IntegrityError:
        _write_error("database_write_failed")
        return 2
    except SQLAlchemyError:
        _write_error("database_unavailable")
        return 2
    finally:
        engine.dispose()

    _write_json(result.as_dict())
    return 0


def _write_schemas(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for name, schema in language_pack_schemas().items():
        path = directory / f"{name}.schema.json"
        path.write_text(
            f"{json.dumps(schema, indent=2, sort_keys=True, ensure_ascii=False)}\n",
            encoding="utf-8",
        )


def _create_database_engine() -> Engine | None:
    try:
        database_url = Settings().database_url
        return create_engine(database_url, pool_pre_ping=True)
    except ValidationError, SQLAlchemyError:
        _write_error("configuration_invalid")
        return None


def _write_validation_error(error: LanguagePackValidationError) -> None:
    _write_json(
        {
            "valid": False,
            "issues": [asdict(issue) for issue in error.issues],
        }
    )


def _write_error(code: str) -> None:
    _write_json({"error": code})


def _write_json(payload: dict[str, object]) -> None:
    print(json.dumps(payload, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    raise SystemExit(main())
