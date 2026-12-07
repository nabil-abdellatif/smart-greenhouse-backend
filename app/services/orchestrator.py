"""Background orchestration loop (every TICK_INTERVAL_SECONDS, default 2 s).

One tick:  hardware link check -> expire stale commands -> (simulation step | take latest hardware reading)
           -> automatic control (auto mode only) -> alerts -> prediction (every N ticks) -> status
All DB work of a tick is one transaction; WebSocket events are published only after it commits.

Source protection: simulated readings are produced ONLY while environment_source == 'simulation'.
"""
import asyncio
import copy
import logging
import math
import threading
import time
from datetime import timedelta

from app.core.config import AppConfig
from app.core.constants import (
    DEFAULT_DEVICE_STATE,
    DEFAULT_SENSOR_STATE,
    MODE_AUTO,
    SENSOR_KEYS,
    SENSOR_RANGES,
    SOURCE_HARDWARE,
    SOURCE_SIMULATION,
)
from app.core.errors import AppError
from app.core.time import utcnow
from app.repositories.sensor_repo import SensorRepository
from app.repositories.settings_repo import SettingsRepository
from app.repositories.system_repo import PredictionRepository
from app.services import events as ev
from app.services.alert_service import AlertService
from app.services.device_service import DeviceService
from app.services.system_service import SystemService
from app.websocket.manager import ConnectionManager

logger = logging.getLogger(__name__)


def sanitize_state(new: dict, fallback: dict) -> dict:
    """Validate a state returned by a (teammate-supplied) simulator: numeric, finite, clamped."""
    clean = {}
    for key in SENSOR_KEYS:
        lo, hi = SENSOR_RANGES[key]
        try:
            value = float(new[key])
            if not math.isfinite(value):
                raise ValueError("not finite")
        except (KeyError, TypeError, ValueError):
            logger.warning("Simulator returned invalid %s; keeping previous value", key)
            value = float(fallback[key])
        clean[key] = max(lo, min(hi, value))
    return clean


