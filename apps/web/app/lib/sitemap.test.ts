import { describe, expect, it } from "vitest";

import { buildSitemap, sitemapUrls } from "./sitemap";

describe("sitemap", () => {
  it("builds canonical URLs from active language indexes", () => {
    expect(
      sitemapUrls([
        {
          language: { pack_version: "2026.1", tag: "pt-BR" },
          lexemes: [
            { identifier: "ouvir/escutar", lemma: "ouvir" },
            { identifier: "ouvir/escutar", lemma: "ouvir" },
          ],
        },
      ]),
    ).toEqual([
      "https://conjug.fr/",
      "https://conjug.fr/conjugaison/pt-BR/ouvir%2Fescutar",
    ]);
  });

  it("serializes escaped URLs as a UTF-8 sitemap", () => {
    expect(buildSitemap(["https://conjug.fr/?a=1&b=<deux>"])).toBe(
      '<?xml version="1.0" encoding="UTF-8"?>\n' +
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
        "  <url>\n" +
        "    <loc>https://conjug.fr/?a=1&amp;b=&lt;deux&gt;</loc>\n" +
        "  </url>\n" +
        "</urlset>\n",
    );
  });
});
