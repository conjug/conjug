import type {
  ActiveLanguage,
  LexemeIndexEntry,
} from "../features/dictionary/types";
import { lexemePath } from "../features/dictionary/path";

const CANONICAL_ORIGIN = "https://conjug.fr";

interface LanguageLexemes {
  language: ActiveLanguage;
  lexemes: LexemeIndexEntry[];
}

function escapeXml(value: string): string {
  return value.replace(/[&<>"']/g, (character) => {
    switch (character) {
      case "&":
        return "&amp;";
      case "<":
        return "&lt;";
      case ">":
        return "&gt;";
      case '"':
        return "&quot;";
      case "'":
        return "&apos;";
      default:
        return character;
    }
  });
}

export function sitemapUrls(languages: LanguageLexemes[]): string[] {
  const urls = new Set<string>([new URL("/", CANONICAL_ORIGIN).toString()]);

  for (const { language, lexemes } of languages) {
    for (const lexeme of lexemes) {
      urls.add(
        new URL(
          lexemePath(language.tag, lexeme.identifier),
          CANONICAL_ORIGIN,
        ).toString(),
      );
    }
  }

  return [...urls];
}

export function buildSitemap(urls: string[]): string {
  const entries = urls
    .map((url) => `  <url>\n    <loc>${escapeXml(url)}</loc>\n  </url>`)
    .join("\n");

  return [
    '<?xml version="1.0" encoding="UTF-8"?>',
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    entries,
    "</urlset>",
    "",
  ].join("\n");
}
