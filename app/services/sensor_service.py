import logging

from app.core.constants import SOURCE_HARDWARE, SOURCE_SIMULATION
from app.core.errors import AppError
from app.core.time import to_naive_utc, utcnow
from app.models import SensorReading
from app.repositories.sensor_repo import SensorRepository
from app.repositories.settings_repo import SettingsRepository
from app.repositories.system_repo import SystemRepository
from app.schemas.sensors import SensorReadingIn
from app.services.base import BaseService

logger = logging.getLogger(__name__)


class SensorService(BaseService):
    def __init__(self, db, autocommit: bool = True):
        super().__init__(db, autocommit)
        self.repo = SensorRepository(db)

    def ingest(self, payload: SensorReadingIn) -> SensorReading:
        """Store a reading.

        Source protection: a 'simulation' reading is refused while the environment source is 'hardware',
        so simulated data can never overwrite/pose as live hardware data.
        """
        cfg = SettingsRepository(self.db).get()
        if payload.source == SOURCE_SIMULATION and cfg.environment_source != SOURCE_SIMULATION:
            raise AppError(
                409,
                "simulation_blocked",
                "Environment source is 'hardware'; simulation readings are not accepted.",
            )
        ts = to_naive_utc(payload.timestamp) if payload.timestamp else utcnow()
        values = payload.model_dump(include={"temperature", "humidity", "soil_moisture", "light_intensity"})
        reading = self.repo.add(values, payload.source, ts)
        if payload.source == SOURCE_HARDWARE:
            SystemRepository(self.db).touch_hardware("reading")
        self._commit()
        return reading
