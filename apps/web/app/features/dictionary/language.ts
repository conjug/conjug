const frenchLanguageNames = new Intl.DisplayNames(["fr"], {
  type: "language",
});
const frenchLanguageList = new Intl.ListFormat(["fr"], {
  style: "long",
  type: "conjunction",
});

export function languageName(languageTag: string): string {
  try {
    const name = frenchLanguageNames.of(languageTag);
    return name
      ? name.charAt(0).toLocaleUpperCase("fr") + name.slice(1)
      : languageTag;
  } catch (error) {
    if (error instanceof RangeError) {
      return languageTag;
    }
    throw error;
  }
}

export function languageList(languageTags: string[]): string {
  return frenchLanguageList.format(languageTags.map(languageName));
}
