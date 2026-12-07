from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Query

from app.api.deps import DbSession, Manager
from app.core.errors import AppError
from app.core.time import to_naive_utc
from app.repositories.sensor_repo import SensorRepository
from app.repositories.settings_repo import SettingsRepository
from app.schemas.sensors import SensorHistoryOut, SensorReadingIn, SensorReadingOut
from app.services import events as ev
from app.services.sensor_service import SensorService

router = APIRouter(prefix="/sensors", tags=["Sensors"])
Source = Literal["simulation", "hardware"]


@router.post("/readings", response_model=SensorReadingOut, status_code=201, summary="Ingest a sensor reading (ESP32)")
def post_reading(payload: SensorReadingIn, db: DbSession, manager: Manager):
    reading = SensorService(db).ingest(payload)
    cfg = SettingsRepository(db).get()
    if reading.source == cfg.environment_source:  # only the active source is broadcast
        manager.publish(*ev.sensor_event(reading))
    return reading


@router.get("/latest", response_model=SensorReadingOut, summary="Latest reading of the active source")
def get_latest(db: DbSession, source: Source | None = Query(None, description="Defaults to the active environment source")):
    src = source or SettingsRepository(db).get().environment_source
    reading = SensorRepository(db).latest(src)
    if reading is None:
        raise AppError(404, "no_readings", f"No readings available yet for source '{src}'.")
    return reading


@router.get("/history", response_model=SensorHistoryOut, summary="Historical readings")
def get_history(
    db: DbSession,
    source: Source | None = None,
    start: datetime | None = Query(None, description="ISO 8601, inclusive"),
    end: datetime | None = Query(None, description="ISO 8601, inclusive"),
    limit: int = Query(100, ge=1, le=1000),
    order: Literal["asc", "desc"] = "desc",
):
    rows = SensorRepository(db).history(
        source=source,
        start=to_naive_utc(start) if start else None,
        end=to_naive_utc(end) if end else None,
        limit=limit,
        descending=(order == "desc"),
    )
    return SensorHistoryOut(count=len(rows), items=rows)
