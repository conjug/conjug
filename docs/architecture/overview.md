# Ch'aku architecture

## Product boundary

Conjug v2 combines a public conjugation reference with adaptive practice. The
public reference is the acquisition surface; lessons, exercises, and progress
provide retention. Spanish and Italian are the launch languages. French is the
only launch interface locale, but user-facing content is modeled for future
localization.

## System shape

The repository is a monorepo containing a modular Flask API, a server-rendered
React public application, a separate React administration application, shared
TypeScript packages, and versioned language packs.

The backend is a modular monolith. Identity, linguistics, content, practice,
learning, gamification, media, and administration own their business rules and
database access. HTTP routes validate and translate requests; they do not own
domain behavior.

PostgreSQL is the source of truth. Valkey stores opaque sessions, short-lived
caches, job queues, and distributed locks. Garage stores editorial media and is
backed up to external Scaleway Object Storage. RQ workers process email, media,
exports, and push notifications. A single scheduler enqueues periodic work.

Session cookies contain an independent random lookup identifier and verifier.
Valkey stores only the verifier hash with an absolute expiry, so a read-only
session-store disclosure does not expose reusable bearer credentials. Session
resolution never extends that expiry.

The browser receives the session credential in an HttpOnly cookie and a
separate session-bound CSRF token for state-changing requests. Production
cookies use the `__Host-` prefix, `Secure`, `SameSite=Lax`, and `Path=/`.
Authentication responses are never cached. Login attempts are limited by a
hashed normalized identifier; raw emails are not stored in Valkey keys.

## Delivery

The public application uses React Router server rendering and same-origin API
proxying. The administration application is built separately and uses an
isolated session. The API is described by OpenAPI and generates the TypeScript
client used by both frontends.

Public linguistic endpoints discover active languages and expose dictionary
search and lexeme details from the derived read model. Successful responses use
short public cache lifetimes and ETags; pack activation changes the represented
version without changing endpoint structure.

Coolify deploys the production Compose definition behind the existing
Cloudflare Tunnel. Release tags trigger deployment only after required CI
checks pass. Database migrations run as an explicit pre-deploy job.

## Data principles

- UUIDv7 identifies every v2 entity.
- Timestamps are stored in UTC using timezone-aware database types.
- Append-only attempt events make offline synchronization idempotent.
- Linguistic pack versions are imported inactive and activated atomically.
- Validated pack snapshots remain authoritative; derived linguistic read tables
  are rebuilt during import for dictionary and practice queries.
- Educational content uses immutable versions and a published-version pointer.
- Personal data never appears in logs, metrics, or analytics.

## Extension principles

A new language implements the documented pack contract rather than adding new
routes or database columns. A new exercise type consumes canonical linguistic
entities and emits the same attempt event contract. Neither extension may add
language-specific branches to shared practice or progress code.
