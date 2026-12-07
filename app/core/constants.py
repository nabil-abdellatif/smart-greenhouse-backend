"""Shared constants and default data (the approved project decisions)."""

SENSOR_KEYS = ("temperature", "humidity", "soil_moisture", "light_intensity")
SENSOR_RANGES = {
    "temperature": (-40.0, 80.0),
    "humidity": (0.0, 100.0),
    "soil_moisture": (0.0, 100.0),
    "light_intensity": (0.0, 100.0),
}

DEVICE_NAMES = ("fan", "water_pump", "grow_light", "servo")
DEVICE_VALUE_FIELD = {"fan": "speed", "water_pump": None, "grow_light": "intensity", "servo": "angle"}

SOURCE_SIMULATION = "simulation"
SOURCE_HARDWARE = "hardware"
MODE_AUTO = "auto"
MODE_MANUAL = "manual"

EVENT_TYPES = ("sensor_update", "device_update", "prediction_update", "alert", "system_status")

DEFAULT_SENSOR_STATE = {
    "temperature": 25.0,
    "humidity": 60.0,
    "soil_moisture": 60.0,
    "light_intensity": 50.0,
}

# Canonical device dictionaries (shared with Member 3 / Member 4 modules)
DEFAULT_DEVICE_STATE = {
    "fan": {"is_on": False, "speed": 0},
    "water_pump": {"is_on": False},
    "grow_light": {"is_on": False, "intensity": 0},
    "servo": {"angle": 0},
}

DEFAULT_SETTINGS = {
    "operating_mode": MODE_AUTO,
    "environment_source": SOURCE_SIMULATION,
    "temperature_max": 30.0,
    "temperature_min": 18.0,
    "humidity_max": 80.0,
    "humidity_min": 40.0,
    "soil_moisture_min": 35.0,
    "light_min": 40.0,
    "hysteresis_temperature": 1.0,
    "hysteresis_humidity": 5.0,
    "hysteresis_soil_moisture": 5.0,
    "hysteresis_light": 35.0,
}
