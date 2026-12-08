from collections.abc import Mapping

import pytest
from apiflask import APIFlask

from conjug_api import create_app
from conjug_api.config import Settings
from conjug_api.modules.system.service import Probe, ReadinessService


class StubProbe:
    def __init__(self, result: bool = True, error: Exception | None = None) -> None:
        self._result = result
        self._error = error

    def check(self) -> bool:
        if self._error is not None:
            raise self._error
        return self._result


def build_app(probes: Mapping[str, Probe]) -> APIFlask:
    settings = Settings(environment="test")
    return create_app(settings, readiness=ReadinessService(probes))


@pytest.fixture
def app() -> APIFlask:
    return build_app({"database": StubProbe(), "valkey": StubProbe()})


def test_liveness_does_not_depend_on_external_services(app: APIFlask) -> None:
    response = app.test_client().get("/health/live")

    assert response.status_code == 200
    assert response.json == {"status": "ok"}


def test_readiness_reports_available_dependencies(app: APIFlask) -> None:
    response = app.test_client().get("/health/ready")

    assert response.status_code == 200
    assert response.json == {
        "status": "ok",
        "dependencies": {"database": "ok", "valkey": "ok"},
    }


@pytest.mark.parametrize("probe", [StubProbe(result=False), StubProbe(error=RuntimeError())])
def test_readiness_fails_when_a_dependency_is_unavailable(probe: StubProbe) -> None:
    app = build_app({"database": probe, "valkey": StubProbe()})

    response = app.test_client().get("/health/ready")

    assert response.status_code == 503
    assert response.json == {
        "status": "unavailable",
        "dependencies": {"database": "unavailable", "valkey": "ok"},
    }


def test_openapi_describes_health_endpoints(app: APIFlask) -> None:
    spec = app.spec

    assert isinstance(spec, dict)
    paths = spec["paths"]
    assert isinstance(paths, dict)
    assert "/health/live" in paths
    assert "/health/ready" in paths
