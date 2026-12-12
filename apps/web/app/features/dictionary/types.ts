import type { ApiComponents } from "@conjug/api-client";

export type ActiveLanguage =
  ApiComponents["schemas"]["ActiveLanguagesResponse.ActiveLanguageResponse"];
export type LexemeSummary =
  ApiComponents["schemas"]["LexemeSearchResponse.LexemeSummaryResponse"];
export type LexemeIndexEntry =
  ApiComponents["schemas"]["LexemeIndexResponse.LexemeIndexEntryResponse"];
export type Lexeme = ApiComponents["schemas"]["LexemeResponse"];

export interface DictionarySearchData {
  languages: ActiveLanguage[];
  query: string;
  results: LexemeSummary[];
  selectedLanguage: string;
}
