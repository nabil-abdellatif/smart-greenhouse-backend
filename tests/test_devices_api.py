from tests.conftest import put_settings


def test_default_devices(client):
    body = client.get("/api/v1/devices").json()
    assert body["mode"] == "auto" and body["environment_source"] == "simulation"
    d = body["devices"]
    assert d["fan"]["is_on"] is False and d["fan"]["speed"] == 0
    assert d["water_pump"]["is_on"] is False
    assert d["grow_light"]["intensity"] == 0
    assert d["servo"]["angle"] == 0


def test_patch_requires_manual_mode(client):
    r = client.patch("/api/v1/devices", json={"fan": {"is_on": True}})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "manual_mode_required"


def test_manual_control_of_all_devices(client):
    put_settings(client, operating_mode="manual")
    r = client.patch(
        "/api/v1/devices",
        json={"fan": {"speed": 70}, "water_pump": {"is_on": True}, "grow_light": {"is_on": True}, "servo": {"angle": 120}},
    )
    assert r.status_code == 200, r.text
    d = r.json()["devices"]
    assert d["fan"] == {**d["fan"], "is_on": True, "speed": 70, "updated_by": "manual"}
    assert d["water_pump"]["is_on"] is True
    assert d["grow_light"]["is_on"] is True and d["grow_light"]["intensity"] == 100
    assert d["servo"]["angle"] == 120
    assert len(r.json()["commands"]) == 4
    # turning the fan off resets its speed
    d = client.patch("/api/v1/devices", json={"fan": {"is_on": False}}).json()["devices"]
    assert d["fan"]["is_on"] is False and d["fan"]["speed"] == 0
    assert client.get("/api/v1/devices").json()["devices"]["servo"]["angle"] == 120


def test_patch_validation(client):
    put_settings(client, operating_mode="manual")
    assert client.patch("/api/v1/devices", json={"servo": {"angle": 181}}).status_code == 422
    assert client.patch("/api/v1/devices", json={"servo": {"angle": -1}}).status_code == 422
    assert client.patch("/api/v1/devices", json={"fan": {"speed": 101}}).status_code == 422
    assert client.patch("/api/v1/devices", json={}).status_code == 422
    assert client.patch("/api/v1/devices", json={"fan": {}}).status_code == 422
    assert client.patch("/api/v1/devices", json={"heater": {"is_on": True}}).status_code == 422
    assert client.patch("/api/v1/devices", json={"water_pump": {"speed": 5}}).status_code == 422


def test_unchanged_patch_creates_no_commands(client):
    put_settings(client, operating_mode="manual")
    r = client.patch("/api/v1/devices", json={"fan": {"is_on": False}})
    assert r.status_code == 200 and r.json()["commands"] == []


def test_simulation_mode_commands_are_auto_acknowledged(client):
    put_settings(client, operating_mode="manual")
    cmds = client.patch("/api/v1/devices", json={"fan": {"is_on": True, "speed": 50}}).json()["commands"]
    assert cmds[0]["status"] == "acknowledged"
    assert client.get("/api/v1/devices/commands/pending").json()["count"] == 0
