"""Database initialisation and default data (runs automatically at startup)."""
import logging

from sqlalchemy import select

from app.core.config import AppConfig
from app.core.constants import (
    DEFAULT_DEVICE_STATE,
    DEFAULT_SENSOR_STATE,
    DEFAULT_SETTINGS,
    DEVICE_NAMES,
    DEVICE_VALUE_FIELD,
    SOURCE_SIMULATION,
)
from app.core.database import Base
from app.core.time import utcnow

logger = logging.getLogger(__name__)


def init_db(engine, session_factory, config: AppConfig) -> None:
    from app import models  # noqa: F401  (register tables)
    from app.models import DeviceState, SensorReading, Settings, SystemStatus

    Base.metadata.create_all(engine)
    now = utcnow()
    with session_factory() as db:
        if db.get(Settings, 1) is None:
            db.add(Settings(id=1, **DEFAULT_SETTINGS))
            logger.info("Seeded default settings")

        existing = {d.name for d in db.scalars(select(DeviceState))}
        for name in DEVICE_NAMES:
            if name not in existing:
                field = DEVICE_VALUE_FIELD[name]
                default = DEFAULT_DEVICE_STATE[name]
                db.add(
                    DeviceState(
                        name=name,
                        is_on=bool(default.get("is_on", False)),
                        value=float(default.get(field, 0)) if field else 0.0,
                        updated_at=now,
                        updated_by="system",
                    )
                )

        status = db.get(SystemStatus, 1)
        if status is None:
            status = SystemStatus(id=1)
            db.add(status)
        status.started_at = now
        status.simulation_running = config.simulation_autostart
        status.hardware_connected = False
        status.updated_at = now

        has_sim = db.scalars(
            select(SensorReading.id).where(SensorReading.source == SOURCE_SIMULATION).limit(1)
        ).first()
        if has_sim is None:
            db.add(SensorReading(timestamp=now, source=SOURCE_SIMULATION, **DEFAULT_SENSOR_STATE))
        db.commit()
    logger.info("Database ready (%s)", config.database_url)
