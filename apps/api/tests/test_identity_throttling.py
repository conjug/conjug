import pytest

from conjug_api.modules.identity.throttling import (
    LOGIN_ATTEMPT_KEY_PREFIX,
    LoginThrottle,
    login_throttle_identifier,
)


class MemoryLoginThrottleBackend:
    def __init__(self) -> None:
        self.attempts: dict[str, int] = {}
        self.windows: dict[str, int] = {}

    def increment(self, key: str, window_seconds: int) -> tuple[int, int]:
        self.attempts[key] = self.attempts.get(key, 0) + 1
        self.windows[key] = window_seconds
        return self.attempts[key], window_seconds

    def delete(self, key: str) -> None:
        self.attempts.pop(key, None)
        self.windows.pop(key, None)


def test_login_throttle_blocks_attempts_above_the_limit() -> None:
    backend = MemoryLoginThrottleBackend()
    throttle = LoginThrottle(backend, attempt_limit=2, window_seconds=900)

    first = throttle.begin("learner@example.com")
    second = throttle.begin("learner@example.com")
    blocked = throttle.begin("learner@example.com")

    assert first.allowed is True
    assert second.allowed is True
    assert blocked.allowed is False
    assert blocked.retry_after_seconds == 900
    assert next(iter(backend.windows.values())) == 900


def test_login_throttle_keys_do_not_contain_the_identifier() -> None:
    backend = MemoryLoginThrottleBackend()
    throttle = LoginThrottle(backend, attempt_limit=1, window_seconds=900)

    throttle.begin("learner@example.com")

    key = next(iter(backend.attempts))
    assert key.startswith(LOGIN_ATTEMPT_KEY_PREFIX)
    assert "learner@example.com" not in key


def test_successful_login_can_reset_the_counter() -> None:
    backend = MemoryLoginThrottleBackend()
    throttle = LoginThrottle(backend, attempt_limit=1, window_seconds=900)
    throttle.begin("learner@example.com")

    throttle.reset("learner@example.com")

    assert throttle.begin("learner@example.com").allowed is True


def test_login_identifier_normalization_is_stable() -> None:
    assert login_throttle_identifier(" Learner@Example.COM ") == "learner@example.com"


def test_login_throttle_rejects_invalid_configuration() -> None:
    backend = MemoryLoginThrottleBackend()

    for attempt_limit, window_seconds in ((0, 900), (1, 0)):
        with pytest.raises(ValueError, match="positive"):
            LoginThrottle(
                backend,
                attempt_limit=attempt_limit,
                window_seconds=window_seconds,
            )
