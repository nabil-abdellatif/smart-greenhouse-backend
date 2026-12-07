from tests.conftest import reading


def test_latest_defaults_to_active_source(client):
    r = client.get("/api/v1/sensors/latest")
    assert r.status_code == 200
    assert r.json()["source"] == "simulation"


def test_post_hardware_reading_and_latest_by_source(client):
    r = client.post("/api/v1/sensors/readings", json=reading(temperature=27.5))
    assert r.status_code == 201
    body = r.json()
    assert body["source"] == "hardware" and body["temperature"] == 27.5
    assert body["timestamp"].endswith("Z")
    latest_hw = client.get("/api/v1/sensors/latest", params={"source": "hardware"}).json()
    assert latest_hw["id"] == body["id"]
    # active source is still simulation, so plain /latest is not the hardware reading
    assert client.get("/api/v1/sensors/latest").json()["source"] == "simulation"


def test_latest_404_when_no_hardware_data(client):
    r = client.get("/api/v1/sensors/latest", params={"source": "hardware"})
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "no_readings"


def test_validation_errors(client):
    r = client.post("/api/v1/sensors/readings", json=reading(humidity=150))
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "validation_error"
    assert client.post("/api/v1/sensors/readings", json=reading(foo=1)).status_code == 422
    assert client.post("/api/v1/sensors/readings", json={"temperature": 20}).status_code == 422
    assert client.post("/api/v1/sensors/readings", json=reading(temperature="hot")).status_code == 422


def test_client_supplied_timestamp_is_normalised_to_utc(client):
    r = client.post("/api/v1/sensors/readings", json=reading(timestamp="2026-01-01T12:00:00+02:00"))
    assert r.status_code == 201
    assert r.json()["timestamp"] == "2026-01-01T10:00:00.000Z"


def test_history_filters_limit_and_order(client):
    for t in (20, 21, 22):
        client.post("/api/v1/sensors/readings", json=reading(temperature=t))
    r = client.get("/api/v1/sensors/history", params={"source": "hardware", "order": "asc"})
    assert [i["temperature"] for i in r.json()["items"]] == [20, 21, 22]
    r = client.get("/api/v1/sensors/history", params={"source": "hardware", "limit": 2})
    assert r.json()["count"] == 2
    assert r.json()["items"][0]["temperature"] == 22  # newest first by default
    r = client.get("/api/v1/sensors/history", params={"source": "hardware", "start": "2999-01-01T00:00:00Z"})
    assert r.json()["count"] == 0
    assert client.get("/api/v1/sensors/history", params={"limit": 0}).status_code == 422
