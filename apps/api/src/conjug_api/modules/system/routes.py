from typing import cast

from apiflask import APIBlueprint
from flask import current_app

from conjug_api.modules.system.schemas import LivenessResponse, ReadinessResponse
from conjug_api.modules.system.service import ReadinessService

system = APIBlueprint("system", __name__)


@system.get("/health/live")
@system.output(LivenessResponse)
def liveness() -> LivenessResponse:
    return LivenessResponse(status="ok")


@system.get("/health/ready")
@system.output(ReadinessResponse)
@system.doc(responses={503: "A required dependency is unavailable."})
def readiness() -> tuple[ReadinessResponse, int]:
    service = cast(ReadinessService, current_app.extensions["readiness"])
    result = service.check()
    response = ReadinessResponse(
        status="ok" if result.ready else "unavailable",
        dependencies=result.dependencies,
    )
    return response, 200 if result.ready else 503
