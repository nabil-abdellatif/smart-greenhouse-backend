"""TEMPORARY simulation algorithm ("physics-lite").

Replace this with Member 3's engine (see app/simulation/provider.py). It models:
  * a compressed day/night cycle (default 600 s per day) driving ambient temperature and sunlight,
  * greenhouse heating from sunlight, cooling/exchange through fan speed and servo vent angle,
  * humidity from transpiration, pump spray and ventilation,
  * soil drying (faster when warm) and watering by the pump,
  * grow light adding up to GROW_LIGHT_GAIN % of light intensity.
All outputs are clamped to valid ranges.
"""
import math
import random

from app.core.constants import DEFAULT_SENSOR_STATE, SENSOR_RANGES

GROW_LIGHT_GAIN = 30.0  # % light added at 100 % intensity


class TemporarySimulationEngine:
    algorithm = "physics-lite-temporary"

    def __init__(self, seed: int | None = None, day_length_seconds: float = 600.0, noise: bool = True):
        self._rng = random.Random(seed)
        self.day_length_seconds = day_length_seconds
        self.noise = noise
        self._t = 0.0

    def reset(self) -> None:
        self._t = 0.0

    def _n(self, sigma: float) -> float:
        return self._rng.gauss(0.0, sigma) if self.noise else 0.0

    def step(self, current_state: dict, actuator_states: dict, dt_seconds: float) -> dict:
        state = {**DEFAULT_SENSOR_STATE, **{k: float(v) for k, v in current_state.items() if k in DEFAULT_SENSOR_STATE}}
        dt = max(0.0, float(dt_seconds))
        temp, hum, soil, light = (state[k] for k in ("temperature", "humidity", "soil_moisture", "light_intensity"))

        fan = actuator_states.get("fan", {})
        fan_f = (fan.get("speed", 0) if fan.get("is_on") else 0) / 100.0
        pump_on = bool(actuator_states.get("water_pump", {}).get("is_on"))
        gl = actuator_states.get("grow_light", {})
        gl_f = (gl.get("intensity", 0) if gl.get("is_on") else 0) / 100.0
        vent = max(0.0, min(180.0, float(actuator_states.get("servo", {}).get("angle", 0)))) / 180.0

        substeps = max(1, math.ceil(dt))
        h = dt / substeps if substeps else 0.0
        for _ in range(substeps):
            self._t += h
            phase = 2 * math.pi * self._t / self.day_length_seconds
            sun = max(0.0, math.sin(phase))
            amb_t = 24.0 + 5.0 * math.sin(phase - 0.5)
            amb_h = 60.0 - 2.0 * (amb_t - 24.0)

            exchange_t = 0.004 + 0.03 * fan_f + 0.03 * vent
            temp += h * (exchange_t * (amb_t - temp) + 0.03 * sun + 0.01 * gl_f)

            exchange_h = 0.003 + 0.02 * fan_f + 0.02 * vent
            transpiration = 0.05 * (soil / 100.0)
            hum += h * (exchange_h * (amb_h - hum) + transpiration + (0.1 if pump_on else 0.0))

            evaporation = 0.05 * (1.0 + 0.05 * max(0.0, temp - 20.0))
            soil += h * (-evaporation + (0.8 if pump_on else 0.0))

            target_light = min(100.0, 95.0 * sun + GROW_LIGHT_GAIN * gl_f)
            light += (target_light - light) * (1.0 - math.exp(-h / 3.0))

        out = {
            "temperature": temp + self._n(0.03),
            "humidity": hum + self._n(0.1),
            "soil_moisture": soil + self._n(0.03),
            "light_intensity": light + self._n(0.2),
        }
        return {k: round(max(SENSOR_RANGES[k][0], min(SENSOR_RANGES[k][1], v)), 2) for k, v in out.items()}
