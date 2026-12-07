from tests.conftest import put_settings, reading


def test_settings_roundtrip(client):
    s = client.get("/api/v1/settings").json()
    assert s["temperature_max"] == 30.0 and s["operating_mode"] == "auto"
    out = put_settings(client, temperature_max=32.0, light_min=45.0)
    assert out["temperature_max"] == 32.0
    assert client.get("/api/v1/settings").json()["light_min"] == 45.0


def test_settings_validation(client):
    s = client.get("/api/v1/settings").json()
    s.pop("updated_at")
    assert client.put("/api/v1/settings", json={**s, "temperature_min": 40, "temperature_max": 30}).status_code == 422
    assert client.put("/api/v1/settings", json={**s, "operating_mode": "turbo"}).status_code == 422
    assert client.put("/api/v1/settings", json={**s, "humidity_max": 101}).status_code == 422
    assert client.put("/api/v1/settings", json={**s, "extra_field": 1}).status_code == 422
    partial = dict(s)
    partial.pop("light_min")
    assert client.put("/api/v1/settings", json=partial).status_code == 422


def _make_hot(client, tick, temperature=40.0):
    client.post("/api/v1/sensors/readings", json=reading(source="simulation", temperature=temperature))
    tick()


def test_alert_lifecycle(client, tick):
    _make_hot(client, tick)
    data = client.get("/api/v1/alerts").json()
    assert data["unread_count"] >= 1 and data["count"] >= 1
    first = next(a for a in data["items"] if a["category"] == "temperature_high")
    assert first["severity"] == "critical" and first["is_read"] is False
    assert first["created_at"].endswith("Z")

    r = client.patch(f"/api/v1/alerts/{first['id']}", json={"is_read": True})
    assert r.status_code == 200 and r.json()["is_read"] is True
    assert client.patch("/api/v1/alerts/99999", json={"is_read": True}).status_code == 404
    assert client.patch(f"/api/v1/alerts/{first['id']}", json={"nope": 1}).status_code == 422

    assert client.get("/api/v1/alerts", params={"severity": "critical"}).json()["count"] >= 1
    r = client.post("/api/v1/alerts/read-all")
    assert r.status_code == 200 and r.json()["updated"] >= 0
    data = client.get("/api/v1/alerts", params={"unread_only": True}).json()
    assert data["count"] == 0 and data["unread_count"] == 0


def test_alert_cooldown_prevents_flooding(client, tick):
    _make_hot(client, tick)
    n = client.get("/api/v1/alerts").json()["count"]
    tick()
    tick()
    hot = [a for a in client.get("/api/v1/alerts").json()["items"] if a["category"] == "temperature_high"]
    assert len(hot) == 1 and client.get("/api/v1/alerts").json()["count"] <= n + 1
