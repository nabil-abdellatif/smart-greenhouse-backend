from fastapi import APIRouter

from app.api.deps import Config, DbSession, Manager
from app.repositories.settings_repo import SettingsRepository
from app.schemas.settings import SettingsIn, SettingsOut
from app.services import events as ev

router = APIRouter(prefix="/settings", tags=["Settings"])


@router.get("", response_model=SettingsOut, summary="Operating mode, environment source, thresholds")
def get_settings(db: DbSession):
    return SettingsRepository(db).get()


@router.put("", response_model=SettingsOut, summary="Replace all settings")
def put_settings(payload: SettingsIn, db: DbSession, config: Config, manager: Manager):
    repo = SettingsRepository(db)
    row = repo.update(payload.model_dump())
    db.commit()
    manager.publish_many([ev.status_event(db, config), ev.device_event(db)])
    return row
