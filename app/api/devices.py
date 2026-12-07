from fastapi import APIRouter, Query

from app.api.deps import Config, DbSession, Manager
from app.core.errors import AppError
from app.repositories.settings_repo import SettingsRepository
from app.schemas.devices import (
    CommandAckIn,
    CommandOut,
    DevicesOut,
    DevicesPatch,
    DevicesPatchOut,
    PendingCommandsOut,
)
from app.services import events as ev
from app.services.alert_service import AlertService
from app.services.device_service import DeviceService, command_out

router = APIRouter(prefix="/devices", tags=["Devices"])


@router.get("", response_model=DevicesOut, summary="Current device states")
def get_devices(db: DbSession):
    return DeviceService(db).snapshot()


@router.patch("", response_model=DevicesPatchOut, summary="Manual device control (manual mode only)")
def patch_devices(payload: DevicesPatch, db: DbSession, manager: Manager):
    cfg = SettingsRepository(db).get()
    if cfg.operating_mode != "manual":
        raise AppError(
            409,
            "manual_mode_required",
            "Devices can only be controlled manually while operating_mode is 'manual'. Change it with PUT /api/v1/settings.",
        )
    service = DeviceService(db)
    commands = service.apply_changes(payload.to_changes(), "manual", cfg.environment_source)
    snapshot = service.snapshot()
    if commands:
        manager.publish(*ev.device_event(db))
    return DevicesPatchOut(**snapshot.model_dump(), commands=[command_out(c) for c in commands])


@router.get("/commands/pending", response_model=PendingCommandsOut, summary="ESP32: poll pending commands (every 1 s)")
def pending_commands(db: DbSession, limit: int = Query(50, ge=1, le=200)):
    cmds = DeviceService(db).fetch_pending(limit)
    return PendingCommandsOut(count=len(cmds), commands=[command_out(c) for c in cmds])


@router.post("/commands/{command_id}/ack", response_model=CommandOut, summary="ESP32: acknowledge a command")
def ack_command(command_id: int, payload: CommandAckIn, db: DbSession, config: Config, manager: Manager):
    cmd = DeviceService(db).acknowledge(command_id, payload.success, payload.message)
    out = command_out(cmd)
    if not payload.success:
        alert = AlertService(db, config).raise_alert(
            f"command_failed_{out.device}", "warning",
            f"Hardware failed to execute command {out.id} for {out.device}: {payload.message or 'no details'}",
        )
        if alert:
            manager.publish(*ev.alert_event(alert))
    return out
