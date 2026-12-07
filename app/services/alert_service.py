import logging

from app.core.time import utcnow
from app.models import Alert
from app.repositories.alert_repo import AlertRepository
from app.services.base import BaseService

logger = logging.getLogger(__name__)


class AlertService(BaseService):
    def __init__(self, db, config, autocommit: bool = True):
        super().__init__(db, autocommit)
        self.config = config
        self.repo = AlertRepository(db)

    def raise_alert(self, category: str, severity: str, message: str) -> Alert | None:
        """Create an alert unless the same (category, severity) fired within the cooldown window."""
        last = self.repo.last(category, severity)
        if last and (utcnow() - last.created_at).total_seconds() < self.config.alert_cooldown_seconds:
            return None
        alert = self.repo.add(category, severity, message)
        self._commit()
        logger.warning("ALERT [%s/%s] %s", severity, category, message)
        return alert

    def evaluate(self, reading: dict | None, cfg, hardware_offline: bool = False) -> list[Alert]:
        found: list[tuple[str, str, str]] = []
        if reading:
            t, h, s = reading["temperature"], reading["humidity"], reading["soil_moisture"]
            if t > cfg.temperature_max + 5:
                found.append(("temperature_high", "critical", f"Temperature {t:.1f} C is far above the maximum {cfg.temperature_max:.1f} C"))
            elif t > cfg.temperature_max:
                found.append(("temperature_high", "warning", f"Temperature {t:.1f} C is above the maximum {cfg.temperature_max:.1f} C"))
            if t < cfg.temperature_min:
                found.append(("temperature_low", "warning", f"Temperature {t:.1f} C is below the minimum {cfg.temperature_min:.1f} C"))
            if h > cfg.humidity_max:
                found.append(("humidity_high", "warning", f"Humidity {h:.1f}% is above the maximum {cfg.humidity_max:.1f}%"))
            if h < cfg.humidity_min:
                found.append(("humidity_low", "warning", f"Humidity {h:.1f}% is below the minimum {cfg.humidity_min:.1f}%"))
            if s < cfg.soil_moisture_min - 10:
                found.append(("soil_moisture_low", "warning", f"Soil moisture {s:.1f}% is far below the minimum {cfg.soil_moisture_min:.1f}%"))
        if hardware_offline:
            found.append(("hardware_offline", "critical", f"No data from hardware for more than {self.config.hardware_timeout_seconds:.0f} s"))
        created = []
        for category, severity, message in found:
            alert = self.raise_alert(category, severity, message)
            if alert:
                created.append(alert)
        return created
