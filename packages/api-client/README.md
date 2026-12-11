# API client

`@conjug/api-client` provides the shared, typed HTTP client for the Ch'aku web
applications. Its types are generated from the API's committed OpenAPI document
and requests include same-origin session cookies by default.

## Regeneration

From the repository root, export the current API contract and regenerate the
TypeScript declarations:

```bash
cd apps/api
uv run python -m conjug_api.openapi ../../packages/api-client/openapi.json
cd ../..
npm run generate:api
```

Commit `openapi.json` and `src/schema.d.ts` together. Do not edit the generated
declarations directly. CI checks both the exported contract and generated
types for drift.

## Usage

```ts
import { createApiClient } from "@conjug/api-client"

const api = createApiClient({ baseUrl: "/api" })
```

Callers may override any `openapi-fetch` client option. The default cookie
policy remains active unless a caller explicitly replaces it.
