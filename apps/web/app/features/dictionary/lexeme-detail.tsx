import { languageName } from "./language";
import {
  localizedLabel,
  localizedTranslation,
  localizedVariantLabels,
} from "./localization";
import type { Lexeme } from "./types";

interface LexemeDetailProps {
  languageTag: string;
  lexeme: Lexeme;
}

export function LexemeDetail({ languageTag, lexeme }: LexemeDetailProps) {
  const translation = localizedTranslation(lexeme.translations);
  const group = localizedLabel(lexeme.group_labels);

  return (
    <>
      <nav aria-label="Fil d’Ariane">
        <a href="/">Dictionnaire</a> /{" "}
        <span aria-current="page">{lexeme.lemma}</span>
      </nav>

      <article className="lexeme">
        <header>
          <h1>Conjugaison du verbe « {lexeme.lemma} »</h1>
          {translation ? <p>{translation}</p> : null}
        </header>

        <dl className="lexeme-metadata">
          <div>
            <dt>Langue</dt>
            <dd>{languageName(languageTag)}</dd>
          </div>
          {group ? (
            <div>
              <dt>Groupe</dt>
              <dd>{group}</dd>
            </div>
          ) : null}
        </dl>

        <section aria-labelledby="forms-title">
          <h2 id="forms-title">Formes conjuguées</h2>
          <dl className="form-list">
            {lexeme.forms.map((form, index) => {
              const slot =
                localizedLabel(form.slot_labels) ?? form.slot_identifier;
              const variants = localizedVariantLabels(
                form.variant_ids,
                form.variant_labels,
              );

              return (
                <div
                  className="form-row"
                  key={`${form.slot_identifier}-${form.value}-${index}`}
                >
                  <dt>{slot}</dt>
                  <dd>
                    <span>{form.value}</span>
                    {variants.length > 0 ? (
                      <small>{variants.join(", ")}</small>
                    ) : null}
                  </dd>
                </div>
              );
            })}
          </dl>
        </section>
      </article>
    </>
  );
}
