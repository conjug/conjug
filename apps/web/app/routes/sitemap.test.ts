import { beforeEach, describe, expect, it, vi } from "vitest";

import { PublicApiError } from "../lib/api.server";

const api = vi.hoisted(() => ({
  listActiveLanguages: vi.fn(),
  listLexemes: vi.fn(),
}));

vi.mock("../lib/api.server", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../lib/api.server")>()),
  listActiveLanguages: api.listActiveLanguages,
  listLexemes: api.listLexemes,
}));

import { loader } from "./sitemap";

beforeEach(() => {
  api.listActiveLanguages.mockReset();
  api.listLexemes.mockReset();
});

describe("sitemap resource", () => {
  it("serves canonical pages for every active language", async () => {
    api.listActiveLanguages.mockResolvedValue([
      { pack_version: "2026.1", tag: "es" },
    ]);
    api.listLexemes.mockResolvedValue([
      { identifier: "hablar", lemma: "hablar" },
    ]);

    const response = await loader({
      request: new Request("https://conjug.fr/sitemap.xml"),
    } as Parameters<typeof loader>[0]);

    expect(response.status).toBe(200);
    expect(response.headers.get("content-type")).toBe(
      "application/xml; charset=utf-8",
    );
    await expect(response.text()).resolves.toContain(
      "<loc>https://conjug.fr/conjugaison/es/hablar</loc>",
    );
  });

  it("returns a temporary failure when linguistic data is unavailable", async () => {
    api.listActiveLanguages.mockRejectedValue(new PublicApiError(404));

    const response = await loader({
      request: new Request("https://conjug.fr/sitemap.xml"),
    } as Parameters<typeof loader>[0]);

    expect(response.status).toBe(503);
    expect(response.headers.get("cache-control")).toBe("no-store");
    expect(response.headers.get("retry-after")).toBe("60");
  });
});
