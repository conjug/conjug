import json
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path, PurePosixPath
from typing import Annotated, Any, Literal
from unicodedata import normalize

from license_expression import get_spdx_licensing
from pydantic import (
    AfterValidator,
    AnyHttpUrl,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    model_validator,
)

SCHEMA_VERSION = 1
JSON_SCHEMA_DIALECT = "https://json-schema.org/draft/2020-12/schema"
SCHEMA_BASE_URI = f"https://conjug.fr/schemas/language-pack/v{SCHEMA_VERSION}"
_SPDX_LICENSING = get_spdx_licensing()

Identifier = Annotated[
    str,
    StringConstraints(
        min_length=1,
        max_length=100,
        pattern=r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$",
    ),
]
LanguageTag = Annotated[
    str,
    StringConstraints(
        min_length=2,
        max_length=35,
        pattern=(
            r"^[a-z]{2,3}(?:-[A-Z][a-z]{3})?(?:-(?:[A-Z]{2}|[0-9]{3}))?"
            r"(?:-[a-z0-9]{5,8}|-[0-9][a-z0-9]{3})*$"
        ),
    ),
]
SemanticVersion = Annotated[
    str,
    StringConstraints(
        max_length=100,
        pattern=(
            r"^(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)"
            r"(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
            r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?$"
        ),
    ),
]
Sha256Digest = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
FeatureName = Annotated[
    str,
    StringConstraints(
        min_length=1,
        max_length=100,
        pattern=r"^[A-Z][A-Za-z]*(?:\[[a-z]+\])?$",
    ),
]
FeatureValue = Annotated[
    str,
    StringConstraints(
        min_length=1,
        max_length=100,
        pattern=r"^(?:[A-Z][A-Za-z0-9]*|[0-9]+)$",
    ),
]


def _validate_text(value: str) -> str:
    if value != value.strip() or normalize("NFC", value) != value:
        raise ValueError("Text must be trimmed and NFC-normalized.")
    return value


NfcText = Annotated[
    str,
    StringConstraints(min_length=1, max_length=500),
    AfterValidator(_validate_text),
]
LocalizedText = dict[LanguageTag, NfcText]


def _validate_license_expression(value: str) -> str:
    validation = _SPDX_LICENSING.validate(value)
    if validation.errors or validation.invalid_symbols:
        raise ValueError("License must be a valid SPDX expression.")
    if validation.normalized_expression != value:
        raise ValueError("License must use its canonical SPDX expression.")
    return value


SpdxLicense = Annotated[
    str,
    StringConstraints(min_length=1, max_length=200),
    AfterValidator(_validate_license_expression),
]


class PackModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class PackFile(PackModel):
    path: str = Field(min_length=1, max_length=255)
    sha256: Sha256Digest


class PackFiles(PackModel):
    features: PackFile
    lexemes: PackFile
    forms: PackFile
    attribution: PackFile


class SourceDefinition(PackModel):
    id: Identifier
    title: NfcText
    url: AnyHttpUrl | None = None
    license: SpdxLicense


class AnswerPolicy(PackModel):
    unicode_normalization: Literal["NFC"]
    case_sensitive: bool
    diacritics_sensitive: bool
    whitespace: Literal["collapse", "preserve"]


class PackManifest(PackModel):
    schema_version: Literal[1]
    language: LanguageTag
    version: SemanticVersion
    default_locale: LanguageTag
    license: SpdxLicense
    feature_standard: Literal["UD-V2"]
    answer_policy: AnswerPolicy
    sources: tuple[SourceDefinition, ...] = Field(min_length=1)
    files: PackFiles


class FeatureValueDefinition(PackModel):
    id: FeatureValue
    labels: LocalizedText


class FeatureDefinition(PackModel):
    name: FeatureName
    labels: LocalizedText
    values: tuple[FeatureValueDefinition, ...] = Field(min_length=1)


