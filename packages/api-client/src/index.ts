import createClient from "openapi-fetch"

import type { components, paths } from "./schema.d.ts"

export type ApiClient = ReturnType<typeof createClient<paths>>
export type ApiComponents = components
export type ApiClientOptions = Parameters<typeof createClient<paths>>[0]
export type ApiPaths = paths

export function createApiClient(options: ApiClientOptions = {}): ApiClient {
  return createClient<paths>({
    credentials: "include",
    ...options,
  })
}
