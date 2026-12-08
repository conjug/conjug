from dataclasses import dataclass
from unicodedata import normalize

from email_validator import validate_email


@dataclass(frozen=True, slots=True)
class NormalizedIdentity:
    value: str
    key: str


def normalize_email(value: str) -> NormalizedIdentity:
    normalized = validate_email(value, check_deliverability=False).normalized
    return NormalizedIdentity(value=normalized, key=normalized.casefold())


def normalize_pseudonym(value: str) -> NormalizedIdentity:
    normalized = normalize("NFKC", value).strip()
    if not normalized:
        raise ValueError("Pseudonym cannot be empty.")
    return NormalizedIdentity(value=normalized, key=normalized.casefold())
