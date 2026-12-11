import json
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from conjug_api.modules.linguistics.__main__ import main
from conjug_api.modules.linguistics.pack import (
    JSON_SCHEMA_DIALECT,
    LanguagePackLoader,
    LanguagePackValidationError,
    language_pack_schemas,
)


def valid_payloads() -> dict[str, dict[str, Any]]:
    return {
        "features": {
            "schema_version": 1,
            "features": [
                {
                    "name": "Mood",
                    "labels": {"fr": "Mode"},
                    "values": [{"id": "Ind", "labels": {"fr": "Indicatif"}}],
                },
                {
                    "name": "Tense",
                    "labels": {"fr": "Temps"},
                    "values": [{"id": "Pres", "labels": {"fr": "Présent"}}],
                },
                {
                    "name": "Person",
                    "labels": {"fr": "Personne"},
                    "values": [{"id": "1", "labels": {"fr": "Première"}}],
                },
                {
                    "name": "Number",
                    "labels": {"fr": "Nombre"},
                    "values": [{"id": "Sing", "labels": {"fr": "Singulier"}}],
                },
            ],
            "slots": [
                {
                    "id": "indicative-present-first-singular",
                    "labels": {"fr": "Je — présent de l'indicatif"},
                    "features": {
                        "Mood": "Ind",
                        "Tense": "Pres",
                        "Person": "1",
                        "Number": "Sing",
                    },
                }
            ],
            "groups": [{"id": "first-conjugation", "labels": {"fr": "Premier groupe"}}],
            "variants": [{"id": "rioplatense", "labels": {"fr": "Río de la Plata"}}],
        },
        "lexemes": {
            "schema_version": 1,
            "lexemes": [
                {
                    "id": "hablar",
                    "lemma": "hablar",
                    "group_id": "first-conjugation",
                    "translations": {"fr": ["parler"]},
                    "source_ids": ["synthetic-source"],
                }
            ],
        },
        "forms": {
            "schema_version": 1,
            "forms": [
                {
                    "lexeme_id": "hablar",
                    "slot_id": "indicative-present-first-singular",
                    "forms": [{"value": "hablo", "variant_ids": []}],
                    "source_ids": ["synthetic-source"],
                }
            ],
        },
    }


def write_pack(directory: Path, payloads: dict[str, dict[str, Any]]) -> Path:
    directory.mkdir(parents=True)
    descriptors: dict[str, dict[str, str]] = {}
    for name in ("features", "lexemes", "forms"):
        path = directory / f"{name}.json"
        content = f"{json.dumps(payloads[name], ensure_ascii=False, sort_keys=True)}\n"
        path.write_text(content, encoding="utf-8")
        descriptors[name] = {
            "path": path.name,
            "sha256": sha256(content.encode()).hexdigest(),
        }
    attribution = "# Attribution\n\nSynthetic test data.\n"
    (directory / "ATTRIBUTION.md").write_text(attribution, encoding="utf-8")
    descriptors["attribution"] = {
        "path": "ATTRIBUTION.md",
        "sha256": sha256(attribution.encode()).hexdigest(),
    }
    manifest = {
        "schema_version": 1,
        "language": "es",
        "version": "1.0.0",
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
                "url": "https://example.com/source",
                "license": "CC-BY-4.0",
            }
        ],
        "files": descriptors,
    }
    (directory / "manifest.json").write_text(
        f"{json.dumps(manifest, ensure_ascii=False, sort_keys=True)}\n",
        encoding="utf-8",
    )
    return directory


def read_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(payload, dict)
    return payload


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(
        f"{json.dumps(payload, ensure_ascii=False, sort_keys=True)}\n",
        encoding="utf-8",
    )


def test_valid_pack_loads_with_language_neutral_references(tmp_path: Path) -> None:
    directory = write_pack(tmp_path / "pack", valid_payloads())

    pack = LanguagePackLoader().load(directory)

    assert pack.manifest.language == "es"
    assert pack.manifest.version == "1.0.0"
    assert pack.features.slots[0].features == {
        "Mood": "Ind",
        "Tense": "Pres",
        "Person": "1",
        "Number": "Sing",
    }
    assert pack.lexemes.lexemes[0].lemma == "hablar"
    assert pack.forms.forms[0].forms[0].value == "hablo"
    assert pack.attribution == "# Attribution\n\nSynthetic test data.\n"


def test_pack_rejects_checksum_mismatches(tmp_path: Path) -> None:
    directory = write_pack(tmp_path / "pack", valid_payloads())
    (directory / "forms.json").write_text("{}\n", encoding="utf-8")

    with pytest.raises(LanguagePackValidationError) as error:
        LanguagePackLoader().load(directory)

    assert error.value.issues[0].code == "checksum_mismatch"
    assert error.value.issues[0].locations == ("forms",)


@pytest.mark.parametrize("path", ["../features.json", "/features.json", "data\\features.json"])
def test_pack_rejects_unsafe_paths(tmp_path: Path, path: str) -> None:
    directory = write_pack(tmp_path / "pack", valid_payloads())
    manifest = read_json(directory / "manifest.json")
    manifest["files"]["features"]["path"] = path
    write_json(directory / "manifest.json", manifest)

    with pytest.raises(LanguagePackValidationError) as error:
        LanguagePackLoader().load(directory)

    assert error.value.issues[0].code == "invalid_file_path"


