# Legacy compatibility baseline

## Guarantee

Every legacy account and cumulative XP value must have exactly one v2 mapping
before production traffic is switched. Legacy internal APIs and exercise
sessions are not compatibility targets.

## Current account constraints

- Password hashes may use the production `SECRET_KEY` as a salt or the older
  literal salt `abcd`.
- `CONJUG_LEGACY_PASSWORD_SECRET` must contain that production `SECRET_KEY`
  until every migrated password has been upgraded or reset.
- A successful legacy login must replace the old hash with Argon2id and remove
  the legacy credential.
- When neither legacy verifier succeeds, ownership is recovered through a
  short-lived email reset without discarding the account or XP.
- Legacy verification and reset tokens are invalidated during migration.
- The verified-email flag is preserved when a verification row exists. A
  missing verification row is treated as unverified.
- First name, last name, institution, creation date, and avatar are migrated as
  private legacy profile data. New accounts do not require these fields.
- Cumulative XP is preserved. Period ranks are recalculated, and v2 skill
  mastery starts unassessed.

The cumulative legacy value becomes the account's canonical lifetime XP. The
legacy level, weekly XP, monthly XP, and stored rank are not copied because
they are derived or period-specific values.

The v2 account stores normalized email and pseudonym values together with
canonical lookup keys. Legacy-only profile fields and the old password hash
remain in a private one-to-one mapping. The password hash becomes nullable so
it can be removed immediately after an Argon2id upgrade. Verification and reset
tokens are never copied.

Password credentials are optional one-to-one account records. Once a modern
credential exists, authentication never falls back to the legacy hash. A
successful legacy verification creates an Argon2id credential and clears the
legacy hash in the same database transaction.

## Migration rules

The migrator must support analysis-only and write modes, be idempotent, and
produce a machine-readable reconciliation report. It maps every legacy integer
identifier to a UUIDv7 and records parse failures without silently dropping
rows.

The production cutover stops when any account, leaderboard relationship, or XP
value is missing, duplicated, or unresolved. The rollback restores the MariaDB
snapshot and the previous application images.

Run the analysis with a dedicated read-only MariaDB account:

```bash
cd apps/api
CONJUG_LEGACY_DATABASE_URL='mysql+pymysql://user:password@host/database?charset=utf8mb4' \
  uv run python -m conjug_api.migration
```

The command writes a deterministic JSON report to standard output. It exits
with status `0` only when the source is ready and with status `2` for blocking
data, schema, configuration, or connection errors. Reports contain no email,
pseudonym, password hash, or token values.

After stopping writes to the legacy application and accepting a ready analysis,
run the transactional import:

```bash
cd apps/api
CONJUG_LEGACY_DATABASE_URL='mysql+pymysql://user:password@host/database?charset=utf8mb4' \
CONJUG_DATABASE_URL='postgresql+psycopg://user:password@host/database' \
  uv run python -m conjug_api.migration --write
```

The import creates the account, private legacy mapping, and lifetime XP score
in one PostgreSQL transaction. Repeated executions reuse existing legacy
mappings and report target conflicts without overwriting them.

No production dump is available during development. Tests therefore use
synthetic fixtures covering every known legacy hash and data shape. The first
real analysis occurs during the announced maintenance window.

## Linguistic data

Legacy linguistic tables and population scripts are not a source of truth.
They include regular/irregular classification errors and incomplete paradigms.
Their lemmas may seed a review checklist, but every v2 form must be regenerated,
sourced, and validated through the language-pack pipeline.
