from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.schemas.common import ORMModel, UTCDateTime


class AlertOut(ORMModel):
    id: int
    created_at: UTCDateTime
    severity: Literal["info", "warning", "critical"]
    category: str
    message: str
    is_read: bool


class AlertPatch(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": {"is_read": True}})
    is_read: bool


class AlertListOut(BaseModel):
    count: int
    unread_count: int
    items: list[AlertOut]


class ReadAllOut(BaseModel):
    updated: int
