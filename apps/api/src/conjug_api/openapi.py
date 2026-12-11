import argparse
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any, cast

from conjug_api.app import create_app
from conjug_api.config import Settings
from conjug_api.infrastructure.database import Database


def openapi_schema() -> dict[str, Any]:
    settings = Settings(
        environment="test",
        database_url="sqlite+pysqlite:///:memory:",
        valkey_url="redis://unused/0",
    )
    database = Database(settings.database_url)
    try:
        schema = cast(dict[str, Any], create_app(settings, database=database).spec)
        schema.pop("servers", None)
        return schema
    finally:
        database.dispose()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    arguments = parser.parse_args(argv)
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(
        f"{json.dumps(openapi_schema(), indent=2, sort_keys=True, ensure_ascii=False)}\n",
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
