from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, PlainSerializer

from app.core.time import to_iso

# datetime that is always serialised as ISO 8601 UTC with a trailing "Z"
UTCDateTime = Annotated[datetime, PlainSerializer(lambda v: to_iso(v), return_type=str, when_used="always")]


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ErrorBody(BaseModel):
    code: str
    message: str
    details: list | dict | None = None


class ErrorResponse(BaseModel):
    error: ErrorBody
