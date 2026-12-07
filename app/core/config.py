"""Application configuration (environment variables / .env file)."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class AppConfig(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Smart Greenhouse Climate Digital Twin API"
    app_version: str = "1.0.0"
    database_url: str = "sqlite:///./greenhouse.db"
    log_level: str = "INFO"
    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000"
    )
    tick_interval_seconds: float = 2.0
    hardware_timeout_seconds: float = 10.0
    command_ttl_seconds: float = 60.0
    alert_cooldown_seconds: float = 60.0
    prediction_every_n_ticks: int = 5
    orchestrator_enabled: bool = True
    simulation_autostart: bool = True

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_config() -> AppConfig:
    return AppConfig()
