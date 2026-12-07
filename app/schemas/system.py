from typing import Literal

from pydantic import BaseModel

from app.schemas.common import UTCDateTime
from app.schemas.sensors import SensorValues


class SystemStatusOut(BaseModel):
    operating_mode: Literal["auto", "manual"]
    environment_source: Literal["simulation", "hardware"]
    simulation_running: bool
    hardware_connected: bool
    last_hardware_seen: UTCDateTime | None
    last_command_poll: UTCDateTime | None
    last_tick_at: UTCDateTime | None
    tick_count: int
    tick_interval_seconds: float
    started_at: UTCDateTime
    uptime_seconds: float
    server_time: UTCDateTime


class PredictionOut(BaseModel):
    id: int
    created_at: UTCDateTime
    source: str
    horizon_seconds: int
    values: SensorValues
    trend: dict[str, str]
    confidence: float
    algorithm: str
