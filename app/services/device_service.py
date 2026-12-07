import logging

from app.core.constants import DEVICE_NAMES, SOURCE_SIMULATION
from app.core.errors import AppError
from app.core.time import utcnow
from app.models import DeviceCommand
from app.repositories.device_repo import DeviceRepository
from app.repositories.settings_repo import SettingsRepository
from app.repositories.system_repo import SystemRepository
from app.schemas.devices import CommandOut, DevicesOut
from app.services.base import BaseService
from app.services.device_mapping import normalize, state_to_dict

logger = logging.getLogger(__name__)


def command_out(cmd: DeviceCommand) -> CommandOut:
    return CommandOut(
        id=cmd.id,
        device=cmd.device.name,
        payload=cmd.payload,
        status=cmd.status,
        issued_by=cmd.issued_by,
        created_at=cmd.created_at,
        delivery_count=cmd.delivery_count,
        acknowledged_at=cmd.acknowledged_at,
        ack_message=cmd.ack_message,
    )


class DeviceService(BaseService):
    def __init__(self, db, autocommit: bool = True):
        super().__init__(db, autocommit)
        self.repo = DeviceRepository(db)

    def actuator_dict(self) -> dict:
        states = self.repo.all()
        return {n: state_to_dict(n, states[n].is_on, states[n].value) for n in DEVICE_NAMES}

    def snapshot(self) -> DevicesOut:
        cfg = SettingsRepository(self.db).get()
        states = self.repo.all()
        devices = {}
        for name in DEVICE_NAMES:
            st = states[name]
            devices[name] = {
                **state_to_dict(name, st.is_on, st.value),
                "updated_at": st.updated_at,
                "updated_by": st.updated_by,
            }
        return DevicesOut.model_validate(
            {"mode": cfg.operating_mode, "environment_source": cfg.environment_source, "devices": devices}
        )

    def apply_changes(self, changes: dict, issued_by: str, env_source: str) -> list[DeviceCommand]:
        """Apply desired device states; one DeviceCommand is queued per device that actually changes.

        In simulation mode commands are auto-acknowledged (there is no hardware to ack them).
        """
        states = self.repo.all()
        now = utcnow()
        created: list[DeviceCommand] = []
        for name, requested in changes.items():
            st = states.get(name)
            if st is None or not isinstance(requested, dict) or not requested:
                logger.warning("Ignoring change for unknown/invalid device %r", name)
                continue
            try:
                is_on, value = normalize(name, requested, st.is_on, st.value)
            except (TypeError, ValueError):
                logger.warning("Ignoring invalid change for %s: %r", name, requested)
                continue
            if is_on == st.is_on and abs(value - st.value) < 1e-9:
                continue
            st.is_on, st.value, st.updated_at, st.updated_by = is_on, value, now, issued_by
            cmd = self.repo.create_command(st, state_to_dict(name, is_on, value), issued_by)
            if env_source == SOURCE_SIMULATION:
                cmd.status = "acknowledged"
                cmd.acknowledged_at = now
                cmd.ack_message = "auto-acknowledged (simulation mode)"
            created.append(cmd)
            logger.info("Device %s -> %s (by %s)", name, cmd.payload, issued_by)
        self._commit()
        return created

    def fetch_pending(self, limit: int = 50) -> list[DeviceCommand]:
        """ESP32 polling: returns pending commands and counts the delivery (commands are idempotent)."""
        SystemRepository(self.db).touch_hardware("poll")
        cmds = self.repo.pending(limit)
        for c in cmds:
            c.delivery_count += 1
        self._commit()
        return cmds

    def acknowledge(self, command_id: int, success: bool, message: str | None) -> DeviceCommand:
        cmd = self.repo.get_command(command_id)
        if cmd is None:
            raise AppError(404, "command_not_found", f"Command {command_id} does not exist.")
        if cmd.status != "pending":
            raise AppError(409, "command_not_pending", f"Command {command_id} is already '{cmd.status}'.")
        cmd.status = "acknowledged" if success else "failed"
        cmd.acknowledged_at = utcnow()
        cmd.ack_message = message
        SystemRepository(self.db).touch_hardware("ack")
        self._commit()
        return cmd
