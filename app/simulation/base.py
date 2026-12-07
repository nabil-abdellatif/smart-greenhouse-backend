"""Contract for the Environmental Simulation Engine (Member 3).

Canonical dictionaries
----------------------
current_state    {"temperature": float, "humidity": float, "soil_moisture": float, "light_intensity": float}
actuator_states  {"fan": {"is_on": bool, "speed": 0-100},
                  "water_pump": {"is_on": bool},
                  "grow_light": {"is_on": bool, "intensity": 0-100},
                  "servo": {"angle": 0-180}}
Returns          a NEW dict with the same four sensor keys (the backend clamps and validates it).
"""
from typing import Protocol


class SimulationEngine(Protocol):
    def step(self, current_state: dict, actuator_states: dict, dt_seconds: float) -> dict: ...

    # optional: def reset(self) -> None
