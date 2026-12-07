# Smart Greenhouse Climate Digital Twin - Backend

FastAPI + SQLAlchemy + SQLite + WebSockets. One modular-monolith application (Member 5 - Backend).
It runs in **Simulation Mode** out of the box and is ready for a real **ESP32** (HTTP polling contract included).

## 1. Quick start (Windows PowerShell)

Python 3.11+ is required (`python --version`).

```powershell
# 1. Extract the ZIP (adjust the path to where you saved it)
Expand-Archive -Path .\smart-greenhouse-backend.zip -DestinationPath . -Force

# 2. Open the project folder
cd .\smart-greenhouse-backend
code .          # optional: open in VS Code

# 3. Create a virtual environment
python -m venv venv

# 4. Activate it
.\venv\Scripts\Activate.ps1

# 5. Install requirements
pip install -r requirements.txt

# 6. Run the application (database is created automatically on first start)
uvicorn app.main:app --reload

# 7. Swagger UI:  http://127.0.0.1:8000/docs     (ReDoc: /redoc)

# 8. Run the tests (in a second terminal, with the venv activated)
pytest -v
```

If PowerShell blocks activation ("running scripts is disabled"), run once:
`Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`, then activate again.
(Alternative without activation: `.\venv\Scripts\python.exe -m uvicorn app.main:app --reload`.)

The SQLite file `greenhouse.db` is created in the folder you start uvicorn from. Delete it to reset all data.
Optional configuration: copy `.env.example` to `.env` (see section 9).

## 2. How it works

```
                       +------------------ FastAPI app (app/main.py) -------------------+
React dashboard  <---> | REST /api/v1/*   WebSocket /ws                                  |
3D twin          <---> |        |               ^ broadcast (after DB commit)            |
ESP32 (later)    <---> |        v               |                                        |
                       |  services/ ---- repositories/ ---- SQLite (SQLAlchemy)          |
                       |        ^                                                        |
                       |  Orchestrator: background loop every 2 s                         |
                       |   simulation.step -> control.decide -> save -> alerts -> predict |
                       +-------------------------------------------------------------------+
```

Two independent switches (both in `PUT /api/v1/settings`):

| Setting | Values | Meaning |
|---|---|---|
| `operating_mode` | `auto` / `manual` | auto: the Control module decides device states every tick. manual: **only** `PATCH /devices` changes devices; auto control never overrides them. |
| `environment_source` | `simulation` / `hardware` | where sensor readings come from. |

**Simulation never overwrites hardware readings** - enforced in four places:
1. the tick produces simulated readings only when `environment_source == simulation`;
2. `POST /sensors/readings` with `"source": "simulation"` returns **409 simulation_blocked** while the source is `hardware`;
3. readings are stored with their `source`, and `/sensors/latest`, control and WebSocket updates use only the active source;
4. `POST /system/simulation/reset` (which would touch device states) returns 409 while the source is `hardware`.

Device commands: every real change of a device creates a `DeviceCommand`.
In **simulation** mode it is auto-acknowledged (no hardware). In **hardware** mode it stays `pending` until the ESP32 polls it (`GET /devices/commands/pending`, every 1 s) and acknowledges it. Pending commands older than `COMMAND_TTL_SECONDS` become `expired`. Commands carry absolute target states, so re-delivery is harmless.

## 3. Project structure

```
smart-greenhouse-backend/
  app/
    main.py                 app factory, lifespan (DB init + loop start/stop), CORS, routers
    core/                   config, logging, errors, time helpers, constants, DB engine, bootstrap/seed
    models/entities.py      SQLAlchemy models
    schemas/                Pydantic request/response contracts
    api/                    routers: sensors, devices, settings, alerts, system (+ deps)
    services/               business logic: orchestrator, devices, sensors, alerts, system, events
    repositories/           database queries
    simulation/             Member 3 contract (base.py), temporary engine, provider.py  <- replace here
    control/                Member 4 contract (base.py), temporary controller/predictor, provider.py <- replace here
    iot/hardware.py         ESP32 connection tracking
    websocket/              ConnectionManager + /ws endpoint
  tests/                    54 automated tests
  scripts/                  esp32_simulator.py, ws_listen.py, export_docs.py
  docs/                     openapi.json, postman_collection.json
  requirements.txt  pytest.ini  .env.example  README.md  PROGRESS.md
```

## 4. REST API (all under `/api/v1`)

