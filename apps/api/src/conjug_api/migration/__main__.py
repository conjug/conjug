import json
import os

from sqlalchemy import Engine, create_engine
from sqlalchemy.exc import SQLAlchemyError

from conjug_api.migration.legacy import LegacyAnalyzer, LegacySchemaError


def main() -> int:
    source_url = os.getenv("CONJUG_LEGACY_DATABASE_URL")
    if not source_url:
        _write_error("missing_source_url")
        return 2

    engine: Engine | None = None
    try:
        engine = create_engine(source_url, pool_pre_ping=True)
        report = LegacyAnalyzer(engine).analyze()
    except LegacySchemaError:
        _write_error("invalid_source_schema")
        return 2
    except SQLAlchemyError:
        _write_error("source_unavailable")
        return 2
    finally:
        if engine is not None:
            engine.dispose()

    print(json.dumps(report.as_dict(), sort_keys=True, separators=(",", ":")))
    return 0 if report.ready else 2


def _write_error(code: str) -> None:
    print(
        json.dumps(
            {
                "schema_version": 1,
                "ready": False,
                "counts": None,
                "issues": [{"code": code, "legacy_user_ids": []}],
            },
            sort_keys=True,
            separators=(",", ":"),
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())
