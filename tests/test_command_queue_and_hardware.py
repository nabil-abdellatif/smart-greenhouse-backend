from tests.conftest import put_settings, reading


def hw_manual(client):
    put_settings(client, operating_mode="manual", environment_source="hardware")


def test_command_queue_poll_and_ack(client):
    hw_manual(client)
    created = client.patch("/api/v1/devices", json={"fan": {"is_on": True, "speed": 60}}).json()["commands"]
    assert created[0]["status"] == "pending"

    pending = client.get("/api/v1/devices/commands/pending").json()
    assert pending["count"] == 1
    cmd = pending["commands"][0]
    assert cmd["device"] == "fan" and cmd["payload"] == {"is_on": True, "speed": 60}
    assert cmd["delivery_count"] == 1
    assert client.get("/api/v1/devices/commands/pending").json()["commands"][0]["delivery_count"] == 2

    ack = client.post(f"/api/v1/devices/commands/{cmd['id']}/ack", json={"success": True, "message": "applied"})
    assert ack.status_code == 200 and ack.json()["status"] == "acknowledged"
    assert ack.json()["acknowledged_at"].endswith("Z")
    assert client.get("/api/v1/devices/commands/pending").json()["count"] == 0
    assert client.post(f"/api/v1/devices/commands/{cmd['id']}/ack", json={}).status_code == 409
    assert client.post("/api/v1/devices/commands/9999/ack", json={}).status_code == 404


def test_failed_ack_marks_failed_and_raises_alert(client):
    hw_manual(client)
    cid = client.patch("/api/v1/devices", json={"servo": {"angle": 90}}).json()["commands"][0]["id"]
    r = client.post(f"/api/v1/devices/commands/{cid}/ack", json={"success": False, "message": "servo stalled"})
    assert r.json()["status"] == "failed"
    alerts = client.get("/api/v1/alerts").json()["items"]
    assert any(a["category"] == "command_failed_servo" for a in alerts)


def test_expired_commands_leave_the_queue(app, client):
    hw_manual(client)
    client.patch("/api/v1/devices", json={"fan": {"is_on": True}})
    app.state.config.command_ttl_seconds = -1  # everything pending is now "too old"
    app.state.orchestrator.run_tick()
    assert client.get("/api/v1/devices/commands/pending").json()["count"] == 0


def test_hardware_status_tracking(app, client):
    status = client.get("/api/v1/system/status").json()
    assert status["hardware_connected"] is False and status["last_hardware_seen"] is None
    client.post("/api/v1/sensors/readings", json=reading())
    status = client.get("/api/v1/system/status").json()
    assert status["hardware_connected"] is True and status["last_hardware_seen"].endswith("Z")
    client.get("/api/v1/devices/commands/pending")
    assert client.get("/api/v1/system/status").json()["last_command_poll"].endswith("Z")
    # no heartbeat for longer than the timeout -> disconnected again
    app.state.config.hardware_timeout_seconds = -1
    assert client.get("/api/v1/system/status").json()["hardware_connected"] is False
