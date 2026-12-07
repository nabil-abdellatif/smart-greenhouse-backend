from app.core.time import utcnow
from app.iot.hardware import is_connected
from app.repositories.settings_repo import SettingsRepository
from app.repositories.system_repo import SystemRepository
from app.schemas.system import SystemStatusOut
from app.services.base import BaseService


class SystemService(BaseService):
    def __init__(self, db, config, autocommit: bool = True):
        super().__init__(db, autocommit)
        self.config = config
        self.repo = SystemRepository(db)

    def status(self):
        return self.repo.status()

    def hardware_connected(self) -> bool:
        return is_connected(self.status().last_hardware_seen, utcnow(), self.config.hardware_timeout_seconds)

    def set_simulation_running(self, running: bool) -> None:
        st = self.status()
        st.simulation_running = running
        st.updated_at = utcnow()
        self._commit()

    def to_out(self) -> SystemStatusOut:
        st = self.status()
        cfg = SettingsRepository(self.db).get()
        now = utcnow()
        return SystemStatusOut(
            operating_mode=cfg.operating_mode,
            environment_source=cfg.environment_source,
            simulation_running=st.simulation_running,
            hardware_connected=self.hardware_connected(),
            last_hardware_seen=st.last_hardware_seen,
            last_command_poll=st.last_command_poll,
            last_tick_at=st.last_tick_at,
            tick_count=st.tick_count,
            tick_interval_seconds=self.config.tick_interval_seconds,
            started_at=st.started_at,
            uptime_seconds=round((now - st.started_at).total_seconds(), 1),
            server_time=now,
        )
