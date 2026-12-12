export function lexemePath(languageTag: string, identifier: string): string {
  return `/conjugaison/${encodeURIComponent(languageTag)}/${encodeURIComponent(identifier)}`;
}
