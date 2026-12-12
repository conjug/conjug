import { describe, expect, it } from "vitest";

import { languageList, languageName } from "./language";

describe("languageName", () => {
  it("formats BCP 47 language tags in French", () => {
    expect(languageName("es")).toBe("Espagnol");
    expect(languageName("it")).toBe("Italien");
  });

  it("keeps an unknown tag usable", () => {
    expect(languageName("x-conjug-test")).toBe("x-conjug-test");
  });
});

describe("languageList", () => {
  it("formats every active language without a fixed list", () => {
    expect(languageList(["es", "it", "pt"])).toBe(
      "Espagnol, Italien et Portugais",
    );
  });
});
