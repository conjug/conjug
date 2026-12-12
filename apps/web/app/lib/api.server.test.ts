import { afterEach, describe, expect, it, vi } from "vitest";

import {
  getLexeme,
  listActiveLanguages,
  listLexemes,
  PublicApiError,
  searchLexemes,
} from "./api.server";

afterEach(() => {
  vi.restoreAllMocks();
});

describe("public API adapter", () => {
  it("forwards request context and returns typed languages", async () => {
    const fetchMock = vi.fn(async (input: Request) => {
      expect(input.url).toBe("https://api.example.test/languages");
      const headers = input.headers;
      expect(headers.get("cookie")).toBe("session=test");
      expect(headers.get("accept-language")).toBe("fr-CA");
      return Response.json({
        languages: [{ pack_version: "2026.1", tag: "es" }],
      });
    });
    const request = new Request("https://conjug.fr/", {
      headers: { "accept-language": "fr-CA", cookie: "session=test" },
    });

    await expect(
      listActiveLanguages(request, {
        apiOrigin: "https://api.example.test/",
        fetch: fetchMock,
      }),
    ).resolves.toEqual([{ pack_version: "2026.1", tag: "es" }]);
  });

  it("encodes dictionary search parameters", async () => {
    const fetchMock = vi.fn(async (input: Request) => {
      const url = new URL(input.url);
      expect(url.origin + url.pathname).toBe(
        "https://api.example.test/languages/es/lexemes",
      );
      expect(url.searchParams.get("q")).toBe("parler");
      expect(url.searchParams.get("locale")).toBe("fr");
      return Response.json({ language: "es", query: "parler", results: [] });
    });

    await expect(
      searchLexemes(new Request("https://conjug.fr/"), "es", "parler", {
        apiOrigin: "https://api.example.test",
        fetch: fetchMock,
      }),
    ).resolves.toEqual([]);
  });

  it("encodes lexeme index path parameters", async () => {
    const fetchMock = vi.fn(async (input: Request) => {
      expect(input.url).toBe(
        "https://api.example.test/languages/pt-BR/lexeme-index",
      );
      return Response.json({
        language: "pt-BR",
        lexemes: [{ identifier: "ouvir", lemma: "ouvir" }],
      });
    });

    await expect(
      listLexemes(new Request("https://conjug.fr/"), "pt-BR", {
        apiOrigin: "https://api.example.test",
        fetch: fetchMock,
      }),
    ).resolves.toEqual([{ identifier: "ouvir", lemma: "ouvir" }]);
  });

  it("encodes lexeme detail path parameters", async () => {
    const fetchMock = vi.fn(async (input: Request) => {
      expect(input.url).toBe(
        "https://api.example.test/languages/es/lexemes/o%C3%ADr",
      );
      return Response.json({
        forms: [],
        group_identifier: null,
        group_labels: null,
        identifier: "oír",
        lemma: "oír",
        source_ids: [],
        translations: [],
      });
    });

    await expect(
      getLexeme(new Request("https://conjug.fr/"), "es", "oír", {
        apiOrigin: "https://api.example.test",
        fetch: fetchMock,
      }),
    ).resolves.toEqual(expect.objectContaining({ identifier: "oír" }));
  });

  it("normalizes network failures to service unavailability", async () => {
    const fetchMock = vi
      .fn<(request: Request) => Promise<Response>>()
      .mockRejectedValue(new TypeError("offline"));

    await expect(
      listActiveLanguages(new Request("https://conjug.fr/"), {
        apiOrigin: "https://api.example.test",
        fetch: fetchMock,
      }),
    ).rejects.toEqual(
      expect.objectContaining<Partial<PublicApiError>>({ status: 503 }),
    );
  });
});
