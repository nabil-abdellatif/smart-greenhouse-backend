"""Builders for WebSocket event payloads: each returns (event_type, json_ready_dict)."""
from app.repositories.sensor_repo import SensorRepository
from app.repositories.settings_repo import SettingsRepository
from app.repositories.system_repo import PredictionRepository
from app.schemas.alerts import AlertOut
from app.schemas.sensors import SensorReadingOut, SensorValues
from app.schemas.system import PredictionOut
from app.services.device_service import DeviceService
from app.services.system_service import SystemService

Event = tuple[str, dict]


def sensor_event(reading) -> Event:
    return "sensor_update", SensorReadingOut.model_validate(reading).model_dump(mode="json")


def device_event(db) -> Event:
    return "device_update", DeviceService(db, autocommit=False).snapshot().model_dump(mode="json")


def alert_event(alert) -> Event:
    return "alert", AlertOut.model_validate(alert).model_dump(mode="json")


def status_event(db, config) -> Event:
    return "system_status", SystemService(db, config, autocommit=False).to_out().model_dump(mode="json")


def prediction_out(p) -> PredictionOut:
    return PredictionOut(
        id=p.id,
        created_at=p.created_at,
        source=p.source,
        horizon_seconds=p.horizon_seconds,
        values=SensorValues(
            temperature=p.temperature, humidity=p.humidity,
            soil_moisture=p.soil_moisture, light_intensity=p.light_intensity,
        ),
        trend=p.trend or {},
        confidence=p.confidence,
        algorithm=p.algorithm,
    )


def prediction_event(pred) -> Event:
    return "prediction_update", prediction_out(pred).model_dump(mode="json")


def build_snapshot(db, config) -> list[Event]:
    """Sent to every client right after it connects."""
    events = [status_event(db, config), device_event(db)]
    cfg = SettingsRepository(db).get()
    latest = SensorRepository(db).latest(cfg.environment_source)
    if latest:
        events.append(sensor_event(latest))
    pred = PredictionRepository(db).latest()
    if pred:
        events.append(prediction_event(pred))
    return events
