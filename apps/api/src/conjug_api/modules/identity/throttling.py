from dataclasses import dataclass
from hashlib import sha256
from typing import Protocol, cast

from redis import Redis
from redis.exceptions import RedisError

LOGIN_ATTEMPT_KEY_PREFIX = "identity:login-attempt:"
INCREMENT_SCRIPT = """
local attempts = redis.call('INCR', KEYS[1])
if attempts == 1 then
    redis.call('EXPIRE', KEYS[1], ARGV[1])
end
return {attempts, redis.call('TTL', KEYS[1])}
"""


class LoginThrottleBackendError(RuntimeError):
    pass


class LoginThrottleBackend(Protocol):
    def increment(self, key: str, window_seconds: int) -> tuple[int, int]: ...

    def delete(self, key: str) -> None: ...


class ValkeyLoginThrottleBackend:
    def __init__(self, url: str) -> None:
        self._client: Redis = Redis.from_url(url)

    def increment(self, key: str, window_seconds: int) -> tuple[int, int]:
        try:
            result = self._client.eval(INCREMENT_SCRIPT, 1, key, window_seconds)
        except RedisError as error:
            raise LoginThrottleBackendError from error
        if not isinstance(result, list) or len(result) != 2:
            raise LoginThrottleBackendError
        attempts, ttl_seconds = cast(list[object], result)
        if not isinstance(attempts, int) or not isinstance(ttl_seconds, int):
            raise LoginThrottleBackendError
        return attempts, max(ttl_seconds, 1)

    def delete(self, key: str) -> None:
        try:
            self._client.delete(key)
        except RedisError as error:
            raise LoginThrottleBackendError from error


@dataclass(frozen=True, slots=True)
class LoginAttempt:
    allowed: bool
    retry_after_seconds: int


class LoginThrottle:
    def __init__(
        self,
        backend: LoginThrottleBackend,
        *,
        attempt_limit: int,
        window_seconds: int,
    ) -> None:
        if attempt_limit <= 0 or window_seconds <= 0:
            raise ValueError("Login throttle settings must be positive.")
        self._backend = backend
        self._attempt_limit = attempt_limit
        self._window_seconds = window_seconds

    @classmethod
    def from_url(
        cls,
        url: str,
        *,
        attempt_limit: int,
        window_seconds: int,
    ) -> LoginThrottle:
        return cls(
            ValkeyLoginThrottleBackend(url),
            attempt_limit=attempt_limit,
            window_seconds=window_seconds,
        )

    def begin(self, identifier: str) -> LoginAttempt:
        attempts, retry_after_seconds = self._backend.increment(
            _attempt_key(identifier),
            self._window_seconds,
        )
        return LoginAttempt(
            allowed=attempts <= self._attempt_limit,
            retry_after_seconds=retry_after_seconds,
        )

    def reset(self, identifier: str) -> None:
        self._backend.delete(_attempt_key(identifier))


def login_throttle_identifier(email: str) -> str:
    return email.strip().casefold()


def _attempt_key(identifier: str) -> str:
    digest = sha256(identifier.encode()).hexdigest()
    return f"{LOGIN_ATTEMPT_KEY_PREFIX}{digest}"
