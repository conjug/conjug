import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { LexemeDetail } from "./lexeme-detail";
import type { Lexeme } from "./types";

const lexeme: Lexeme = {
  forms: [
    {
      features: { Mood: "Ind", Number: "Sing", Person: "1", Tense: "Pres" },
      slot_identifier: "indicative-present-first-singular",
      slot_labels: { fr: "Je — présent de l’indicatif" },
      source_ids: ["source"],
      value: "hablo",
      variant_ids: ["regional"],
      variant_labels: { regional: { fr: "Régional" } },
    },
  ],
  group_identifier: "first-conjugation",
  group_labels: { fr: "Premier groupe" },
  identifier: "hablar",
  lemma: "hablar",
  source_ids: ["source"],
  translations: [{ locale: "fr", value: "parler" }],
};

describe("LexemeDetail", () => {
  it("renders localized metadata and pack-defined form labels", () => {
    render(<LexemeDetail languageTag="es" lexeme={lexeme} />);

    expect(
      screen.getByRole("heading", {
        name: "Conjugaison du verbe « hablar »",
      }),
    ).toBeInTheDocument();
    expect(screen.getByText("parler")).toBeInTheDocument();
    expect(screen.getByText("Espagnol")).toBeInTheDocument();
    expect(screen.getByText("Premier groupe")).toBeInTheDocument();

    const forms = screen.getByRole("heading", {
      name: "Formes conjuguées",
    }).parentElement;
    expect(forms).not.toBeNull();
    expect(
      within(forms!).getByText("Je — présent de l’indicatif"),
    ).toBeInTheDocument();
    expect(within(forms!).getByText("hablo")).toBeInTheDocument();
    expect(within(forms!).getByText("Régional")).toBeInTheDocument();
  });

  it("provides a crawlable path back to the dictionary", () => {
    render(<LexemeDetail languageTag="es" lexeme={lexeme} />);

    expect(screen.getByRole("link", { name: "Dictionnaire" })).toHaveAttribute(
      "href",
      "/",
    );
  });
});
