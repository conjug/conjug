import argparse
import json
import os
from collections.abc import Sequence

from sqlalchemy import Engine, create_engine
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from conjug_api.migration.importer import LegacyImporter
from conjug_api.migration.legacy import LegacyAnalyzer, LegacySchemaError


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    arguments = parser.parse_args(argv)
    source_url = os.getenv("CONJUG_LEGACY_DATABASE_URL")
    if not source_url:
        _write_error("missing_source_url")
        return 2

    source_engine: Engine | None = None
    try:
        source_engine = create_engine(source_url, pool_pre_ping=True)
        snapshot = LegacyAnalyzer(source_engine).snapshot()
    except LegacySchemaError:
        _write_error("invalid_source_schema")
        return 2
    except SQLAlchemyError:
        _write_error("source_unavailable")
        return 2
    finally:
        if source_engine is not None:
            source_engine.dispose()

    if not arguments.write or not snapshot.report.ready:
        _write_json(snapshot.report.as_dict())
        return 0 if snapshot.report.ready else 2

    target_url = os.getenv("CONJUG_DATABASE_URL")
    if not target_url:
        _write_error("missing_target_url")
        return 2

    target_engine: Engine | None = None
    try:
        target_engine = create_engine(target_url, pool_pre_ping=True)
        result = LegacyImporter(target_engine).import_snapshot(snapshot)
    except IntegrityError:
        _write_error("target_write_failed")
        return 2
    except SQLAlchemyError:
        _write_error("target_unavailable")
        return 2
    finally:
        if target_engine is not None:
            target_engine.dispose()

    _write_json(result.as_dict(snapshot.report))
    return 0 if result.ready else 2


def _write_error(code: str) -> None:
    _write_json(
        {
            "schema_version": 1,
            "ready": False,
            "counts": None,
            "issues": [{"code": code, "legacy_user_ids": []}],
        }
    )


def _write_json(report: dict[str, object]) -> None:
    print(json.dumps(report, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    raise SystemExit(main())
