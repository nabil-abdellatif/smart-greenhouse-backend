"""Hardware (ESP32) link tracking.

The ESP32 is considered *connected* when it has posted a reading, polled for commands or acked a command
within HARDWARE_TIMEOUT_SECONDS. Heartbeats are recorded by SystemRepository.touch_hardware().
"""
from datetime import datetime, timedelta


def is_connected(last_seen: datetime | None, now: datetime, timeout_seconds: float) -> bool:
    return last_seen is not None and (now - last_seen) <= timedelta(seconds=timeout_seconds)
