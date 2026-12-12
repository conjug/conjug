import { languageName } from "./language";
import { localizedTranslation } from "./localization";
import { lexemePath } from "./path";
import type { DictionarySearchData, LexemeSummary } from "./types";

function DictionaryResult({
  languageTag,
  lexeme,
}: {
  languageTag: string;
  lexeme: LexemeSummary;
}) {
  const translation = localizedTranslation(lexeme.translations);

  return (
    <article>
      <h3>
        <a href={lexemePath(languageTag, lexeme.identifier)}>{lexeme.lemma}</a>
      </h3>
      {translation ? <p>{translation}</p> : null}
    </article>
  );
}

export function DictionarySearch({
  languages,
  query,
  results,
  selectedLanguage,
}: DictionarySearchData) {
  const hasLanguages = languages.length > 0;
  const hasSearch = query.length > 0;

  return (
    <>
      <section aria-labelledby="dictionary-title">
        <h1 id="dictionary-title">Dictionnaire de conjugaison</h1>
        <p>Recherchez un verbe ou une traduction.</p>

        <form className="search-form" method="get" role="search">
          <div className="field">
            <label htmlFor="language">Langue</label>
            <select
              disabled={!hasLanguages}
              defaultValue={selectedLanguage}
              id="language"
              name="language"
            >
              {languages.map((language) => (
                <option key={language.tag} value={language.tag}>
                  {languageName(language.tag)}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="query">Verbe ou traduction</label>
            <input
              autoComplete="off"
              defaultValue={query}
              disabled={!hasLanguages}
              id="query"
              maxLength={500}
              name="q"
              required
              type="search"
            />
          </div>
          <button disabled={!hasLanguages} type="submit">
            Rechercher
          </button>
        </form>

        {!hasLanguages ? (
          <p className="notice" role="status">
            Les dictionnaires seront disponibles dès l’activation des premiers
            packs de langues.
          </p>
        ) : null}
      </section>

      {hasSearch ? (
        <section className="results" aria-labelledby="results-title">
          <div className="results-heading">
            <h2 id="results-title">Résultats pour « {query} »</h2>
            <p aria-live="polite">
              {results.length}{" "}
              {results.length === 1 ? "verbe trouvé" : "verbes trouvés"}
            </p>
          </div>

          {results.length > 0 ? (
            <ul className="result-list">
              {results.map((lexeme) => (
                <li key={lexeme.identifier}>
                  <DictionaryResult
                    languageTag={selectedLanguage}
                    lexeme={lexeme}
                  />
                </li>
              ))}
            </ul>
          ) : (
            <p className="empty-state">
              Aucun verbe ne correspond à cette recherche. Vérifiez
              l’orthographe ou essayez un infinitif.
            </p>
          )}
        </section>
      ) : null}
    </>
  );
}
