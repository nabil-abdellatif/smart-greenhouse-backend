from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import ORMModel, UTCDateTime


class SensorReadingIn(BaseModel):
    """Payload sent by the ESP32 (source defaults to 'hardware')."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {"temperature": 26.4, "humidity": 62.0, "soil_moisture": 47.5, "light_intensity": 71.0}
        },
    )

    temperature: float = Field(ge=-40, le=80, description="Celsius")
    humidity: float = Field(ge=0, le=100, description="Percent")
    soil_moisture: float = Field(ge=0, le=100, description="Percent")
    light_intensity: float = Field(ge=0, le=100, description="Percent")
    timestamp: datetime | None = Field(None, description="Optional ISO 8601; server time is used if omitted")
    source: Literal["simulation", "hardware"] = "hardware"


class SensorValues(BaseModel):
    temperature: float
    humidity: float
    soil_moisture: float
    light_intensity: float


class SensorReadingOut(ORMModel):
    id: int
    timestamp: UTCDateTime
    temperature: float
    humidity: float
    soil_moisture: float
    light_intensity: float
    source: Literal["simulation", "hardware"]


class SensorHistoryOut(BaseModel):
    count: int
    items: list[SensorReadingOut]
