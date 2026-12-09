from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type

from conjug_api.modules.identity.models import Account, PasswordCredential

ARGON2_MEMORY_COST = 19_456
ARGON2_PARALLELISM = 1
ARGON2_TIME_COST = 2
DUMMY_PASSWORD_HASH = (
    "$argon2id$v=19$m=19456,t=2,p=1$h7hFzzV4Sg8MOI6ro2F4Gg$"
    "TOUD+HZYoelovgHkHeE4xfRiBxJQVIb15Nlx+N0myuE"
)


@dataclass(frozen=True, slots=True)
class CredentialVerification:
    verified: bool
    upgraded: bool = False


class PasswordManager:
    def __init__(self, hasher: PasswordHasher | None = None) -> None:
        self._hasher = hasher or PasswordHasher(
            time_cost=ARGON2_TIME_COST,
            memory_cost=ARGON2_MEMORY_COST,
            parallelism=ARGON2_PARALLELISM,
            hash_len=32,
            salt_len=16,
            type=Type.ID,
        )

    def hash(self, password: str) -> str:
        return self._hasher.hash(password)

    def verify(self, password_hash: str, password: str) -> CredentialVerification:
        try:
            self._hasher.verify(password_hash, password)
        except InvalidHashError, VerificationError:
            return CredentialVerification(verified=False)

        if not self._hasher.check_needs_rehash(password_hash):
            return CredentialVerification(verified=True)

        return CredentialVerification(
            verified=True,
            upgraded=True,
        )


class CredentialService:
    def __init__(self, passwords: PasswordManager | None = None) -> None:
        self._passwords = passwords or PasswordManager()

    def verify_and_upgrade(
        self,
        account: Account,
        password: str,
        legacy_secret: str,
    ) -> CredentialVerification:
        credential = account.password_credential
        if credential is not None:
            result = self._passwords.verify(credential.password_hash, password)
            if result.upgraded:
                credential.password_hash = self._passwords.hash(password)
            return result

        legacy = account.legacy
        if legacy is None or legacy.legacy_password_hash is None:
            self.consume_verification_time(password)
            return CredentialVerification(verified=False)

        if not verify_legacy_password(
            legacy.legacy_password_hash,
            password,
            legacy_secret,
        ):
            self.consume_verification_time(password)
            return CredentialVerification(verified=False)

        account.password_credential = PasswordCredential(
            password_hash=self._passwords.hash(password)
        )
        legacy.legacy_password_hash = None
        return CredentialVerification(verified=True, upgraded=True)

    def consume_verification_time(self, password: str) -> None:
        self._passwords.verify(DUMMY_PASSWORD_HASH, password)


def verify_legacy_password(
    password_hash: str,
    password: str,
    legacy_secret: str,
) -> bool:
    secret_hash = _legacy_hash(password, legacy_secret)
    fallback_hash = _legacy_hash(password, "abcd")
    return compare_digest(password_hash, secret_hash) | compare_digest(
        password_hash,
        fallback_hash,
    )


def _legacy_hash(password: str, salt: str) -> str:
    return sha256(f"{salt}{password}".encode()).hexdigest()
