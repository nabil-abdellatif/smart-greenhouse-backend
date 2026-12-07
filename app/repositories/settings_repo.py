from sqlalchemy.orm import Session

from app.core.constants import DEFAULT_SETTINGS
from app.models import Settings


class SettingsRepository:
    def __init__(self, db: Session):
        self.db = db

    def get(self) -> Settings:
        return self.db.get(Settings, 1)

    def update(self, data: dict) -> Settings:
        row = self.get()
        for key, value in data.items():
            setattr(row, key, value)
        self.db.flush()
        return row

    @staticmethod
    def to_dict(row: Settings) -> dict:
        return {key: getattr(row, key) for key in DEFAULT_SETTINGS}
