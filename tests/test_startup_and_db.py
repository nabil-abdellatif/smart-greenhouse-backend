from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.bootstrap import init_db
from app.main import create_app
from app.models import DeviceState, SensorReading, Settings, SystemStatus
from tests.conftest import make_config


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert r.json()["time"].endswith("Z")


def test_database_is_initialised_with_defaults(app, client):
    with app.state.session_factory() as db:
        assert db.get(Settings, 1).operating_mode == "auto"
        assert db.get(Settings, 1).environment_source == "simulation"
        names = {d.name for d in db.scalars(select(DeviceState))}
        assert names == {"fan", "water_pump", "grow_light", "servo"}
        assert db.get(SystemStatus, 1) is not None
        assert db.scalar(select(func.count()).select_from(SensorReading)) >= 1


def test_init_db_is_idempotent(app, client):
    init_db(app.state.engine, app.state.session_factory, app.state.config)
    with app.state.session_factory() as db:
        assert db.scalar(select(func.count()).select_from(DeviceState)) == 4
        assert db.scalar(select(func.count()).select_from(Settings)) == 1


def test_database_persists_across_restart(tmp_path):
    cfg = make_config(tmp_path)
    with TestClient(create_app(cfg)) as c:
        body = c.get("/api/v1/settings").json()
        body.pop("updated_at")
        body["temperature_max"] = 33.5
        assert c.put("/api/v1/settings", json=body).status_code == 200
    with TestClient(create_app(cfg)) as c:
        assert c.get("/api/v1/settings").json()["temperature_max"] == 33.5


def test_unknown_route_uses_error_envelope(client):
    r = client.get("/api/v1/nope")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"


def test_cors_preflight(client):
    r = client.options(
        "/api/v1/settings",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "PUT"},
    )
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_openapi_lists_all_required_endpoints(client):
    paths = client.get("/openapi.json").json()["paths"]
    expected = {
        "/api/v1/sensors/readings": "post",
        "/api/v1/sensors/latest": "get",
        "/api/v1/sensors/history": "get",
        "/api/v1/devices": "get",
        "/api/v1/devices/commands/pending": "get",
        "/api/v1/devices/commands/{command_id}/ack": "post",
        "/api/v1/settings": "put",
        "/api/v1/alerts": "get",
        "/api/v1/alerts/{alert_id}": "patch",
        "/api/v1/alerts/read-all": "post",
    }
    for path, method in expected.items():
        assert method in paths[path], path
    assert "patch" in paths["/api/v1/devices"]
