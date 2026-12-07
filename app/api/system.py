from typing import Literal

from fastapi import APIRouter, Request

from app.api.deps import Config, DbSession, Manager
from app.core.errors import AppError
from app.repositories.system_repo import PredictionRepository
from app.schemas.system import PredictionOut, SystemStatusOut
from app.services import events as ev
from app.services.system_service import SystemService

router = APIRouter(tags=["System"])


@router.get("/system/status", response_model=SystemStatusOut, summary="Loop, mode and hardware status")
def system_status(db: DbSession, config: Config):
    return SystemService(db, config).to_out()


@router.post("/system/simulation/{action}", response_model=SystemStatusOut, summary="Start / stop / reset the simulation")
def simulation_control(action: Literal["start", "stop", "reset"], request: Request, db: DbSession, config: Config, manager: Manager):
    service = SystemService(db, config)
    if action == "reset":
        request.app.state.orchestrator.reset_simulation()
    else:
        service.set_simulation_running(action == "start")
    out = service.to_out()
    manager.publish(*ev.status_event(db, config))
    return out


@router.get("/predictions/latest", response_model=PredictionOut, summary="Most recent prediction", tags=["Predictions"])
def latest_prediction(db: DbSession):
    pred = PredictionRepository(db).latest()
    if pred is None:
        raise AppError(404, "no_predictions", "No prediction has been produced yet.")
    return ev.prediction_out(pred)
