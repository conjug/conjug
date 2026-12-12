import { LexemeDetail } from "../features/dictionary/lexeme-detail";
import { languageName } from "../features/dictionary/language";
import { localizedTranslation } from "../features/dictionary/localization";
import { lexemePath } from "../features/dictionary/path";
import { getLexeme, PublicApiError } from "../lib/api.server";
import type { Route } from "./+types/lexeme";

export function meta({ loaderData }: Route.MetaArgs) {
  if (!loaderData) {
    return [
      { title: "Conjug — Fiche de conjugaison" },
      { name: "robots", content: "noindex,follow" },
    ];
  }

  const { languageTag, lexeme } = loaderData;
  const language = languageName(languageTag).toLocaleLowerCase("fr");
  const translation = localizedTranslation(lexeme.translations);
  const title = `${lexeme.lemma} : conjugaison en ${language} — Conjug`;
  const translationText = translation ? ` (« ${translation} »)` : "";
  const description = `Consultez les formes disponibles du verbe ${language} « ${lexeme.lemma} »${translationText}.`;
  const canonical = new URL(
    lexemePath(languageTag, lexeme.identifier),
    "https://conjug.fr",
  ).toString();

  return [
    { title },
    { name: "description", content: description },
    { property: "og:description", content: description },
    { property: "og:locale", content: "fr_FR" },
    { property: "og:title", content: title },
    { property: "og:type", content: "website" },
    { property: "og:url", content: canonical },
    { name: "twitter:card", content: "summary" },
    { name: "twitter:description", content: description },
    { name: "twitter:title", content: title },
    { tagName: "link", rel: "canonical", href: canonical },
  ];
}

export function headers() {
  return {
    "Cache-Control": "public, max-age=300, stale-while-revalidate=86400",
  };
}

export async function loader({ params, request }: Route.LoaderArgs) {
  try {
    const lexeme = await getLexeme(
      request,
      params.languageTag,
      params.identifier,
    );
    return { languageTag: params.languageTag, lexeme };
  } catch (error) {
    if (error instanceof PublicApiError) {
      throw new Response(null, { status: error.status });
    }
    throw error;
  }
}

export default function LexemeRoute({ loaderData }: Route.ComponentProps) {
  return <LexemeDetail {...loaderData} />;
}
