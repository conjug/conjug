# Repository instructions

## Language and naming

- Write variables, functions, classes, types, comments, and docstrings in English.
- Follow the native naming convention of each language: `snake_case` in Python,
  `camelCase` for TypeScript values, and `PascalCase` for TypeScript types and
  React components.
- User-facing copy may be French. Keep it outside domain logic and ready for
  localization.

## Comments

A comment must explain a constraint or non-obvious reason that the code cannot
express. Use one only when it prevents a future simplification from breaking an
invariant, answers an expected reviewer question, or records a dependency
limitation.

Do not narrate debugging, restate code, teach language features, or document
product rationale in source comments. Put those details in an issue, pull
request, or project documentation. Keep comments to two or three lines.

## Change discipline

- Keep changes reviewable and scoped to one vertical outcome.
- Include tests and documentation with behavioral changes.
- Never create, switch, commit, push, merge, or delete Git branches on behalf
  of the maintainer. Git and GitHub writes are maintainer-only.
- Read-only Git and GitHub commands are allowed.
- Preserve the legacy application until its replacement has equivalent tested
  behavior and the migration path has been validated.