| Method & path | Purpose |
|---|---|
| `POST /sensors/readings` | ingest a reading (ESP32). `source` defaults to `hardware` |
| `GET /sensors/latest[?source=]` | latest reading of the active source (404 if none) |
| `GET /sensors/history?source=&start=&end=&limit=&order=` | history (limit 1-1000, default 100, newest first) |
| `GET /devices` | all device states + mode |
| `PATCH /devices` | manual control (409 unless `operating_mode == manual`) |
| `GET /devices/commands/pending` | ESP32: pending commands (counts as a heartbeat) |
| `POST /devices/commands/{id}/ack` | ESP32: acknowledge (`success` true/false) |
| `GET /settings`, `PUT /settings` | mode, source, thresholds, hysteresis (PUT replaces all fields) |
| `GET /alerts[?unread_only=&severity=&limit=]` | list alerts |
| `PATCH /alerts/{id}` | `{"is_read": true}` |
| `POST /alerts/read-all` | mark all read |
| `GET /system/status` | mode, source, simulation flag, hardware status, tick info |
| `POST /system/simulation/{start\|stop\|reset}` | control the simulation |
| `GET /predictions/latest` | latest prediction |
| `GET /health` | liveness |

Errors always use `{"error": {"code": "...", "message": "...", "details": ...}}`
(`validation_error` 422, `manual_mode_required` / `simulation_blocked` / `command_not_pending` 409, `*_not_found` 404).
Timestamps are ISO 8601 UTC with a `Z` suffix.

### Example requests (real output from a running server)

```powershell
curl.exe http://127.0.0.1:8000/api/v1/sensors/latest
# {"id":3,"timestamp":"2026-12-03T01:27:29.033Z","temperature":24.98,"humidity":60.25,"soil_moisture":59.7,"light_intensity":29.99,"source":"simulation"}

curl.exe http://127.0.0.1:8000/api/v1/devices
# {"mode":"auto","environment_source":"simulation","devices":{"fan":{"updated_at":"...Z","updated_by":"system","is_on":false,"speed":0},
#  "water_pump":{...,"is_on":false},"grow_light":{...,"is_on":true,"intensity":100},"servo":{...,"angle":0}}}

curl.exe -X PATCH http://127.0.0.1:8000/api/v1/devices -H "Content-Type: application/json" -d "{\"fan\":{\"is_on\":true}}"
# 409 {"error":{"code":"manual_mode_required","message":"Devices can only be controlled manually while operating_mode is 'manual'. ...","details":null}}
```

Switch to manual mode, then control a device (PowerShell native):

```powershell
$s = Invoke-RestMethod http://127.0.0.1:8000/api/v1/settings
$s.PSObject.Properties.Remove('updated_at'); $s.operating_mode = 'manual'
Invoke-RestMethod -Method Put -Uri http://127.0.0.1:8000/api/v1/settings -ContentType 'application/json' -Body ($s | ConvertTo-Json)

Invoke-RestMethod -Method Patch -Uri http://127.0.0.1:8000/api/v1/devices -ContentType 'application/json' `
  -Body '{"fan":{"is_on":true,"speed":70},"servo":{"angle":90}}'
```

Device body rules for `PATCH /devices` (only listed devices change):
`fan {is_on?, speed 0-100}`, `water_pump {is_on?}`, `grow_light {is_on?, intensity 0-100}`, `servo {angle 0-180}`.
Turning a fan/light on without a value uses 100; setting a value > 0 turns it on, 0 turns it off; a servo is "on" when angle > 0.

ESP32 reading + command cycle (command ids will differ):

```
POST /api/v1/sensors/readings   {"temperature":26.4,"humidity":62,"soil_moisture":47.5,"light_intensity":71}
  -> 201 {"id":4,"timestamp":"...Z","temperature":26.4,...,"source":"hardware"}
GET  /api/v1/devices/commands/pending
  -> {"count":1,"commands":[{"id":2,"device":"fan","payload":{"is_on":true,"speed":70},"status":"pending",
      "issued_by":"manual","created_at":"...Z","delivery_count":1,"acknowledged_at":null,"ack_message":null}]}
POST /api/v1/devices/commands/2/ack   {"success":true,"message":"applied"}
  -> {"id":2,...,"status":"acknowledged","acknowledged_at":"...Z"}
```

### Testing with Swagger and Postman
* **Swagger**: open `/docs`, use *Try it out*. Suggested flow: `GET /settings` -> copy body (remove `updated_at`) -> `PUT /settings` with `"operating_mode":"manual"` -> `PATCH /devices` -> `GET /devices`.
* **Postman**: *Import* `docs/postman_collection.json` (variable `baseUrl` = `http://127.0.0.1:8000`) or import `http://127.0.0.1:8000/openapi.json`.
* **Fake ESP32**: `python scripts/esp32_simulator.py --seconds 30` (after setting `environment_source` to `hardware`).
* **WebSocket**: `python scripts/ws_listen.py ws://127.0.0.1:8000/ws 10`.

