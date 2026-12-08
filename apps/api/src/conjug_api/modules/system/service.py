import logging
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from conjug_api.modules.system.schemas import DependencyStatus

logger = logging.getLogger(__name__)


class Probe(Protocol):
    def check(self) -> bool: ...


@dataclass(frozen=True, slots=True)
class ReadinessResult:
    ready: bool
    dependencies: dict[str, DependencyStatus]


class ReadinessService:
    def __init__(self, probes: Mapping[str, Probe]) -> None:
        self._probes = dict(probes)

    def check(self) -> ReadinessResult:
        dependencies: dict[str, DependencyStatus] = {}
        for name, probe in self._probes.items():
            try:
                dependencies[name] = "ok" if probe.check() else "unavailable"
            except Exception:
                logger.exception("Readiness probe failed", extra={"dependency": name})
                dependencies[name] = "unavailable"

        return ReadinessResult(
            ready=all(status == "ok" for status in dependencies.values()),
            dependencies=dependencies,
        )
