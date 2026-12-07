"""Contracts for the Intelligent Control & Prediction module (Member 4).

decide(readings, settings, current_devices) -> dict
    readings         {"temperature", "humidity", "soil_moisture", "light_intensity"}
    settings         dict of the Settings row (thresholds + hysteresis, see schemas/settings.py)
    current_devices  canonical actuator dict (see app/simulation/base.py)
    returns          desired states, canonical shape; devices you omit are left untouched.
                     e.g. {"fan": {"is_on": True, "speed": 70}, "servo": {"angle": 90}}
predict(history) -> dict
    history  list of dicts, oldest -> newest:
             {"timestamp": ISO-8601 str, "temperature": .., "humidity": .., "soil_moisture": .., "light_intensity": ..}
    returns  {"horizon_seconds": int,
              "values": {"temperature": .., "humidity": .., "soil_moisture": .., "light_intensity": ..},
              "trend": {"temperature": "rising|falling|stable", ...},
              "confidence": 0..1, "algorithm": "name"}
            or {} when there is not enough data.
"""
from typing import Protocol


class Controller(Protocol):
    def decide(self, readings: dict, settings: dict, current_devices: dict) -> dict: ...


class Predictor(Protocol):
    def predict(self, history: list[dict]) -> dict: ...
