from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models import Alert


class AlertRepository:
    def __init__(self, db: Session):
        self.db = db

    def add(self, category: str, severity: str, message: str) -> Alert:
        alert = Alert(category=category, severity=severity, message=message[:255])
        self.db.add(alert)
        self.db.flush()
        return alert

    def get(self, alert_id: int) -> Alert | None:
        return self.db.get(Alert, alert_id)

    def last(self, category: str, severity: str) -> Alert | None:
        stmt = (
            select(Alert)
            .where(Alert.category == category, Alert.severity == severity)
            .order_by(Alert.id.desc())
            .limit(1)
        )
        return self.db.scalars(stmt).first()

    def list(self, *, unread_only: bool = False, severity: str | None = None, limit: int = 50) -> list[Alert]:
        stmt = select(Alert)
        if unread_only:
            stmt = stmt.where(Alert.is_read.is_(False))
        if severity:
            stmt = stmt.where(Alert.severity == severity)
        return list(self.db.scalars(stmt.order_by(Alert.id.desc()).limit(limit)))

    def unread_count(self) -> int:
        return self.db.scalar(select(func.count()).select_from(Alert).where(Alert.is_read.is_(False))) or 0

    def mark_all_read(self) -> int:
        res = self.db.execute(update(Alert).where(Alert.is_read.is_(False)).values(is_read=True))
        return res.rowcount or 0
