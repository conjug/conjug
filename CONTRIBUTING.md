# Contributing to Conjug

Thank you for helping improve Conjug. The `conjug-chaku` branch hosts the v2
rewrite while the legacy application remains available as a compatibility
reference.

## Before opening a change

1. Search existing issues and pull requests.
2. Discuss large product, architecture, or data changes in an issue first.
3. Keep the pull request focused on one vertical outcome.
4. Add tests and documentation when the changed behavior requires them.

## Language and style

Write code identifiers, types, comments, and docstrings in English. User-facing
copy may be French and must be kept ready for localization.

Comments explain only constraints, non-obvious decisions, or dependency
limitations. Do not narrate the code or use comments as documentation.

Follow the formatter and linter configured for each workspace.

## Commits and pull requests

Use Conventional Commits for pull request titles, such as
`feat(practice): add free-response exercises` or
`fix(auth): preserve legacy sessions`.

Pull requests are squash-merged after required CI checks pass. Explain the
outcome and verification performed. Add migration or rollback notes only when
they apply.

## Linguistic contributions

A language-pack change must include:

- a canonical source and compatible license for imported data;
- provenance for manually authored rules and examples;
- golden cases for the changed paradigms and exceptions.

The legacy verb lists may be used as a checklist only. They contain known
classification and conjugation errors and are not a source of truth.

## Security and privacy

Never commit credentials, production data, personal data, or database dumps.
Use synthetic fixtures in tests. Report vulnerabilities through the private
process documented in `SECURITY.md`.

## License

By contributing software, you agree that your contribution is distributed
under the MIT License. Original linguistic and educational content is
distributed under CC BY 4.0 unless an approved file states otherwise.
