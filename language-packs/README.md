# Language packs

Language packs are the reviewable source format for linguistic data in Conjug.
Adding a language must add data that implements this contract; it must not add
language-specific branches to shared application code.

The current contract is version 1. Its generated JSON Schemas live in
[`schema/v1`](schema/v1). The Python validator remains authoritative because it
also checks references between files, uniqueness, checksums, and provenance.

## Pack layout

Each pack is one directory containing the following files:

```text
<language>/
├── manifest.json
├── features.json
├── lexemes.json
├── forms.json
└── ATTRIBUTION.md
```

File names may differ when declared in the manifest. Paths must be relative,
use forward slashes, remain inside the pack directory, and use `.json` for data
or `.md` for attribution. Every file must be UTF-8 and every JSON string must be
trimmed and normalized to Unicode NFC.

## Manifest

`manifest.json` identifies the pack and protects its inputs:

- `schema_version` selects the contract independently from the pack version;
- `language` and `default_locale` use the supported canonical subset of
  [BCP 47](https://datatracker.ietf.org/doc/html/rfc5646): language, optional
  script, optional region, and optional variants;
- `version` follows [Semantic Versioning](https://semver.org/);
- `license` and every source license are canonical
  [SPDX expressions](https://spdx.github.io/spdx-spec/v3.0.1/annexes/spdx-license-expressions/);
- `feature_standard` is `UD-V2`;
- `answer_policy` defines Unicode, case, diacritic, and whitespace handling;
- `sources` provides stable provenance identifiers for lexical records;
- `files` records a relative path and lowercase SHA-256 digest for every input.

The language tag subset deliberately excludes extensions, private-use tags,
grandfathered tags, and extlangs. Extend the contract version if one becomes a
real data requirement rather than weakening validation for a hypothetical case.

## Feature catalog

`features.json` contains four collections:

- `features` declares the morphological features and values used by the pack;
- `slots` gives stable identifiers to valid feature bundles;
- `groups` defines optional language-specific lexical classifications;
- `variants` names optional regional or orthographic variants.

Feature names and values follow
[Universal Dependencies v2](https://universaldependencies.org/guidelines.html),
including layered features such as `Person[psor]`. A slot is a generic map
rather than a fixed tense/person structure, so languages can model the
distinctions they need without schema or route changes.

Every display label must include the manifest's `default_locale`. Identifiers
are lowercase kebab case and become durable references: rename one only in a
new pack version with an explicit migration strategy.

## Lexemes and forms

`lexemes.json` defines stable lexical identifiers, lemmas, optional group
membership, localized translations, and source references.

`forms.json` associates a lexeme and a slot with one or more accepted surface
forms. A surface form can reference declared variants. All lexemes must have at
least one form, and every referenced slot, group, variant, and source must
exist.

The pack does not encode exercises, course ordering, or UI layout. Those are
separate product concerns built from the canonical linguistic entities.

## Licensing and provenance

`ATTRIBUTION.md` contains the human-readable notices required by the data
sources. Its checksum makes it part of the reviewed pack. Each lexeme and form
must cite at least one source declared by the manifest. Source URLs are optional
so printed and offline references remain representable.

Do not assume that an accessible dataset can be redistributed. Confirm its
license and attribution obligations before adding derived data. A pack's
top-level license must be compatible with every included source.

## Validation

From `apps/api`, validate a pack with:

```bash
uv run python -m conjug_api.modules.linguistics validate ../../language-packs/<language>
```

The command emits one compact JSON object and returns `0` when valid or `2`
when invalid. Error codes and locations are deterministic so CI and editorial
tools can consume them.

After the database migrations have run, import a validated pack with:

```bash
uv run python -m conjug_api.modules.linguistics import ../../language-packs/<language>
```

The command uses `CONJUG_DATABASE_URL`. Import is idempotent and always leaves a
new version inactive. Reusing a version number with different source bytes is
rejected; update the pack version instead of rewriting imported history. The
same transaction materializes the dictionary and practice read model, so an
imported version is either complete or absent.

Activate a tested version in a separate operation:

```bash
uv run python -m conjug_api.modules.linguistics activate <language-tag> <version>
```

Activation changes one database pointer in a transaction. Readers therefore
observe either the previous complete version or the new complete version, never
a partially switched pack.

Regenerate the committed schemas after changing the Python contract:

```bash
uv run python -m conjug_api.modules.linguistics schema ../../language-packs/schema/v1
```

The test suite compares generated and committed schemas. A contract change that
breaks existing valid packs requires a new schema version; do not rewrite a
released version in place. Generated files declare the
[JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12) dialect.

## Review checklist

- Validate the complete pack, not isolated files.
- Review source licenses and `ATTRIBUTION.md` manually.
- Confirm that identifiers are stable and not presentation text.
- Confirm that labels and translations include the default locale.
- Compare every checksum after the final content edit.
- Import the new version inactive and test it before atomic activation.