class Orchestrator:
    def __init__(self, session_factory, config: AppConfig, manager: ConnectionManager, simulator, controller, predictor):
        self.session_factory = session_factory
        self.config = config
        self.manager = manager
        self.simulator = simulator
        self.controller = controller
        self.predictor = predictor
        self._task: asyncio.Task | None = None
        self._lock = threading.Lock()

    # lifecycle -------------------------------------------------------
    @property
    def running(self) -> bool:
        return self._task is not None and not self._task.done()

    async def start(self) -> None:
        if self.running:
            return
        self._task = asyncio.create_task(self._run(), name="greenhouse-orchestrator")
        logger.info("Orchestrator started (interval %.2fs)", self.config.tick_interval_seconds)

    async def stop(self) -> None:
        task, self._task = self._task, None
        if task is None:
            return
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        # wait for a tick that may still be running in its worker thread
        await asyncio.to_thread(lambda: (self._lock.acquire(), self._lock.release()))
        logger.info("Orchestrator stopped")

    async def _run(self) -> None:
        interval = self.config.tick_interval_seconds
        while True:
            started = time.monotonic()
            try:
                await asyncio.to_thread(self.run_tick)
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001 - the loop must survive any single failure
                logger.exception("Tick failed")
            await asyncio.sleep(max(0.0, interval - (time.monotonic() - started)))

    # one tick --------------------------------------------------------
    def run_tick(self, dt_seconds: float | None = None) -> dict:
        dt = dt_seconds if dt_seconds is not None else self.config.tick_interval_seconds
        events: list[tuple[str, dict]] = []
        summary = {"source": None, "reading_id": None, "device_changes": [], "alerts": 0, "prediction": False}

        with self._lock, self.session_factory() as db:
            now = utcnow()
            cfg = SettingsRepository(db).get()
            system = SystemService(db, self.config, autocommit=False)
            status = system.status()
            devices = DeviceService(db, autocommit=False)
            alerts = AlertService(db, self.config, autocommit=False)
            sensors = SensorRepository(db)
            source = cfg.environment_source
            summary["source"] = source

            connected = system.hardware_connected()
            status.hardware_connected = connected
            devices.repo.expire_older_than(now - timedelta(seconds=self.config.command_ttl_seconds))

            reading = None
            can_control = False
            if source == SOURCE_SIMULATION:
                if status.simulation_running:
                    reading = self._simulate(sensors, devices, dt, now)
                    events.append(ev.sensor_event(reading))
                    can_control = True
            else:  # hardware: never simulate; use the latest fresh hardware reading
                latest = sensors.latest(SOURCE_HARDWARE)
                if latest and (now - latest.timestamp).total_seconds() <= self.config.hardware_timeout_seconds:
                    reading = latest
                    can_control = True

            reading_dict = {k: getattr(reading, k) for k in SENSOR_KEYS} if reading else None
            if reading:
                summary["reading_id"] = reading.id

            if can_control and cfg.operating_mode == MODE_AUTO and reading_dict:
                try:
                    decisions = self.controller.decide(
                        dict(reading_dict), SettingsRepository.to_dict(cfg), copy.deepcopy(devices.actuator_dict())
                    )
                except Exception:  # noqa: BLE001
                    logger.exception("Controller failed; skipping automatic control this tick")
                    decisions = {}
                if decisions:
                    changed = devices.apply_changes(decisions, "auto", source)
                    if changed:
                        summary["device_changes"] = [c.device.name for c in changed]
                        events.append(ev.device_event(db))

            new_alerts = alerts.evaluate(reading_dict, cfg, hardware_offline=(source == SOURCE_HARDWARE and not connected))
            summary["alerts"] = len(new_alerts)
            events.extend(ev.alert_event(a) for a in new_alerts)

            status.tick_count += 1
            if reading and status.tick_count % max(1, self.config.prediction_every_n_ticks) == 0:
                pred = self._predict(db, sensors, reading.source)
                if pred is not None:
                    summary["prediction"] = True
                    events.append(ev.prediction_event(pred))

            status.last_tick_at = now
            status.updated_at = now
            db.flush()
            events.append(ev.status_event(db, self.config))
            db.commit()

        self.manager.publish_many(events)
        return summary

    def _simulate(self, sensors: SensorRepository, devices: DeviceService, dt: float, now):
        last = sensors.latest(SOURCE_SIMULATION)
        state = {k: getattr(last, k) for k in SENSOR_KEYS} if last else dict(DEFAULT_SENSOR_STATE)
        new = self.simulator.step(dict(state), copy.deepcopy(devices.actuator_dict()), dt)
        return sensors.add(sanitize_state(new, state), SOURCE_SIMULATION, now)

    def _predict(self, db, sensors: SensorRepository, source: str):
        rows = sensors.recent(source, 60)
        history = [
            {"timestamp": r.timestamp.isoformat(), **{k: getattr(r, k) for k in SENSOR_KEYS}, "source": r.source}
            for r in rows
        ]
        try:
            result = self.predictor.predict(history)
            if not result:
                return None
            return PredictionRepository(db).add(result, source)
        except Exception:  # noqa: BLE001
            logger.exception("Predictor failed; skipping prediction this tick")
            return None

    # simulation controls --------------------------------------------
    def reset_simulation(self) -> None:
        """Back to the initial state: engine reset, all devices off, default sensor reading."""
        with self._lock, self.session_factory() as db:
            cfg = SettingsRepository(db).get()
            if cfg.environment_source != SOURCE_SIMULATION:
                raise AppError(409, "simulation_blocked", "Reset is only allowed while the environment source is 'simulation'.")
            reset = getattr(self.simulator, "reset", None)
            if callable(reset):
                reset()
            DeviceService(db, autocommit=False).apply_changes(copy.deepcopy(DEFAULT_DEVICE_STATE), "system", SOURCE_SIMULATION)
            reading = SensorRepository(db).add(DEFAULT_SENSOR_STATE, SOURCE_SIMULATION, utcnow())
            events = [ev.sensor_event(reading), ev.device_event(db)]
            db.commit()
        self.manager.publish_many(events)
