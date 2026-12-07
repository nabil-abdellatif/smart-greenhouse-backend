import time

from tests.conftest import put_settings, reading

TYPES = {"sensor_update", "device_update", "prediction_update", "alert", "system_status"}


def drain_snapshot(ws, n=3):
    return [ws.receive_json() for _ in range(n)]


def test_envelope_and_initial_snapshot(client):
    with client.websocket_connect("/ws") as ws:
        events = drain_snapshot(ws)
        assert [e["type"] for e in events] == ["system_status", "device_update", "sensor_update"]
        for e in events:
            assert set(e) == {"type", "timestamp", "data"}
            assert e["timestamp"].endswith("Z") and e["type"] in TYPES
        assert events[2]["data"]["source"] == "simulation"
        ws.send_text("ping")
        assert ws.receive_json()["type"] == "system_status"


def test_tick_broadcasts_sensor_and_status(client, tick):
    with client.websocket_connect("/ws") as ws:
        drain_snapshot(ws)
        tick()
        types = []
        while "system_status" not in types:  # status is the last event of a tick
            types.append(ws.receive_json()["type"])
        assert "sensor_update" in types


def test_device_update_and_alert_events(client, tick):
    with client.websocket_connect("/ws") as ws:
        drain_snapshot(ws)
        put_settings(client, operating_mode="manual")
        assert {ws.receive_json()["type"], ws.receive_json()["type"]} == {"system_status", "device_update"}
        client.patch("/api/v1/devices", json={"fan": {"is_on": True, "speed": 80}})
        e = ws.receive_json()
        assert e["type"] == "device_update" and e["data"]["devices"]["fan"]["speed"] == 80
        client.post("/api/v1/sensors/readings", json=reading(source="simulation", temperature=50))
        assert ws.receive_json()["type"] == "sensor_update"
        tick()
        types = []
        while "system_status" not in types:
            types.append(ws.receive_json()["type"])
        assert "alert" in types


def test_multiple_clients_and_disconnect_handling(app, client):
    manager = app.state.ws_manager
    with client.websocket_connect("/ws") as a:
        drain_snapshot(a)
        with client.websocket_connect("/ws") as b:
            drain_snapshot(b)
            assert manager.count == 2
            manager.publish("alert", {"id": 1, "message": "hello"})
            assert a.receive_json()["data"]["message"] == "hello"
            assert b.receive_json()["data"]["message"] == "hello"
        # b closed: the dead client must be dropped and broadcasting must still work for a
        deadline = time.time() + 3
        while manager.count != 1 and time.time() < deadline:
            manager.publish("alert", {"id": 2, "message": "probe"})
            time.sleep(0.05)
        assert manager.count == 1
        manager.publish("alert", {"id": 3, "message": "after-close"})
        for _ in range(100):
            if a.receive_json()["data"]["message"] == "after-close":
                break
        else:
            raise AssertionError("client a never received the broadcast after b disconnected")
    deadline = time.time() + 3
    while manager.count != 0 and time.time() < deadline:
        time.sleep(0.05)
    assert manager.count == 0


def test_invalid_event_type_is_rejected():
    import pytest
    from app.websocket.manager import build_envelope

    with pytest.raises(ValueError):
        build_envelope("bogus", {})
