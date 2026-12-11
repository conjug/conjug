from unicodedata import combining, normalize


def normalize_search_term(value: str) -> str:
    decomposed = normalize("NFKD", value).casefold()
    without_diacritics = "".join(character for character in decomposed if not combining(character))
    return " ".join(without_diacritics.split())
