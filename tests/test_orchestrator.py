import time

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.main import create_app
from app.models import SensorReading
from tests.conftest import make_config, put_settings, reading


def count(app, source):
    with app.state.session_factory() as db:
        return db.scalar(select(func.count()).select_from(SensorReading).where(SensorReading.source == source))


def test_tick_produces_simulated_reading_and_status(app, client, tick):
    before = count(app, "simulation")
    summary = tick()
    assert summary["source"] == "simulation" and summary["reading_id"]
    assert count(app, "simulation") == before + 1
    status = client.get("/api/v1/system/status").json()
    assert status["tick_count"] == 1 and status["last_tick_at"].endswith("Z")


def test_auto_mode_controls_devices(client, tick):
    client.post("/api/v1/sensors/readings", json=reading(source="simulation", soil_moisture=10.0))
    summary = tick()
    assert "water_pump" in summary["device_changes"]
    d = client.get("/api/v1/devices").json()["devices"]
    assert d["water_pump"]["is_on"] is True and d["water_pump"]["updated_by"] == "auto"


def test_manual_mode_prevents_automatic_override(client, tick):
    put_settings(client, operating_mode="manual")
    client.post("/api/v1/sensors/readings", json=reading(source="simulation", soil_moisture=10.0, temperature=45.0))
    for _ in range(3):
        summary = tick()
        assert summary["device_changes"] == []
    d = client.get("/api/v1/devices").json()["devices"]
    assert d["water_pump"]["is_on"] is False and d["fan"]["is_on"] is False
    # the user's manual setting survives further ticks
    client.patch("/api/v1/devices", json={"fan": {"is_on": True, "speed": 30}})
    tick()
    assert client.get("/api/v1/devices").json()["devices"]["fan"]["speed"] == 30
    # switching back to auto lets the controller act again
    put_settings(client, operating_mode="auto")
    assert tick()["device_changes"]


def test_hardware_source_never_gets_simulated_data(app, client, tick):
    put_settings(client, environment_source="hardware")
    hw_before, sim_before = count(app, "hardware"), count(app, "simulation")
    for _ in range(3):
        assert tick()["reading_id"] is None
    assert count(app, "simulation") == sim_before and count(app, "hardware") == hw_before
    # a simulation reading cannot be injected while hardware is the active source
    r = client.post("/api/v1/sensors/readings", json=reading(source="simulation"))
    assert r.status_code == 409 and r.json()["error"]["code"] == "simulation_blocked"
    assert count(app, "simulation") == sim_before
    # reset is blocked too (it would touch device states of real hardware)
    assert client.post("/api/v1/system/simulation/reset").status_code == 409
    # hardware readings stay authoritative
    client.post("/api/v1/sensors/readings", json=reading(temperature=22.2))
    assert client.get("/api/v1/sensors/latest").json()["temperature"] == 22.2
    tick()
    assert client.get("/api/v1/sensors/latest").json()["source"] == "hardware"


def test_hardware_readings_drive_auto_control_via_command_queue(client, tick):
    put_settings(client, environment_source="hardware")
    client.post("/api/v1/sensors/readings", json=reading(temperature=36.0, soil_moisture=20.0))
    summary = tick()
    assert {"fan", "servo", "water_pump"} <= set(summary["device_changes"])
    pending = client.get("/api/v1/devices/commands/pending").json()
    assert {c["device"] for c in pending["commands"]} >= {"fan", "servo", "water_pump"}
    assert all(c["issued_by"] == "auto" for c in pending["commands"])


def test_hardware_offline_raises_alert_and_status(client, tick):
    put_settings(client, environment_source="hardware")
    tick()
    assert client.get("/api/v1/system/status").json()["hardware_connected"] is False
    cats = {a["category"] for a in client.get("/api/v1/alerts").json()["items"]}
    assert "hardware_offline" in cats


def test_simulation_start_stop_reset(app, client, tick):
    r = client.post("/api/v1/system/simulation/stop")
    assert r.json()["simulation_running"] is False
    before = count(app, "simulation")
    tick()
    assert count(app, "simulation") == before  # paused: no new readings
    assert client.post("/api/v1/system/simulation/start").json()["simulation_running"] is True
    tick()
    assert count(app, "simulation") == before + 1

    put_settings(client, operating_mode="manual")
    client.patch("/api/v1/devices", json={"fan": {"is_on": True}})
    assert client.post("/api/v1/system/simulation/reset").status_code == 200
    d = client.get("/api/v1/devices").json()["devices"]
    assert d["fan"]["is_on"] is False
    assert client.get("/api/v1/sensors/latest").json()["temperature"] == 25.0
    assert client.post("/api/v1/system/simulation/explode").status_code == 422


def test_prediction_is_produced_and_exposed(client, tick):
    assert client.get("/api/v1/predictions/latest").status_code == 404
    for _ in range(10):
        tick()
    p = client.get("/api/v1/predictions/latest").json()
    assert set(p["values"]) == {"temperature", "humidity", "soil_moisture", "light_intensity"}
    assert p["algorithm"] == "linear-trend-temporary"


def test_broken_teammate_modules_do_not_kill_the_tick(app, client, tick):
    class Boom:
        def decide(self, *a):
            raise RuntimeError("controller bug")

        def predict(self, *a):
            raise RuntimeError("predictor bug")

        def step(self, *a):
            return {"temperature": float("nan"), "humidity": "x"}

    app.state.orchestrator.controller = Boom()
    app.state.orchestrator.predictor = Boom()
    app.state.orchestrator.simulator = Boom()
    for _ in range(6):
        assert tick()["reading_id"]
    latest = client.get("/api/v1/sensors/latest").json()
    assert latest["temperature"] == 25.0  # invalid output replaced by the previous value


def test_background_loop_lifecycle(tmp_path):
    app = create_app(make_config(tmp_path, orchestrator_enabled=True, tick_interval_seconds=0.05))
    with TestClient(app) as c:
        assert app.state.orchestrator.running
        deadline = time.time() + 5
        ticks = 0
        while time.time() < deadline and ticks < 3:
            ticks = c.get("/api/v1/system/status").json()["tick_count"]
            time.sleep(0.05)
        assert ticks >= 3
    assert not app.state.orchestrator.running
