from conjug_api.infrastructure.model import Base
from conjug_api.modules.gamification.models import PlayerScore
from conjug_api.modules.identity.models import Account, LegacyAccount, PasswordCredential
from conjug_api.modules.linguistics.models import ActiveLanguagePack, Language, LanguagePackVersion

MODEL_TYPES = (
    Account,
    LegacyAccount,
    PasswordCredential,
    PlayerScore,
    Language,
    LanguagePackVersion,
    ActiveLanguagePack,
)
metadata = Base.metadata
