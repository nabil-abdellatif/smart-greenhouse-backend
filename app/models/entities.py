"""SQLAlchemy models."""
from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import DEFAULT_SETTINGS as D
from app.core.database import Base
from app.core.time import utcnow


class SensorReading(Base):
    __tablename__ = "sensor_readings"
    __table_args__ = (Index("ix_sensor_readings_source_timestamp", "source", "timestamp"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    temperature: Mapped[float] = mapped_column(Float)
    humidity: Mapped[float] = mapped_column(Float)
    soil_moisture: Mapped[float] = mapped_column(Float)
    light_intensity: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(16), default="simulation")  # simulation | hardware


class DeviceState(Base):
    """Current (desired) state of one actuator. `value` = speed / intensity / angle."""

    __tablename__ = "device_states"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    is_on: Mapped[bool] = mapped_column(Boolean, default=False)
    value: Mapped[float] = mapped_column(Float, default=0.0)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_by: Mapped[str] = mapped_column(String(16), default="system")  # auto | manual | system

    commands: Mapped[list["DeviceCommand"]] = relationship(
        back_populates="device", cascade="all, delete-orphan"
    )


class DeviceCommand(Base):
    __tablename__ = "device_commands"
    __table_args__ = (Index("ix_device_commands_status_id", "status", "id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("device_states.id"), index=True)
    payload: Mapped[dict] = mapped_column(JSON)
    issued_by: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16), default="pending")  # pending|acknowledged|failed|expired
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    delivery_count: Mapped[int] = mapped_column(Integer, default=0)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    ack_message: Mapped[str | None] = mapped_column(String(255), nullable=True)

    device: Mapped[DeviceState] = relationship(back_populates="commands")


class Settings(Base):
    """Single-row table (id = 1): operating mode, environment source, thresholds."""

    __tablename__ = "settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    operating_mode: Mapped[str] = mapped_column(String(16), default=D["operating_mode"])
    environment_source: Mapped[str] = mapped_column(String(16), default=D["environment_source"])
    temperature_max: Mapped[float] = mapped_column(Float, default=D["temperature_max"])
    temperature_min: Mapped[float] = mapped_column(Float, default=D["temperature_min"])
    humidity_max: Mapped[float] = mapped_column(Float, default=D["humidity_max"])
    humidity_min: Mapped[float] = mapped_column(Float, default=D["humidity_min"])
    soil_moisture_min: Mapped[float] = mapped_column(Float, default=D["soil_moisture_min"])
    light_min: Mapped[float] = mapped_column(Float, default=D["light_min"])
    hysteresis_temperature: Mapped[float] = mapped_column(Float, default=D["hysteresis_temperature"])
    hysteresis_humidity: Mapped[float] = mapped_column(Float, default=D["hysteresis_humidity"])
    hysteresis_soil_moisture: Mapped[float] = mapped_column(Float, default=D["hysteresis_soil_moisture"])
    hysteresis_light: Mapped[float] = mapped_column(Float, default=D["hysteresis_light"])
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (Index("ix_alerts_is_read_created_at", "is_read", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    severity: Mapped[str] = mapped_column(String(16))  # info | warning | critical
    category: Mapped[str] = mapped_column(String(48), index=True)
    message: Mapped[str] = mapped_column(String(255))
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)


class Prediction(Base):
    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    source: Mapped[str] = mapped_column(String(16), default="simulation")
    horizon_seconds: Mapped[int] = mapped_column(Integer)
    temperature: Mapped[float] = mapped_column(Float)
    humidity: Mapped[float] = mapped_column(Float)
    soil_moisture: Mapped[float] = mapped_column(Float)
    light_intensity: Mapped[float] = mapped_column(Float)
    trend: Mapped[dict] = mapped_column(JSON, default=dict)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    algorithm: Mapped[str] = mapped_column(String(64), default="unknown")


class SystemStatus(Base):
    """Single-row table (id = 1): loop / hardware health."""

    __tablename__ = "system_status"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    simulation_running: Mapped[bool] = mapped_column(Boolean, default=True)
    hardware_connected: Mapped[bool] = mapped_column(Boolean, default=False)
    last_hardware_seen: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_command_poll: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_tick_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    tick_count: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
