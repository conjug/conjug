import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { DictionarySearch } from "./dictionary-search";

const languages = [{ pack_version: "2026.1", tag: "es" }];

describe("DictionarySearch", () => {
  it("renders an editable search form from active languages", async () => {
    const user = userEvent.setup();
    render(
      <DictionarySearch
        languages={languages}
        query=""
        results={[]}
        selectedLanguage="es"
      />,
    );

    expect(
      screen.getByRole("heading", { name: "Dictionnaire de conjugaison" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "Langue" })).toHaveValue("es");
    expect(
      screen.getByRole("searchbox", { name: "Verbe ou traduction" }),
    ).toBeEnabled();
    expect(screen.getByRole("button", { name: "Rechercher" })).toBeEnabled();

    const searchbox = screen.getByRole("searchbox", {
      name: "Verbe ou traduction",
    });
    await user.type(searchbox, "hablar");
    expect(searchbox).toHaveValue("hablar");
  });

  it("renders translated search results", () => {
    render(
      <DictionarySearch
        languages={languages}
        query="parler"
        results={[
          {
            group_identifier: "ar",
            group_labels: { fr: "Premier groupe" },
            identifier: "hablar",
            lemma: "hablar",
            source_ids: ["source"],
            translations: [{ locale: "fr", value: "parler" }],
          },
        ]}
        selectedLanguage="es"
      />,
    );

    expect(screen.getByRole("heading", { name: "hablar" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "hablar" })).toHaveAttribute(
      "href",
      "/conjugaison/es/hablar",
    );
    expect(screen.getByText("parler")).toBeInTheDocument();
    expect(screen.getByText("1 verbe trouvé")).toBeInTheDocument();
  });

  it("disables search until a language pack is active", () => {
    render(
      <DictionarySearch
        languages={[]}
        query=""
        results={[]}
        selectedLanguage=""
      />,
    );

    expect(
      screen.getByRole("searchbox", { name: "Verbe ou traduction" }),
    ).toBeDisabled();
    expect(screen.getByRole("status")).toHaveTextContent(
      "premiers packs de langues",
    );
  });
});
