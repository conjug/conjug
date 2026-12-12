import { describe, expect, it } from "vitest";

import {
  localizedLabel,
  localizedTranslation,
  localizedVariantLabels,
} from "./localization";

describe("localizedLabel", () => {
  it("prefers the requested locale and falls back to another label", () => {
    expect(localizedLabel({ es: "Indicativo", fr: "Indicatif" })).toBe(
      "Indicatif",
    );
    expect(localizedLabel({ es: "Indicativo" })).toBe("Indicativo");
  });

  it("ignores non-text values", () => {
    expect(localizedLabel({ fr: { value: "Indicatif" } })).toBeUndefined();
  });
});

describe("localizedTranslation", () => {
  it("prefers French and falls back to the first translation", () => {
    expect(
      localizedTranslation([
        { locale: "en", value: "to speak" },
        { locale: "fr", value: "parler" },
      ]),
    ).toBe("parler");
    expect(localizedTranslation([{ locale: "en", value: "to speak" }])).toBe(
      "to speak",
    );
  });
});

describe("localizedVariantLabels", () => {
  it("resolves each declared variant without a language-specific mapping", () => {
    expect(
      localizedVariantLabels(["regional", "formal"], {
        regional: { fr: "Régional" },
      }),
    ).toEqual(["Régional", "formal"]);
  });
});
