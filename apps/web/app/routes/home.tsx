import { DictionarySearch } from "../features/dictionary/dictionary-search";
import { languageList } from "../features/dictionary/language";
import {
  listActiveLanguages,
  PublicApiError,
  searchLexemes,
} from "../lib/api.server";
import type { Route } from "./+types/home";

export const links: Route.LinksFunction = () => [
  { rel: "canonical", href: "https://conjug.fr/" },
];

export function meta({ loaderData }: Route.MetaArgs) {
  const title = loaderData?.query
    ? `« ${loaderData.query} » — Conjug`
    : "Conjug — Dictionnaire de conjugaison";
  const activeLanguages = languageList(
    loaderData?.languages.map(({ tag }) => tag) ?? [],
  );
  const description = activeLanguages
    ? `Recherchez et consultez gratuitement les conjugaisons en ${activeLanguages}.`
    : "Recherchez et consultez gratuitement des conjugaisons de verbes.";

  return [
    { title },
    { name: "description", content: description },
    { property: "og:description", content: description },
    { property: "og:locale", content: "fr_FR" },
    { property: "og:title", content: title },
    { property: "og:type", content: "website" },
    { property: "og:url", content: "https://conjug.fr/" },
    { name: "twitter:card", content: "summary" },
    { name: "twitter:description", content: description },
    { name: "twitter:title", content: title },
    ...(loaderData?.query
      ? [{ name: "robots", content: "noindex,follow" }]
      : []),
  ];
}

export function headers() {
  return {
    "Cache-Control": "public, max-age=60, stale-while-revalidate=300",
  };
}

export async function loader({ request }: Route.LoaderArgs) {
  try {
    const url = new URL(request.url);
    const query = url.searchParams.get("q")?.trim().slice(0, 500) ?? "";
    const requestedLanguage = url.searchParams.get("language") ?? "";
    const languages = await listActiveLanguages(request);
    const selectedLanguage = languages.some(
      ({ tag }) => tag === requestedLanguage,
    )
      ? requestedLanguage
      : (languages[0]?.tag ?? "");
    const results =
      query && selectedLanguage
        ? await searchLexemes(request, selectedLanguage, query)
        : [];

    return { languages, query, results, selectedLanguage };
  } catch (error) {
    if (error instanceof PublicApiError) {
      throw new Response(null, { status: error.status });
    }
    throw error;
  }
}

export default function Home({ loaderData }: Route.ComponentProps) {
  return (
    <div className="page">
      <header>
        <a href="/" aria-label="Conjug, accueil">
          Conjug
        </a>
      </header>
      <main id="main-content">
        <DictionarySearch {...loaderData} />
      </main>
    </div>
  );
}
