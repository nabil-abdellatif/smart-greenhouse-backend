import pytest
from fastapi.testclient import TestClient

from app.core.config import AppConfig
from app.main import create_app
from app.simulation.engine import TemporarySimulationEngine


def make_config(tmp_path, **overrides) -> AppConfig:
    values = dict(
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        orchestrator_enabled=False,  # tests drive ticks manually for determinism
        log_level="WARNING",
    )
    values.update(overrides)
    return AppConfig(_env_file=None, **values)


@pytest.fixture()
def app(tmp_path):
    application = create_app(make_config(tmp_path))
    application.state.orchestrator.simulator = TemporarySimulationEngine(seed=1, noise=False)
    return application


@pytest.fixture()
def client(app):
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def tick(app):
    return app.state.orchestrator.run_tick


def put_settings(client, **changes):
    """GET the current settings, apply changes, PUT them back."""
    current = client.get("/api/v1/settings").json()
    current.pop("updated_at", None)
    current.update(changes)
    r = client.put("/api/v1/settings", json=current)
    assert r.status_code == 200, r.text
    return r.json()


def reading(**kw):
    base = {"temperature": 25.0, "humidity": 60.0, "soil_moisture": 60.0, "light_intensity": 60.0}
    base.update(kw)
    return base
