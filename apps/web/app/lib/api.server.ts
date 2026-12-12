import { createApiClient } from "@conjug/api-client";

import type {
  ActiveLanguage,
  Lexeme,
  LexemeIndexEntry,
  LexemeSummary,
} from "../features/dictionary/types";

interface ApiOptions {
  apiOrigin?: string;
  fetch?: (request: Request) => Promise<Response>;
}

export class PublicApiError extends Error {
  constructor(
    readonly status: number,
    options?: ErrorOptions,
  ) {
    super(`Public API request failed with status ${status}.`, options);
  }
}

function apiOrigin(override?: string): string {
  const origin =
    override ?? process.env.CONJUG_API_ORIGIN ?? "http://localhost:5001";
  const url = new URL(origin);

  if (url.protocol !== "http:" && url.protocol !== "https:") {
    throw new Error("CONJUG_API_ORIGIN must use HTTP or HTTPS.");
  }

  return url.toString().replace(/\/$/, "");
}

function serverApiClient(request: Request, options: ApiOptions = {}) {
  const headers = new Headers();
  const cookie = request.headers.get("cookie");
  const acceptLanguage = request.headers.get("accept-language");

  if (cookie) {
    headers.set("cookie", cookie);
  }
  if (acceptLanguage) {
    headers.set("accept-language", acceptLanguage);
  }

  return createApiClient({
    baseUrl: apiOrigin(options.apiOrigin),
    headers,
    ...(options.fetch ? { fetch: options.fetch } : {}),
  });
}

async function requestData<T>(
  operation: () => Promise<{ data?: T; response: Response }>,
): Promise<T> {
  try {
    const { data, response } = await operation();
    if (data !== undefined) {
      return data;
    }
    throw new PublicApiError(response.status);
  } catch (error) {
    if (error instanceof PublicApiError) {
      throw error;
    }
    throw new PublicApiError(503, { cause: error });
  }
}

export async function listActiveLanguages(
  request: Request,
  options: ApiOptions = {},
): Promise<ActiveLanguage[]> {
  const client = serverApiClient(request, options);
  const data = await requestData(() => client.GET("/languages"));
  return data.languages;
}

export async function searchLexemes(
  request: Request,
  languageTag: string,
  query: string,
  options: ApiOptions = {},
): Promise<LexemeSummary[]> {
  const client = serverApiClient(request, options);
  const data = await requestData(() =>
    client.GET("/languages/{language_tag}/lexemes", {
      params: {
        path: { language_tag: languageTag },
        query: { locale: "fr", q: query },
      },
    }),
  );
  return data.results;
}

export async function listLexemes(
  request: Request,
  languageTag: string,
  options: ApiOptions = {},
): Promise<LexemeIndexEntry[]> {
  const client = serverApiClient(request, options);
  const data = await requestData(() =>
    client.GET("/languages/{language_tag}/lexeme-index", {
      params: { path: { language_tag: languageTag } },
    }),
  );
  return data.lexemes;
}

export async function getLexeme(
  request: Request,
  languageTag: string,
  identifier: string,
  options: ApiOptions = {},
): Promise<Lexeme> {
  const client = serverApiClient(request, options);
  return requestData(() =>
    client.GET("/languages/{language_tag}/lexemes/{identifier}", {
      params: {
        path: { identifier, language_tag: languageTag },
      },
    }),
  );
}
