from typing import Literal

from pydantic import BaseModel, ConfigDict

DependencyStatus = Literal["ok", "unavailable"]


class LivenessResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ok"]


class ReadinessResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: DependencyStatus
    dependencies: dict[str, DependencyStatus]