## 5. WebSocket `/ws`

Every message has exactly this shape: `{"type": "...", "timestamp": "ISO-8601 UTC", "data": {...}}`

| type | `data` | sent when |
|---|---|---|
| `sensor_update` | same as `GET /sensors/latest` | each simulation tick; each hardware reading posted (active source only) |
| `device_update` | same as `GET /devices` | a device or the mode/source changed |
| `prediction_update` | same as `GET /predictions/latest` | every `PREDICTION_EVERY_N_TICKS` ticks |
| `alert` | one alert (as in `GET /alerts`) | a new alert is raised |
| `system_status` | same as `GET /system/status` | every tick, and when settings change |

On connect the client first receives `system_status`, `device_update`, `sensor_update` (and `prediction_update` if one exists), so a page can render immediately. Sending the text `ping` returns a fresh `system_status`. Multiple clients are supported; a slow or dead client is dropped (2 s send timeout) without affecting the others.

## 6. Database schema (SQLite, created automatically)

| Table | Columns (main) | Notes |
|---|---|---|
| `sensor_readings` | id, timestamp, temperature, humidity, soil_moisture, light_intensity, source | indexes: timestamp, (source, timestamp) |
| `device_states` | id, name (unique), is_on, value, updated_at, updated_by | `value` = fan speed / light intensity / servo angle; 4 rows seeded |
| `device_commands` | id, device_id -> device_states, payload (JSON), issued_by, status, created_at, delivery_count, acknowledged_at, ack_message | status: pending / acknowledged / failed / expired |
| `settings` | single row id=1: operating_mode, environment_source, thresholds, hysteresis | seeded with defaults |
| `alerts` | id, created_at, severity, category, message, is_read | index (is_read, created_at); cooldown per (category, severity) |
| `predictions` | id, created_at, source, horizon_seconds, 4 predicted values, trend (JSON), confidence, algorithm | |
| `system_status` | single row id=1: simulation_running, hardware_connected, last_hardware_seen, last_command_poll, last_tick_at, tick_count, started_at | |

Relationship: `device_states 1 - N device_commands`. Readings are never deleted automatically (about 43,000 rows/day at a 2 s tick - fine for a demo).
Default settings: temperature 18-30 C, humidity 40-80 %, soil_moisture_min 35, light_min 40, hysteresis 1 C / 5 % / 5 % / 35 %.

## 7. Frontend integration (React / Three.js)

```js
const API = "http://127.0.0.1:8000/api/v1";
const latest = await (await fetch(`${API}/sensors/latest`)).json();

const ws = new WebSocket("ws://127.0.0.1:8000/ws");
ws.onmessage = (e) => {
  const { type, timestamp, data } = JSON.parse(e.data);
  if (type === "sensor_update") setSensors(data);          // data.temperature, humidity, soil_moisture, light_intensity
  if (type === "device_update") setDevices(data.devices);  // data.devices.fan.speed, servo.angle, grow_light.intensity ...
  if (type === "alert") pushAlert(data);
  if (type === "prediction_update") setPrediction(data);
  if (type === "system_status") setStatus(data);
};

// toggle manual mode, then control a device
await fetch(`${API}/settings`, { method: "PUT", headers: {"Content-Type": "application/json"}, body: JSON.stringify({ ...settings, operating_mode: "manual" }) });
await fetch(`${API}/devices`, { method: "PATCH", headers: {"Content-Type": "application/json"}, body: JSON.stringify({ fan: { is_on: true, speed: 80 } }) });
```
CORS allows `http://localhost:5173` and `:3000` (Vite / CRA) by default - change `CORS_ORIGINS` in `.env`. Reconnect the WebSocket on `onclose`. The 3D twin can drive visuals from `devices.fan.speed`, `devices.servo.angle` (vent), `devices.grow_light.intensity`, `devices.water_pump.is_on`.

## 8. ESP32 integration

Contract (all JSON over HTTP, no authentication - LAN/demo only):
1. every **2 s**: `POST /api/v1/sensors/readings` with the four sensor values (omit `timestamp` unless the board has NTP time; `source` defaults to `hardware`);
2. every **1 s**: `GET /api/v1/devices/commands/pending`, apply each command's `payload` to the actuator, then `POST /api/v1/devices/commands/{id}/ack` with `{"success": true|false, "message": "..."}`;
3. set `environment_source` to `hardware` (`PUT /settings`) when the board is the data source. If it stays silent for `HARDWARE_TIMEOUT_SECONDS` (10 s) the status shows `hardware_connected: false` and a `hardware_offline` alert is raised.

