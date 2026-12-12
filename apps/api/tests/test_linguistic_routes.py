from pathlib import Path
from typing import Any

from apiflask import APIFlask
from test_language_pack_importer import language_pack
from werkzeug.test import TestResponse

from conjug_api import create_app
from conjug_api.config import Settings
from conjug_api.infrastructure.database import Database
from conjug_api.models import metadata
from conjug_api.modules.linguistics.importer import LanguagePackImporter
from conjug_api.modules.system.service import ReadinessService


def build_app(tmp_path: Path, *, activate: bool = True) -> tuple[APIFlask, Database]:
    database_url = f"sqlite+pysqlite:///{tmp_path / 'linguistics.db'}"
    database = Database(database_url)
    metadata.create_all(database.engine)
    importer = LanguagePackImporter(database.engine)
    importer.import_pack(language_pack())
    if activate:
        importer.activate("es", "1.0.0")
    app = create_app(
        Settings(
            environment="test",
            database_url=database_url,
            valkey_url="redis://unused/0",
        ),
        database=database,
        readiness=ReadinessService({}),
    )
    return app, database


def json_object(response: TestResponse) -> dict[str, Any]:
    payload = response.get_json()
    assert isinstance(payload, dict)
    return payload


def test_active_languages_are_discoverable_and_cacheable(tmp_path: Path) -> None:
    app, database = build_app(tmp_path)
    client = app.test_client()

    response = client.get("/languages")

    assert response.status_code == 200
    assert json_object(response) == {"languages": [{"tag": "es", "pack_version": "1.0.0"}]}
    assert response.headers["Cache-Control"] == (
        "public, max-age=300, stale-while-revalidate=86400"
    )
    etag = response.headers["ETag"]
    conditional = client.get("/languages", headers={"If-None-Match": etag})
    assert conditional.status_code == 304
    assert conditional.data == b""
    database.dispose()


def test_inactive_languages_are_not_exposed(tmp_path: Path) -> None:
    app, database = build_app(tmp_path, activate=False)
    client = app.test_client()

    assert json_object(client.get("/languages")) == {"languages": []}
    assert client.get("/languages/es/lexemes", query_string={"q": "hab"}).status_code == 404
    database.dispose()


def test_lexeme_search_returns_localized_summaries(tmp_path: Path) -> None:
    app, database = build_app(tmp_path)

    response = app.test_client().get(
        "/languages/es/lexemes",
        query_string={"q": "pár", "locale": "fr", "limit": 5},
    )

    assert response.status_code == 200
    assert json_object(response) == {
        "language": "es",
        "query": "pár",
        "results": [
            {
                "identifier": "hablar",
                "lemma": "hablar",
                "group_identifier": "first-conjugation",
                "group_labels": {"fr": "Premier groupe"},
                "source_ids": ["synthetic-source"],
                "translations": [{"locale": "fr", "value": "parler"}],
            }
        ],
    }
    assert "ETag" in response.headers
    database.dispose()


def test_lexeme_index_returns_only_active_pack_entries(tmp_path: Path) -> None:
    app, database = build_app(tmp_path)

    response = app.test_client().get("/languages/es/lexeme-index")

    assert response.status_code == 200
    assert json_object(response) == {
        "language": "es",
        "lexemes": [{"identifier": "hablar", "lemma": "hablar"}],
    }
    assert "ETag" in response.headers
    assert app.test_client().get("/languages/it/lexeme-index").status_code == 404
    database.dispose()


def test_lexeme_detail_returns_forms_and_features(tmp_path: Path) -> None:
    app, database = build_app(tmp_path)

    response = app.test_client().get("/languages/es/lexemes/hablar")
    payload = json_object(response)

    assert response.status_code == 200
    assert payload["identifier"] == "hablar"
    assert payload["translations"] == [{"locale": "fr", "value": "parler"}]
    assert payload["forms"] == [
        {
            "value": "hablo",
            "slot_identifier": "indicative",
            "slot_labels": {"fr": "Indicatif"},
            "features": {"Mood": "Ind"},
            "variant_ids": ["regional"],
            "variant_labels": {"regional": {"fr": "Régional"}},
            "source_ids": ["synthetic-source"],
        }
    ]
    assert app.test_client().get("/languages/es/lexemes/unknown").status_code == 404
    database.dispose()


def test_search_query_is_validated(tmp_path: Path) -> None:
    app, database = build_app(tmp_path)
    client = app.test_client()

    missing_query = client.get("/languages/es/lexemes")
    invalid_locale = client.get(
        "/languages/es/lexemes",
        query_string={"q": "hab", "locale": "invalid_locale"},
    )
    excessive_limit = client.get(
        "/languages/es/lexemes",
        query_string={"q": "hab", "limit": 101},
    )

    assert missing_query.status_code == 422
    assert invalid_locale.status_code == 422
    assert excessive_limit.status_code == 422
    database.dispose()


def test_database_failures_return_service_unavailable(tmp_path: Path) -> None:
    app, database = build_app(tmp_path)
    metadata.drop_all(database.engine)

    response = app.test_client().get("/languages")

    assert response.status_code == 503
    assert json_object(response)["message"] == "Linguistic data is temporarily unavailable."
    database.dispose()


def test_openapi_describes_public_linguistic_endpoints(tmp_path: Path) -> None:
    app, database = build_app(tmp_path)

    spec = app.spec
    assert isinstance(spec, dict)
    paths = spec["paths"]
    assert isinstance(paths, dict)
    assert "/languages" in paths
    assert "/languages/{language_tag}/lexemes" in paths
    assert "/languages/{language_tag}/lexeme-index" in paths
    assert "/languages/{language_tag}/lexemes/{identifier}" in paths
    database.dispose()
