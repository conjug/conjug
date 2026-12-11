import json
from pathlib import Path

from conjug_api.openapi import main, openapi_schema


def test_committed_openapi_document_matches_the_application() -> None:
    path = Path(__file__).resolve().parents[3] / "packages/api-client/openapi.json"

    assert json.loads(path.read_text(encoding="utf-8")) == openapi_schema()


def test_openapi_export_is_deterministic(tmp_path: Path) -> None:
    first = tmp_path / "first.json"
    second = tmp_path / "second.json"

    assert main([str(first)]) == 0
    assert main([str(second)]) == 0
    assert first.read_bytes() == second.read_bytes()
