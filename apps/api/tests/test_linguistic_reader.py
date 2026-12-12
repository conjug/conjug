import pytest
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session
from test_language_pack_importer import language_pack, target_engine

from conjug_api.modules.linguistics.importer import LanguagePackImporter
from conjug_api.modules.linguistics.models import Lexeme
from conjug_api.modules.linguistics.reader import LinguisticReader
from conjug_api.modules.linguistics.search import normalize_search_term


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("  HÁBLAR  ", "hablar"),
        ("étudier", "etudier"),
        ("\uff28\uff41\uff42\uff4c\uff41\uff52", "hablar"),
        ("deux\tmots", "deux mots"),
    ],
)
def test_search_normalization_is_case_diacritic_and_width_insensitive(
    value: str,
    expected: str,
) -> None:
    assert normalize_search_term(value) == expected


def active_reader(engine: Engine) -> LinguisticReader:
    importer = LanguagePackImporter(engine)
    importer.import_pack(language_pack())
    importer.activate("es", "1.0.0")
    return LinguisticReader(engine)


def test_inactive_packs_are_not_visible() -> None:
    engine = target_engine()
    LanguagePackImporter(engine).import_pack(language_pack())
    reader = LinguisticReader(engine)

    assert reader.search("es", "hab") == ()
    assert reader.get("es", "hablar") is None
    assert reader.lexeme_index("es") is None
    engine.dispose()


def test_search_matches_lemmas_and_localized_translations() -> None:
    engine = target_engine()
    reader = active_reader(engine)

    lemma_results = reader.search("es", " HÁB ")
    translation_results = reader.search("es", "par", locale="fr")

    assert [result.identifier for result in lemma_results] == ["hablar"]
    assert lemma_results[0].translations[0].value == "parler"
    assert [result.identifier for result in translation_results] == ["hablar"]
    assert reader.search("es", "par", locale="en") == ()
    assert reader.search("it", "hab") == ()
    engine.dispose()


def test_dictionary_entry_preserves_slot_and_variant_metadata() -> None:
    engine = target_engine()
    reader = active_reader(engine)

    entry = reader.get("es", "hablar")

    assert entry is not None
    assert entry.lemma == "hablar"
    assert entry.group_identifier == "first-conjugation"
    assert entry.group_labels == {"fr": "Premier groupe"}
    assert entry.source_ids == ("synthetic-source",)
    assert [(translation.locale, translation.value) for translation in entry.translations] == [
        ("fr", "parler")
    ]
    assert len(entry.forms) == 1
    assert entry.forms[0].value == "hablo"
    assert entry.forms[0].slot_identifier == "indicative"
    assert entry.forms[0].features == {"Mood": "Ind"}
    assert entry.forms[0].variant_ids == ("regional",)
    assert entry.forms[0].variant_labels == {"regional": {"fr": "Régional"}}
    assert entry.forms[0].source_ids == ("synthetic-source",)
    assert reader.get("es", "unknown") is None
    engine.dispose()


def test_lexeme_index_uses_the_active_pack() -> None:
    engine = target_engine()
    importer = LanguagePackImporter(engine)
    importer.import_pack(language_pack())
    importer.import_pack(language_pack(version="2.0.0", lemma="comer"))
    importer.activate("es", "1.0.0")
    reader = LinguisticReader(engine)

    assert [entry.identifier for entry in reader.lexeme_index("es") or ()] == ["hablar"]
    importer.activate("es", "2.0.0")
    assert [entry.identifier for entry in reader.lexeme_index("es") or ()] == ["comer"]
    engine.dispose()


def test_reader_switches_to_the_new_active_projection() -> None:
    engine = target_engine()
    importer = LanguagePackImporter(engine)
    importer.import_pack(language_pack())
    importer.import_pack(language_pack(version="2.0.0", lemma="comer"))
    importer.activate("es", "1.0.0")
    reader = LinguisticReader(engine)

    assert reader.get("es", "hablar") is not None
    importer.activate("es", "2.0.0")

    assert reader.get("es", "hablar") is None
    assert reader.get("es", "comer") is not None
    engine.dispose()


def test_reader_rejects_invalid_limits_and_empty_queries() -> None:
    engine = target_engine()
    reader = active_reader(engine)

    assert reader.search("es", "   ") == ()
    with pytest.raises(ValueError, match="between 1 and 100"):
        reader.search("es", "hab", limit=0)

    with Session(engine) as session:
        stored = session.scalar(select(Lexeme))
        assert stored is not None
        assert stored.lemma_key == "hablar"
    engine.dispose()
