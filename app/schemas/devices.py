from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.common import UTCDateTime


class _Update(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def _not_empty(self):
        if not self.model_fields_set:
            raise ValueError("at least one field must be provided")
        return self


class FanUpdate(_Update):
    is_on: bool | None = None
    speed: int | None = Field(None, ge=0, le=100)


class WaterPumpUpdate(_Update):
    is_on: bool | None = None


class GrowLightUpdate(_Update):
    is_on: bool | None = None
    intensity: int | None = Field(None, ge=0, le=100)


class ServoUpdate(_Update):
    angle: int | None = Field(None, ge=0, le=180)


class DevicesPatch(BaseModel):
    """Partial update; only the devices you list are changed. Requires manual mode."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={"example": {"fan": {"is_on": True, "speed": 70}, "servo": {"angle": 90}}},
    )
    fan: FanUpdate | None = None
    water_pump: WaterPumpUpdate | None = None
    grow_light: GrowLightUpdate | None = None
    servo: ServoUpdate | None = None

    @model_validator(mode="after")
    def _at_least_one(self):
        if not self.model_fields_set:
            raise ValueError("at least one device must be provided")
        return self

    def to_changes(self) -> dict[str, dict]:
        return {
            name: getattr(self, name).model_dump(exclude_unset=True)
            for name in self.model_fields_set
            if getattr(self, name) is not None
        }


class _Meta(BaseModel):
    updated_at: UTCDateTime
    updated_by: str


class FanOut(_Meta):
    is_on: bool
    speed: int


class WaterPumpOut(_Meta):
    is_on: bool


class GrowLightOut(_Meta):
    is_on: bool
    intensity: int


class ServoOut(_Meta):
    angle: int


class DevicesState(BaseModel):
    fan: FanOut
    water_pump: WaterPumpOut
    grow_light: GrowLightOut
    servo: ServoOut


class DevicesOut(BaseModel):
    mode: Literal["auto", "manual"]
    environment_source: Literal["simulation", "hardware"]
    devices: DevicesState


class CommandOut(BaseModel):
    id: int
    device: str
    payload: dict
    status: Literal["pending", "acknowledged", "failed", "expired"]
    issued_by: str
    created_at: UTCDateTime
    delivery_count: int
    acknowledged_at: UTCDateTime | None = None
    ack_message: str | None = None


class DevicesPatchOut(DevicesOut):
    commands: list[CommandOut]


class PendingCommandsOut(BaseModel):
    count: int
    commands: list[CommandOut]


class CommandAckIn(BaseModel):
    model_config = ConfigDict(
        extra="forbid", json_schema_extra={"example": {"success": True, "message": "applied"}}
    )
    success: bool = True
    message: str | None = Field(None, max_length=255)
