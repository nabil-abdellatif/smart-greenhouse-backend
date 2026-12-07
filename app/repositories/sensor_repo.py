from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.constants import SENSOR_KEYS
from app.models import SensorReading


class SensorRepository:
    def __init__(self, db: Session):
        self.db = db

    def add(self, values: dict, source: str, timestamp: datetime) -> SensorReading:
        row = SensorReading(timestamp=timestamp, source=source, **{k: float(values[k]) for k in SENSOR_KEYS})
        self.db.add(row)
        self.db.flush()
        return row

    def latest(self, source: str | None = None) -> SensorReading | None:
        stmt = select(SensorReading).order_by(SensorReading.timestamp.desc(), SensorReading.id.desc()).limit(1)
        if source:
            stmt = stmt.where(SensorReading.source == source)
        return self.db.scalars(stmt).first()

    def history(
        self,
        *,
        source: str | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
        limit: int = 100,
        descending: bool = True,
    ) -> list[SensorReading]:
        stmt = select(SensorReading)
        if source:
            stmt = stmt.where(SensorReading.source == source)
        if start:
            stmt = stmt.where(SensorReading.timestamp >= start)
        if end:
            stmt = stmt.where(SensorReading.timestamp <= end)
        order = (SensorReading.timestamp.desc(), SensorReading.id.desc()) if descending else (
            SensorReading.timestamp.asc(), SensorReading.id.asc())
        return list(self.db.scalars(stmt.order_by(*order).limit(limit)))

    def recent(self, source: str, limit: int) -> list[SensorReading]:
        """Newest `limit` readings of a source, returned oldest -> newest."""
        rows = self.history(source=source, limit=limit, descending=True)
        return list(reversed(rows))