def test_pack_reports_cross_file_reference_errors_together(tmp_path: Path) -> None:
    payloads = valid_payloads()
    payloads["features"]["slots"][0]["features"]["Mood"] = "Sub"
    payloads["features"]["slots"][0]["labels"] = {"es": "Yo"}
    payloads["lexemes"]["lexemes"][0]["group_id"] = "unknown-group"
    payloads["lexemes"]["lexemes"][0]["translations"] = {"es": ["hablar"]}
    payloads["lexemes"]["lexemes"][0]["source_ids"] = ["unknown-source"]
    payloads["forms"]["forms"][0]["slot_id"] = "unknown-slot"
    payloads["forms"]["forms"][0]["forms"][0]["variant_ids"] = ["unknown-variant"]
    directory = write_pack(tmp_path / "pack", payloads)

    with pytest.raises(LanguagePackValidationError) as error:
        LanguagePackLoader().load(directory)

    assert {issue.code for issue in error.value.issues} == {
        "missing_default_locale",
        "unknown_feature_value",
        "unknown_group",
        "unknown_slot",
        "unknown_source",
        "unknown_variant",
    }


def test_pack_rejects_duplicate_records_and_references(tmp_path: Path) -> None:
    payloads = valid_payloads()
    feature = payloads["features"]["features"][0]
    feature["values"].append(feature["values"][0])
    form = payloads["forms"]["forms"][0]
    form["forms"].append(form["forms"][0])
    form["source_ids"].append("synthetic-source")
    payloads["forms"]["forms"].append(form)
    directory = write_pack(tmp_path / "pack", payloads)

    with pytest.raises(LanguagePackValidationError) as error:
        LanguagePackLoader().load(directory)

    assert {issue.code for issue in error.value.issues} == {
        "duplicate_feature_value",
        "duplicate_form_entry",
        "duplicate_source_reference",
        "duplicate_surface_form",
    }


def test_pack_rejects_non_normalized_text_without_echoing_it(tmp_path: Path) -> None:
    payloads = valid_payloads()
    payloads["lexemes"]["lexemes"][0]["lemma"] = "hablar "
    directory = write_pack(tmp_path / "pack", payloads)

    with pytest.raises(LanguagePackValidationError) as error:
        LanguagePackLoader().load(directory)

    assert error.value.issues[0].code == "invalid_file"
    assert "hablar " not in repr(error.value.issues)


def test_pack_rejects_non_utf8_files(tmp_path: Path) -> None:
    directory = write_pack(tmp_path / "pack", valid_payloads())
    attribution = b"\xff\xfe"
    (directory / "ATTRIBUTION.md").write_bytes(attribution)
    manifest = read_json(directory / "manifest.json")
    manifest["files"]["attribution"]["sha256"] = sha256(attribution).hexdigest()
    write_json(directory / "manifest.json", manifest)

    with pytest.raises(LanguagePackValidationError) as error:
        LanguagePackLoader().load(directory)

    assert error.value.issues[0].code == "invalid_encoding"


def test_pack_rejects_noncanonical_or_unknown_licenses(tmp_path: Path) -> None:
    directory = write_pack(tmp_path / "pack", valid_payloads())
    manifest = read_json(directory / "manifest.json")
    manifest["license"] = "mit"
    manifest["sources"][0]["license"] = "unknown-license"
    write_json(directory / "manifest.json", manifest)

    with pytest.raises(LanguagePackValidationError) as error:
        LanguagePackLoader().load(directory)

    assert error.value.issues[0].code == "invalid_file"


def test_exported_schemas_use_json_schema_2020_12() -> None:
    schemas = language_pack_schemas()

    assert set(schemas) == {"manifest", "features", "lexemes", "forms"}
    for name, schema in schemas.items():
        assert schema["$schema"] == JSON_SCHEMA_DIALECT
        assert schema["$id"].endswith(f"/{name}.schema.json")
        assert schema["additionalProperties"] is False


def test_cli_emits_deterministic_validation_reports(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    directory = write_pack(tmp_path / "pack", valid_payloads())

    valid_exit_code = main(["validate", str(directory)])
    valid_output = json.loads(capsys.readouterr().out)
    (directory / "forms.json").write_text("{}\n", encoding="utf-8")
    invalid_exit_code = main(["validate", str(directory)])
    invalid_output = json.loads(capsys.readouterr().out)

    assert valid_exit_code == 0
    assert valid_output == {
        "valid": True,
        "language": "es",
        "version": "1.0.0",
        "counts": {"features": 4, "slots": 1, "lexemes": 1, "forms": 1},
        "issues": [],
    }
    assert invalid_exit_code == 2
    assert invalid_output == {
        "valid": False,
        "issues": [{"code": "checksum_mismatch", "locations": ["forms"]}],
    }


def test_cli_exports_the_contract_schemas(tmp_path: Path) -> None:
    output_directory = tmp_path / "schemas"

    exit_code = main(["schema", str(output_directory)])

    assert exit_code == 0
    assert {path.name for path in output_directory.iterdir()} == {
        "manifest.schema.json",
        "features.schema.json",
        "lexemes.schema.json",
        "forms.schema.json",
    }


def test_committed_schemas_match_the_runtime_contract() -> None:
    schema_directory = Path(__file__).resolve().parents[3] / "language-packs/schema/v1"

    committed_schemas = {
        path.name.removesuffix(".schema.json"): read_json(path)
        for path in schema_directory.glob("*.schema.json")
    }

    assert committed_schemas == language_pack_schemas()
