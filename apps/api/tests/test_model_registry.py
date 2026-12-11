from conjug_api.models import MODEL_TYPES, metadata
from conjug_api.modules.gamification.models import PlayerScore
from conjug_api.modules.identity.models import Account, LegacyAccount, PasswordCredential
from conjug_api.modules.linguistics.models import (
    ActiveLanguagePack,
    ConjugationSlot,
    InflectedForm,
    Language,
    LanguagePackVersion,
    Lexeme,
    Translation,
)


def test_model_registry_loads_every_declared_model() -> None:
    assert (
        Account,
        LegacyAccount,
        PasswordCredential,
        PlayerScore,
        Language,
        LanguagePackVersion,
        ActiveLanguagePack,
        ConjugationSlot,
        Lexeme,
        Translation,
        InflectedForm,
    ) == MODEL_TYPES
    assert all(model.metadata is metadata for model in MODEL_TYPES)
