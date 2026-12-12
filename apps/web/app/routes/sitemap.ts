import {
  listActiveLanguages,
  listLexemes,
  PublicApiError,
} from "../lib/api.server";
import { buildSitemap, sitemapUrls } from "../lib/sitemap";
import type { Route } from "./+types/sitemap";

export async function loader({ request }: Route.LoaderArgs) {
  try {
    const languages = await listActiveLanguages(request);
    const indexes = await Promise.all(
      languages.map(async (language) => ({
        language,
        lexemes: await listLexemes(request, language.tag),
      })),
    );
    const document = buildSitemap(sitemapUrls(indexes));

    return new Response(document, {
      headers: {
        "Cache-Control": "public, max-age=300, stale-while-revalidate=86400",
        "Content-Type": "application/xml; charset=utf-8",
      },
    });
  } catch (error) {
    if (error instanceof PublicApiError) {
      return new Response(null, {
        status: 503,
        headers: {
          "Cache-Control": "no-store",
          "Retry-After": "60",
        },
      });
    }
    throw error;
  }
}
