import { describe, expect, it } from "vitest";

import { lexemePath } from "./path";

describe("lexemePath", () => {
  it("builds a descriptive route from the language and lexeme identifiers", () => {
    expect(lexemePath("es", "hablar")).toBe("/conjugaison/es/hablar");
  });

  it("encodes dynamic path segments", () => {
    expect(lexemePath("pt-BR", "ouvir/escutar")).toBe(
      "/conjugaison/pt-BR/ouvir%2Fescutar",
    );
  });
});
