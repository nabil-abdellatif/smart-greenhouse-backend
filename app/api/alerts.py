from typing import Literal

from fastapi import APIRouter, Query

from app.api.deps import DbSession
from app.core.errors import AppError
from app.repositories.alert_repo import AlertRepository
from app.schemas.alerts import AlertListOut, AlertOut, AlertPatch, ReadAllOut

router = APIRouter(prefix="/alerts", tags=["Alerts"])


@router.get("", response_model=AlertListOut, summary="List alerts (newest first)")
def list_alerts(
    db: DbSession,
    unread_only: bool = False,
    severity: Literal["info", "warning", "critical"] | None = None,
    limit: int = Query(50, ge=1, le=500),
):
    repo = AlertRepository(db)
    rows = repo.list(unread_only=unread_only, severity=severity, limit=limit)
    return AlertListOut(count=len(rows), unread_count=repo.unread_count(), items=rows)


@router.post("/read-all", response_model=ReadAllOut, summary="Mark all alerts as read")
def read_all(db: DbSession):
    n = AlertRepository(db).mark_all_read()
    db.commit()
    return ReadAllOut(updated=n)


@router.patch("/{alert_id}", response_model=AlertOut, summary="Mark one alert read/unread")
def patch_alert(alert_id: int, payload: AlertPatch, db: DbSession):
    alert = AlertRepository(db).get(alert_id)
    if alert is None:
        raise AppError(404, "alert_not_found", f"Alert {alert_id} does not exist.")
    alert.is_read = payload.is_read
    db.commit()
    return alert
