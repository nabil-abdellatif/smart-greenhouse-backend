from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.constants import DEFAULT_SETTINGS
from app.schemas.common import ORMModel, UTCDateTime


class SettingsBase(BaseModel):
    operating_mode: Literal["auto", "manual"]
    environment_source: Literal["simulation", "hardware"]
    temperature_max: float = Field(ge=-10, le=60)
    temperature_min: float = Field(ge=-10, le=60)
    humidity_max: float = Field(ge=0, le=100)
    humidity_min: float = Field(ge=0, le=100)
    soil_moisture_min: float = Field(ge=0, le=100)
    light_min: float = Field(ge=0, le=100)
    hysteresis_temperature: float = Field(ge=0, le=20)
    hysteresis_humidity: float = Field(ge=0, le=50)
    hysteresis_soil_moisture: float = Field(ge=0, le=50)
    hysteresis_light: float = Field(ge=0, le=100)

    @model_validator(mode="after")
    def _ranges(self):
        if self.temperature_min >= self.temperature_max:
            raise ValueError("temperature_min must be lower than temperature_max")
        if self.humidity_min >= self.humidity_max:
            raise ValueError("humidity_min must be lower than humidity_max")
        return self


class SettingsIn(SettingsBase):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": DEFAULT_SETTINGS})


class SettingsOut(SettingsBase, ORMModel):
    updated_at: UTCDateTime
