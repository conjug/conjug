import argparse
import json
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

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
    arguments = parser.parse_args(argv)

    if arguments.command == "schema":
        _write_schemas(arguments.directory)
        return 0
    return _validate(arguments.directory)


def _validate(directory: Path) -> int:
    try:
        pack = LanguagePackLoader().load(directory)
    except LanguagePackValidationError as error:
        _write_json(
            {
                "valid": False,
                "issues": [asdict(issue) for issue in error.issues],
            }
        )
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


def _write_schemas(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for name, schema in language_pack_schemas().items():
        path = directory / f"{name}.schema.json"
        path.write_text(
            f"{json.dumps(schema, indent=2, sort_keys=True, ensure_ascii=False)}\n",
            encoding="utf-8",
        )


def _write_json(payload: dict[str, object]) -> None:
    print(json.dumps(payload, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    raise SystemExit(main())
