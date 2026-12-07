# PROGRESS

## Done (all implemented and covered by automated tests)
- [x] FastAPI app factory, configuration (.env), logging, uniform error envelope, CORS
- [x] SQLite + SQLAlchemy models: SensorReading, DeviceState, DeviceCommand, Settings, Alert, Prediction, SystemStatus (indexes, relationship, automatic init + default data)
- [x] Pydantic schemas with validation (ranges, extra fields rejected, ISO 8601 UTC output)
- [x] REST: sensors (readings/latest/history), devices (get/patch/pending/ack), settings (get/put), alerts (list/patch/read-all), system status + simulation control, predictions/latest, health
- [x] WebSocket /ws: exact envelope, 5 event types, multiple clients, safe broadcast, disconnect handling, snapshot on connect
- [x] Background orchestration loop (2 s), clean start/stop in app lifespan
- [x] Temporary simulation engine, controller (thresholds + hysteresis), predictor - isolated behind provider.py
- [x] auto/manual mode protection, simulation/hardware source protection
- [x] Device command queue (pending -> acknowledged/failed/expired), hardware heartbeat/status tracking, hardware_offline alert
- [x] Postman collection, OpenAPI export, fake ESP32 + WebSocket listener scripts

## Verification performed (Linux sandbox, Python 3.12.3, FastAPI 0.165, SQLAlchemy 2.1, Pydantic 2.14)
- `pytest -v`: 54 passed (run 4 times in a row, no flakiness)
- Live `uvicorn` run: REST endpoints, WebSocket events, background loop, and the hardware path with `scripts/esp32_simulator.py` all worked
- NOT verified: Windows PowerShell / Python 3.11 specifically, real ESP32 hardware, the React/3D clients

## Known limitations / next steps
- No authentication, no data retention/cleanup job (readings grow ~43k rows/day)
- ESP32 Arduino sketch in README is an untested example
- Waiting for teammates: final Member 3 engine, Member 4 controller/predictor, confirmed payload contracts
