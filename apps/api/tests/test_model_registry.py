from conjug_api.models import MODEL_TYPES, metadata
from conjug_api.modules.gamification.models import PlayerScore
from conjug_api.modules.identity.models import Account, LegacyAccount, PasswordCredential
from conjug_api.modules.linguistics.models import ActiveLanguagePack, Language, LanguagePackVersion


def test_model_registry_loads_every_declared_model() -> None:
    assert (
        Account,
        LegacyAccount,
        PasswordCredential,
        PlayerScore,
        Language,
        LanguagePackVersion,
        ActiveLanguagePack,
    ) == MODEL_TYPES
    assert all(model.metadata is metadata for model in MODEL_TYPES)
