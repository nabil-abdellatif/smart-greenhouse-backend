import copy

from app.control.controller import ThresholdHysteresisController
from app.control.predictor import LinearTrendPredictor
from app.core.constants import DEFAULT_DEVICE_STATE, DEFAULT_SETTINGS, SENSOR_KEYS
from app.simulation.engine import TemporarySimulationEngine

SETTINGS = dict(DEFAULT_SETTINGS)
OFF = copy.deepcopy(DEFAULT_DEVICE_STATE)


def r(**kw):
    base = {"temperature": 25.0, "humidity": 60.0, "soil_moisture": 60.0, "light_intensity": 80.0}
    base.update(kw)
    return base


def run(engine, state, actuators, steps, dt=2.0):
    for _ in range(steps):
        state = engine.step(state, actuators, dt)
    return state


# ---------------- simulation ----------------
def test_simulation_output_shape_and_ranges():
    eng = TemporarySimulationEngine(seed=3)
    state = {"temperature": 79.9, "humidity": 99.9, "soil_moisture": 0.1, "light_intensity": 100}
    for _ in range(300):
        state = eng.step(state, OFF, 2.0)
        assert set(state) == set(SENSOR_KEYS)
        assert -40 <= state["temperature"] <= 80
        assert all(0 <= state[k] <= 100 for k in SENSOR_KEYS[1:])


def test_fan_and_vent_cool_the_greenhouse():
    hot = {"temperature": 38.0, "humidity": 60.0, "soil_moisture": 60.0, "light_intensity": 50.0}
    closed = run(TemporarySimulationEngine(seed=1, noise=False), hot, OFF, 20)
    act = copy.deepcopy(OFF)
    act["fan"] = {"is_on": True, "speed": 100}
    act["servo"] = {"angle": 90}
    cooled = run(TemporarySimulationEngine(seed=1, noise=False), hot, act, 20)
    assert cooled["temperature"] < closed["temperature"] - 1.0


def test_pump_raises_soil_moisture_and_soil_dries_otherwise():
    dry = {"temperature": 25.0, "humidity": 60.0, "soil_moisture": 30.0, "light_intensity": 50.0}
    drying = run(TemporarySimulationEngine(noise=False), dry, OFF, 10)
    assert drying["soil_moisture"] < 30.0
    act = copy.deepcopy(OFF)
    act["water_pump"] = {"is_on": True}
    watered = run(TemporarySimulationEngine(noise=False), dry, act, 10)
    assert watered["soil_moisture"] > 35.0


def test_grow_light_raises_light_at_night_start():
    dark = {"temperature": 25.0, "humidity": 60.0, "soil_moisture": 60.0, "light_intensity": 0.0}
    act = copy.deepcopy(OFF)
    act["grow_light"] = {"is_on": True, "intensity": 100}
    lit = run(TemporarySimulationEngine(noise=False), dark, act, 10)
    unlit = run(TemporarySimulationEngine(noise=False), dark, OFF, 10)
    assert lit["light_intensity"] > unlit["light_intensity"] + 5


def test_simulation_reset_restarts_clock():
    eng = TemporarySimulationEngine(noise=False)
    a = eng.step({}, OFF, 2.0)
    eng.reset()
    assert eng.step({}, OFF, 2.0) == a


# ---------------- control ----------------
ctrl = ThresholdHysteresisController()


def test_fan_hysteresis_band():
    # below threshold, fan off -> stays off
    d = ctrl.decide(r(temperature=29.5), SETTINGS, OFF)
    assert d["fan"]["is_on"] is False and d["servo"]["angle"] == 0
    # above threshold -> on
    d = ctrl.decide(r(temperature=31.0), SETTINGS, OFF)
    assert d["fan"]["is_on"] is True and d["fan"]["speed"] > 0 and d["servo"]["angle"] == 90
    # inside the band (29.5 > 30 - 1) while ON -> stays on
    on = copy.deepcopy(OFF)
    on["fan"] = {"is_on": True, "speed": 70}
    assert ctrl.decide(r(temperature=29.5), SETTINGS, on)["fan"]["is_on"] is True
    # below the release level -> off
    assert ctrl.decide(r(temperature=28.9), SETTINGS, on)["fan"]["is_on"] is False


def test_high_humidity_also_triggers_ventilation():
    assert ctrl.decide(r(humidity=85), SETTINGS, OFF)["fan"]["is_on"] is True


def test_fan_speed_scales_with_severity():
    s_low = ctrl.decide(r(temperature=30.5), SETTINGS, OFF)["fan"]["speed"]
    s_high = ctrl.decide(r(temperature=36.0), SETTINGS, OFF)["fan"]["speed"]
    assert s_high > s_low and s_high == 100


def test_pump_hysteresis():
    assert ctrl.decide(r(soil_moisture=30), SETTINGS, OFF)["water_pump"]["is_on"] is True
    on = copy.deepcopy(OFF)
    on["water_pump"] = {"is_on": True}
    assert ctrl.decide(r(soil_moisture=38), SETTINGS, on)["water_pump"]["is_on"] is True   # 35 < 38 < 40
    assert ctrl.decide(r(soil_moisture=41), SETTINGS, on)["water_pump"]["is_on"] is False
    assert ctrl.decide(r(soil_moisture=38), SETTINGS, OFF)["water_pump"]["is_on"] is False


def test_grow_light_hysteresis():
    assert ctrl.decide(r(light_intensity=10), SETTINGS, OFF)["grow_light"] == {"is_on": True, "intensity": 100}
    on = copy.deepcopy(OFF)
    on["grow_light"] = {"is_on": True, "intensity": 100}
    assert ctrl.decide(r(light_intensity=60), SETTINGS, on)["grow_light"]["is_on"] is True
    assert ctrl.decide(r(light_intensity=80), SETTINGS, on)["grow_light"]["is_on"] is False


# ---------------- prediction ----------------
def _history(n, slope_per_s, step_s=2):
    return [
        {
            "timestamp": f"2026-01-01T00:{(i * step_s) // 60:02d}:{(i * step_s) % 60:02d}Z",
            "temperature": 20 + slope_per_s * i * step_s,
            "humidity": 60.0,
            "soil_moisture": 50.0,
            "light_intensity": 40.0,
        }
        for i in range(n)
    ]


def test_predictor_extrapolates_rising_trend():
    out = LinearTrendPredictor(horizon_seconds=300).predict(_history(30, 0.01))
    assert out["trend"]["temperature"] == "rising" and out["trend"]["humidity"] == "stable"
    assert abs(out["values"]["temperature"] - (20 + 0.01 * 58 + 0.01 * 300)) < 0.05
    assert 0 < out["confidence"] <= 1 and out["horizon_seconds"] == 300


def test_predictor_clamps_and_handles_short_history():
    out = LinearTrendPredictor(horizon_seconds=100000).predict(_history(30, 0.01))
    assert out["values"]["temperature"] <= 80
    assert LinearTrendPredictor().predict(_history(2, 0.1)) == {}
    assert LinearTrendPredictor().predict([]) == {}
