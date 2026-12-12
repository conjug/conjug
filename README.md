# Conjug

Web application for looking up and practicing Spanish and Italian verb
conjugation. Version 2, codenamed **Ch'aku**, is being rebuilt on the
`conjug-chaku` branch.

English | [Français](README.fr.md)

## Project status

The deployed Ccara version remains in the repository as a compatibility
reference while Ch'aku is built alongside it. The v2 architecture replaces the
legacy implementation without breaking access to existing accounts and XP.

## Repository

| Path | Content |
| --- | --- |
| `apps/api/` | Ch'aku API built with APIFlask, Pydantic and SQLAlchemy |
| `apps/web/` | Server-rendered React Router public application |
| `packages/api-client/` | Generated OpenAPI types and shared fetch client |
| `language-packs/` | Versioned, language-neutral linguistic data contract |
| `frontend/` | Legacy React client, served by nginx |
| `backend/` | Legacy Flask API on MariaDB, served by gunicorn |
| `admin/` | Legacy administration panel (private submodule) |

## Ch'aku development

```bash
docker compose up --build
```

The public application is served on <http://localhost:5173> and the v2 API on
<http://localhost:5001>. The API's liveness and readiness endpoints are
`/health/live` and `/health/ready`. Schema migrations run before either
application starts.

For frontend development with hot module replacement, start only the API and
its dependencies in Compose, then start React Router from the repository root:

```bash
docker compose up --build --detach --wait api
npm ci
npm run dev:web
```

The server-side application uses `CONJUG_API_ORIGIN`, which defaults to
`http://localhost:5001` outside Compose.

Stop the services afterwards with `docker compose down`.

Public linguistic data is available through:

- `GET /languages` for active language discovery;
- `GET /languages/{language_tag}/lexeme-index` for the active lexeme index;
- `GET /languages/{language_tag}/lexemes?q=...&locale=...` for dictionary search;
- `GET /languages/{language_tag}/lexemes/{identifier}` for a complete entry.

These endpoints expose active packs only and return public cache headers and an
ETag for conditional requests.

Search-engine discovery is available at `/sitemap.xml` and `/robots.txt`. The
sitemap contains only canonical pages backed by active linguistic packs.

After changing an API contract, update the committed OpenAPI document and its
generated TypeScript client:

```bash
cd apps/api
uv run python -m conjug_api.openapi ../../packages/api-client/openapi.json
cd ../..
npm install
npm run generate:api
npm run typecheck
```

See the [`@conjug/api-client` documentation](packages/api-client/README.md) for
usage and regeneration rules.

Check that the database matches the SQLAlchemy metadata with:

```bash
docker compose run --rm migrate alembic check
```

To run the legacy application instead:

```bash
cp .env.exemple .env
docker compose -f compose.legacy.yaml up --build
```

## Production

```bash
cp .env.prod.exemple .env.prod
docker compose --env-file .env.prod -f compose.legacy.production.yaml up -d --build
```

The empty variables in `.env.prod` are required. No port is published: route
the public domain to `user-frontend` on port 80.

## Contributing and security

- [Contribution guide](CONTRIBUTING.md)
- [Security policy](SECURITY.md)
- [Ch'aku product brief](docs/product-brief.md)
- [Ch'aku architecture](docs/architecture/overview.md)
- [Legacy compatibility baseline](docs/legacy-compatibility.md)
- [Language pack contract](language-packs/README.md)

Report vulnerabilities through GitHub private vulnerability reporting, not a
public issue.

## License

Source code is licensed under the [MIT License](LICENSE.md). Original v2
content and linguistic data are licensed under
[CC BY 4.0](CONTENT_LICENSE.md) unless documented otherwise.
