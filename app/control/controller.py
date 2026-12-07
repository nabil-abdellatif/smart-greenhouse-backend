"""TEMPORARY control algorithm: thresholds + hysteresis (stateless).

State is derived from `current_devices`, so a device that is already ON stays ON until the reading
crosses the *release* level (threshold -/+ hysteresis). Replace with Member 4's controller.

Rules
  fan + servo vent : ON when temperature > temperature_max OR humidity > humidity_max;
                     released when both are below (max - hysteresis). Fan speed is 40/70/100 by severity;
                     vent opens to 90 degrees, closes to 0.
  water_pump       : ON when soil_moisture < soil_moisture_min; OFF at min + hysteresis_soil_moisture.
  grow_light       : ON (100 %) when light_intensity < light_min; OFF at light_min + hysteresis_light.
                     NOTE: hysteresis_light must be larger than the light the lamp itself adds to the
                     sensor (30 % in the temporary simulation) or the lamp will chatter.
"""


class ThresholdHysteresisController:
    algorithm = "threshold-hysteresis-temporary"

    def decide(self, readings: dict, settings: dict, current_devices: dict) -> dict:
        t = float(readings["temperature"])
        h = float(readings["humidity"])
        s = float(readings["soil_moisture"])
        light = float(readings["light_intensity"])
        decisions: dict = {}

        fan_on = bool(current_devices.get("fan", {}).get("is_on"))
        t_rel = settings["temperature_max"] - settings["hysteresis_temperature"]
        h_rel = settings["humidity_max"] - settings["hysteresis_humidity"]
        trigger = t > settings["temperature_max"] or h > settings["humidity_max"]
        hold = fan_on and (t > t_rel or h > h_rel)
        if trigger or hold:
            severity = max(0.0, t - t_rel) + max(0.0, h - h_rel) / 5.0
            speed = 40 if severity < 2 else 70 if severity < 4 else 100
            decisions["fan"] = {"is_on": True, "speed": speed}
            decisions["servo"] = {"angle": 90}
        else:
            decisions["fan"] = {"is_on": False, "speed": 0}
            decisions["servo"] = {"angle": 0}

        pump_on = bool(current_devices.get("water_pump", {}).get("is_on"))
        pump_rel = settings["soil_moisture_min"] + settings["hysteresis_soil_moisture"]
        decisions["water_pump"] = {"is_on": s < settings["soil_moisture_min"] or (pump_on and s < pump_rel)}

        lamp_on = bool(current_devices.get("grow_light", {}).get("is_on"))
        lamp_rel = settings["light_min"] + settings["hysteresis_light"]
        want_lamp = light < settings["light_min"] or (lamp_on and light < lamp_rel)
        decisions["grow_light"] = {"is_on": want_lamp, "intensity": 100 if want_lamp else 0}
        return decisions
