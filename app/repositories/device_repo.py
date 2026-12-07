from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import DeviceCommand, DeviceState


class DeviceRepository:
    def __init__(self, db: Session):
        self.db = db

    def all(self) -> dict[str, DeviceState]:
        return {d.name: d for d in self.db.scalars(select(DeviceState))}

    def create_command(self, device: DeviceState, payload: dict, issued_by: str) -> DeviceCommand:
        cmd = DeviceCommand(device=device, payload=payload, issued_by=issued_by, status="pending")
        self.db.add(cmd)
        self.db.flush()
        return cmd

    def get_command(self, command_id: int) -> DeviceCommand | None:
        return self.db.get(DeviceCommand, command_id)

    def pending(self, limit: int = 50) -> list[DeviceCommand]:
        stmt = select(DeviceCommand).where(DeviceCommand.status == "pending").order_by(DeviceCommand.id).limit(limit)
        return list(self.db.scalars(stmt))

    def expire_older_than(self, cutoff: datetime) -> int:
        stmt = (
            update(DeviceCommand)
            .where(DeviceCommand.status == "pending", DeviceCommand.created_at < cutoff)
            .values(status="expired")
        )
        return self.db.execute(stmt).rowcount or 0
