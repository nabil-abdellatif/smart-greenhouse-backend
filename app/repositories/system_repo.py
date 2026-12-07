from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.time import utcnow
from app.models import Prediction, SystemStatus


class SystemRepository:
    def __init__(self, db: Session):
        self.db = db

    def status(self) -> SystemStatus:
        return self.db.get(SystemStatus, 1)

    def touch_hardware(self, kind: str) -> None:
        """Record that the ESP32 talked to us (kind = 'reading' | 'poll' | 'ack')."""
        st = self.status()
        now = utcnow()
        st.last_hardware_seen = now
        st.hardware_connected = True
        if kind == "poll":
            st.last_command_poll = now
        st.updated_at = now


class PredictionRepository:
    def __init__(self, db: Session):
        self.db = db

    def add(self, result: dict, source: str) -> Prediction:
        values = result["values"]
        row = Prediction(
            source=source,
            horizon_seconds=int(result.get("horizon_seconds", 0)),
            temperature=float(values["temperature"]),
            humidity=float(values["humidity"]),
            soil_moisture=float(values["soil_moisture"]),
            light_intensity=float(values["light_intensity"]),
            trend={str(k): str(v) for k, v in (result.get("trend") or {}).items()},
            confidence=float(result.get("confidence", 0.0)),
            algorithm=str(result.get("algorithm", "unknown"))[:64],
        )
        self.db.add(row)
        self.db.flush()
        return row

    def latest(self) -> Prediction | None:
        return self.db.scalars(select(Prediction).order_by(Prediction.id.desc()).limit(1)).first()