class SlotDefinition(PackModel):
    id: Identifier
    labels: LocalizedText
    features: dict[FeatureName, FeatureValue] = Field(min_length=1)


class GroupDefinition(PackModel):
    id: Identifier
    labels: LocalizedText


class VariantDefinition(PackModel):
    id: Identifier
    labels: LocalizedText


class FeatureCatalog(PackModel):
    schema_version: Literal[1]
    features: tuple[FeatureDefinition, ...] = Field(min_length=1)
    slots: tuple[SlotDefinition, ...] = Field(min_length=1)
    groups: tuple[GroupDefinition, ...] = ()
    variants: tuple[VariantDefinition, ...] = ()


class LexemeDefinition(PackModel):
    id: Identifier
    lemma: NfcText
    group_id: Identifier | None = None
    translations: dict[LanguageTag, tuple[NfcText, ...]] = Field(min_length=1)
    source_ids: tuple[Identifier, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def require_nonempty_translations(self) -> LexemeDefinition:
        if any(not translations for translations in self.translations.values()):
            raise ValueError("Translation lists cannot be empty.")
        return self


class LexemeCatalog(PackModel):
    schema_version: Literal[1]
    lexemes: tuple[LexemeDefinition, ...] = Field(min_length=1)


class SurfaceForm(PackModel):
    value: NfcText
    variant_ids: tuple[Identifier, ...] = ()


class FormDefinition(PackModel):
    lexeme_id: Identifier
    slot_id: Identifier
    forms: tuple[SurfaceForm, ...] = Field(min_length=1)
    source_ids: tuple[Identifier, ...] = Field(min_length=1)


class FormCatalog(PackModel):
    schema_version: Literal[1]
    forms: tuple[FormDefinition, ...] = Field(min_length=1)


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    code: str
    locations: tuple[str, ...]


class LanguagePackValidationError(RuntimeError):
    def __init__(self, issues: tuple[ValidationIssue, ...]) -> None:
        super().__init__()
        self.issues = issues


@dataclass(frozen=True, slots=True)
class LanguagePack:
    manifest: PackManifest
    features: FeatureCatalog
    lexemes: LexemeCatalog
    forms: FormCatalog
    attribution: str


class LanguagePackLoader:
    def load(self, directory: Path) -> LanguagePack:
        root = directory.resolve()
        manifest = self._load_model(root / "manifest.json", PackManifest)
        descriptors = {
            "features": manifest.files.features,
            "lexemes": manifest.files.lexemes,
            "forms": manifest.files.forms,
            "attribution": manifest.files.attribution,
        }
        issues = _file_issues(root, descriptors)
        if issues:
            raise LanguagePackValidationError(issues)

        pack = LanguagePack(
            manifest=manifest,
            features=self._load_model(
                _pack_path(root, manifest.files.features.path),
                FeatureCatalog,
            ),
            lexemes=self._load_model(
                _pack_path(root, manifest.files.lexemes.path),
                LexemeCatalog,
            ),
            forms=self._load_model(
                _pack_path(root, manifest.files.forms.path),
                FormCatalog,
            ),
            attribution=_pack_path(root, manifest.files.attribution.path).read_text(
                encoding="utf-8"
            ),
        )
        issues = _semantic_issues(pack)
        if issues:
            raise LanguagePackValidationError(issues)
        return pack

    def _load_model[Model: BaseModel](self, path: Path, model: type[Model]) -> Model:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            return model.model_validate(payload)
        except (OSError, UnicodeError, json.JSONDecodeError, ValidationError) as error:
            raise LanguagePackValidationError(
                (ValidationIssue("invalid_file", (path.name, type(error).__name__)),)
            ) from error


def language_pack_schemas() -> dict[str, dict[str, Any]]:
    models: dict[str, type[BaseModel]] = {
        "manifest": PackManifest,
        "features": FeatureCatalog,
        "lexemes": LexemeCatalog,
        "forms": FormCatalog,
    }
    schemas: dict[str, dict[str, Any]] = {}
    for name, model in models.items():
        schema = model.model_json_schema(mode="validation")
        schema["$schema"] = JSON_SCHEMA_DIALECT
        schema["$id"] = f"{SCHEMA_BASE_URI}/{name}.schema.json"
        schemas[name] = schema
    return schemas


def _file_issues(
    root: Path,
    descriptors: dict[str, PackFile],
) -> tuple[ValidationIssue, ...]:
    issues: list[ValidationIssue] = []
    paths = [descriptor.path for descriptor in descriptors.values()]
    issues.extend(_duplicate_issues(paths, "duplicate_file_path"))
    for role, descriptor in descriptors.items():
        if not _valid_relative_path(descriptor.path):
            issues.append(ValidationIssue("invalid_file_path", (role,)))
            continue
        expected_suffix = ".md" if role == "attribution" else ".json"
        if PurePosixPath(descriptor.path).suffix != expected_suffix:
            issues.append(ValidationIssue("invalid_file_type", (role,)))
            continue
        path = _pack_path(root, descriptor.path)
        resolved_path = path.resolve()
        if not resolved_path.is_relative_to(root):
            issues.append(ValidationIssue("invalid_file_path", (role,)))
            continue
        try:
            content = resolved_path.read_bytes()
        except OSError:
            issues.append(ValidationIssue("missing_file", (role,)))
            continue
        try:
            content.decode("utf-8")
        except UnicodeError:
            issues.append(ValidationIssue("invalid_encoding", (role,)))
            continue
        digest = sha256(content).hexdigest()
        if digest != descriptor.sha256:
            issues.append(ValidationIssue("checksum_mismatch", (role,)))
    return _sorted_issues(issues)


def _semantic_issues(pack: LanguagePack) -> tuple[ValidationIssue, ...]:
    issues: list[ValidationIssue] = []
    source_ids = [source.id for source in pack.manifest.sources]
    feature_names = [feature.name for feature in pack.features.features]
    group_ids = [group.id for group in pack.features.groups]
    variant_ids = [variant.id for variant in pack.features.variants]
    slot_ids = [slot.id for slot in pack.features.slots]
    lexeme_ids = [lexeme.id for lexeme in pack.lexemes.lexemes]
    issues.extend(_duplicate_issues(source_ids, "duplicate_source"))
    issues.extend(_duplicate_issues(feature_names, "duplicate_feature"))
    issues.extend(_duplicate_issues(group_ids, "duplicate_group"))
    issues.extend(_duplicate_issues(variant_ids, "duplicate_variant"))
    issues.extend(_duplicate_issues(slot_ids, "duplicate_slot"))
    issues.extend(_duplicate_issues(lexeme_ids, "duplicate_lexeme"))

    feature_values: dict[str, set[str]] = {}
    for feature in pack.features.features:
        value_ids = [value.id for value in feature.values]
        issues.extend(
            ValidationIssue("duplicate_feature_value", (feature.name, value_id))
            for value_id in _duplicates(value_ids)
        )
        feature_values[feature.name] = set(value_ids)
        issues.extend(_locale_issues(("feature", feature.name), feature.labels, pack))
        for value in feature.values:
            issues.extend(
                _locale_issues(
                    ("feature-value", feature.name, value.id),
                    value.labels,
                    pack,
                )
            )

    for slot in pack.features.slots:
        issues.extend(_locale_issues(("slot", slot.id), slot.labels, pack))
        for feature_name, value_id in slot.features.items():
            if feature_name not in feature_values:
                issues.append(ValidationIssue("unknown_feature", (slot.id, feature_name)))
            elif value_id not in feature_values[feature_name]:
                issues.append(
                    ValidationIssue("unknown_feature_value", (slot.id, feature_name, value_id))
                )

    for group in pack.features.groups:
        issues.extend(_locale_issues(("group", group.id), group.labels, pack))

    for variant in pack.features.variants:
        issues.extend(_locale_issues(("variant", variant.id), variant.labels, pack))

    known_sources = set(source_ids)
    known_groups = set(group_ids)
    known_slots = set(slot_ids)
    known_lexemes = set(lexeme_ids)
    known_variants = set(variant_ids)
    for lexeme in pack.lexemes.lexemes:
        if lexeme.group_id is not None and lexeme.group_id not in known_groups:
            issues.append(ValidationIssue("unknown_group", (lexeme.id, lexeme.group_id)))
        if pack.manifest.default_locale not in lexeme.translations:
            issues.append(ValidationIssue("missing_default_locale", ("lexeme", lexeme.id)))
        issues.extend(_source_issues("lexeme", lexeme.id, lexeme.source_ids, known_sources))

    form_keys: list[str] = []
    lexemes_with_forms: set[str] = set()
    for form in pack.forms.forms:
        form_key = f"{form.lexeme_id}:{form.slot_id}"
        form_keys.append(form_key)
        lexemes_with_forms.add(form.lexeme_id)
        if form.lexeme_id not in known_lexemes:
            issues.append(ValidationIssue("unknown_lexeme", (form.lexeme_id, form.slot_id)))
        if form.slot_id not in known_slots:
            issues.append(ValidationIssue("unknown_slot", (form.lexeme_id, form.slot_id)))
        issues.extend(_source_issues("form", form_key, form.source_ids, known_sources))
        surface_values = [surface.value for surface in form.forms]
        for surface in form.forms:
            issues.extend(
                ValidationIssue("unknown_variant", (form_key, variant_id))
                for variant_id in surface.variant_ids
                if variant_id not in known_variants
            )
            issues.extend(
                ValidationIssue("duplicate_variant_reference", (form_key, variant_id))
                for variant_id in _duplicates(surface.variant_ids)
            )
        issues.extend(
            ValidationIssue("duplicate_surface_form", (form_key, value))
            for value in _duplicates(surface_values)
        )
    issues.extend(_duplicate_issues(form_keys, "duplicate_form_entry"))
    for lexeme_id in sorted(known_lexemes - lexemes_with_forms):
        issues.append(ValidationIssue("missing_lexeme_forms", (lexeme_id,)))
    return _sorted_issues(issues)


def _locale_issues(
    locations: tuple[str, ...],
    labels: LocalizedText,
    pack: LanguagePack,
) -> list[ValidationIssue]:
    if pack.manifest.default_locale in labels:
        return []
    return [ValidationIssue("missing_default_locale", locations)]


def _source_issues(
    record_type: str,
    record_id: str,
    source_ids: tuple[str, ...],
    known_sources: set[str],
) -> list[ValidationIssue]:
    issues = [
        ValidationIssue("unknown_source", (record_type, record_id, source_id))
        for source_id in source_ids
        if source_id not in known_sources
    ]
    issues.extend(
        ValidationIssue("duplicate_source_reference", (record_type, record_id, source_id))
        for source_id in _duplicates(source_ids)
    )
    return issues


def _duplicate_issues(values: Iterable[str], code: str) -> list[ValidationIssue]:
    return [ValidationIssue(code, (value,)) for value in _duplicates(values)]


def _duplicates(values: Iterable[str]) -> tuple[str, ...]:
    counts = Counter(values)
    return tuple(sorted(value for value, count in counts.items() if count > 1))


def _valid_relative_path(value: str) -> bool:
    path = PurePosixPath(value)
    return (
        "\\" not in value
        and not path.is_absolute()
        and value == path.as_posix()
        and all(part not in {"", ".", ".."} for part in path.parts)
    )


def _pack_path(root: Path, relative_path: str) -> Path:
    return root.joinpath(*PurePosixPath(relative_path).parts)


def _sorted_issues(issues: list[ValidationIssue]) -> tuple[ValidationIssue, ...]:
    return tuple(sorted(issues, key=lambda issue: (issue.code, issue.locations)))