Command payloads: fan `{"is_on":bool,"speed":0-100}`, water_pump `{"is_on":bool}`, grow_light `{"is_on":bool,"intensity":0-100}`, servo `{"angle":0-180}`.

Arduino-style sketch (**untested example - not run on real hardware**; needs the ArduinoJson library):

```cpp
#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
const char* API = "http://192.168.1.50:8000/api/v1";   // PC running the backend

void postReading(float t, float h, float soil, float light) {
  HTTPClient http; http.begin(String(API) + "/sensors/readings");
  http.addHeader("Content-Type", "application/json");
  String body = "{\"temperature\":" + String(t) + ",\"humidity\":" + String(h) +
                ",\"soil_moisture\":" + String(soil) + ",\"light_intensity\":" + String(light) + "}";
  http.POST(body); http.end();
}

void pollCommands() {
  HTTPClient http; http.begin(String(API) + "/devices/commands/pending");
  if (http.GET() == 200) {
    JsonDocument doc; deserializeJson(doc, http.getString());
    for (JsonObject c : doc["commands"].as<JsonArray>()) {
      const char* dev = c["device"]; JsonObject p = c["payload"];
      // TODO: drive fan / pump / light / servo from p["is_on"], p["speed"], p["intensity"], p["angle"]
      HTTPClient ack; ack.begin(String(API) + "/devices/commands/" + String((int)c["id"]) + "/ack");
      ack.addHeader("Content-Type", "application/json");
      ack.POST("{\"success\":true,\"message\":\"applied\"}"); ack.end();
    }
  }
  http.end();
}
```
Use `scripts/esp32_simulator.py` to test the same flow without a board.

## 9. Configuration (`.env`, all optional)

`DATABASE_URL`, `LOG_LEVEL`, `CORS_ORIGINS` (comma-separated), `TICK_INTERVAL_SECONDS` (2.0), `HARDWARE_TIMEOUT_SECONDS` (10), `COMMAND_TTL_SECONDS` (60), `ALERT_COOLDOWN_SECONDS` (60), `PREDICTION_EVERY_N_TICKS` (5), `ORCHESTRATOR_ENABLED`, `SIMULATION_AUTOSTART`.

## 10. Replacing the temporary Member 3 / Member 4 modules

The backend only talks to them through `provider.py` factories - no other file needs to change.

**Member 3 - simulation** (`app/simulation/`): implement a class with
`step(self, current_state: dict, actuator_states: dict, dt_seconds: float) -> dict` (and optionally `reset()`), exactly as documented in `app/simulation/base.py`, put it in e.g. `app/simulation/real_engine.py`, then edit `app/simulation/provider.py`:
```python
from app.simulation.real_engine import MyEngine
def get_simulation_engine(): return MyEngine()
```
**Member 4 - control & prediction** (`app/control/`): implement `decide(readings, settings, current_devices) -> dict` and `predict(history) -> dict` as documented in `app/control/base.py`, then edit `get_controller()` / `get_predictor()` in `app/control/provider.py`.

Safety net: if a replacement raises, returns NaN or garbage, the tick logs the problem and continues (simulator output is validated and clamped; controller decisions are normalised and invalid ones ignored). Use the unit tests in `tests/test_simulation_control_prediction.py` as a template for contract tests.

## 11. Temporary algorithms (to be replaced)

| Module | Temporary implementation |
|---|---|
| `app/simulation/engine.py` | "physics-lite": compressed 600 s day/night cycle, solar heating, fan/vent exchange, transpiration, soil drying, pump, grow light (+30 % light). Output clamped to valid ranges. |
| `app/control/controller.py` | thresholds + hysteresis (stateless); fan speed levels 40/70/100; vent 0/90 degrees; pump and grow light on/off. Note: `hysteresis_light` must exceed the light the lamp itself adds (30 %) or the lamp chatters. |
| `app/control/predictor.py` | least-squares linear trend over the last 60 readings, 300 s horizon. |

## 12. Assumptions that need team approval

* Control and simulation are Python modules imported by the backend (no HTTP/MQTT between them).
* The backend owns the database schema; Member 6's analytics should read these tables or use `GET /sensors/history`.
* ESP32 transport is plain HTTP polling (no MQTT); no authentication.
* Threshold names / hysteresis fields and the device payload shapes above are proposals until Members 2, 4 and 7 confirm them.
* A device's stored state is the *desired* state (updated when the command is issued); acknowledgement status lives on the command.
* Timestamps from the ESP32 are trusted if supplied; omit them unless the board has NTP time.
