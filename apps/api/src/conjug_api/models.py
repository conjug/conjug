from conjug_api.infrastructure.model import Base
from conjug_api.modules.gamification.models import PlayerScore
from conjug_api.modules.identity.models import Account, LegacyAccount, PasswordCredential

MODEL_TYPES = (
    Account,
    LegacyAccount,
    PasswordCredential,
    PlayerScore,
)
metadata = Base.metadata
