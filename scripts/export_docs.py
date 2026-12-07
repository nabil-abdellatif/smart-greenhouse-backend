"""Regenerate docs/openapi.json and docs/postman_collection.json:  python scripts/export_docs.py"""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DATABASE_URL", f"sqlite:///{tempfile.gettempdir()}/greenhouse_docs.db")

from app.main import app  # noqa: E402
from app.schemas.settings import SettingsIn  # noqa: E402

(ROOT / "docs").mkdir(exist_ok=True)
(ROOT / "docs" / "openapi.json").write_text(json.dumps(app.openapi(), indent=2), encoding="utf-8")

H = [{"key": "Content-Type", "value": "application/json"}]


def req(name, method, path, body=None, query=None):
    url = {"raw": "{{baseUrl}}" + path, "host": ["{{baseUrl}}"], "path": path.strip("/").split("/")}
    if query:
        url["query"] = [{"key": k, "value": v} for k, v in query.items()]
        url["raw"] += "?" + "&".join(f"{k}={v}" for k, v in query.items())
    item = {"name": name, "request": {"method": method, "header": H if body is not None else [], "url": url}}
    if body is not None:
        item["request"]["body"] = {"mode": "raw", "raw": json.dumps(body, indent=2)}
    return item


settings_example = SettingsIn.model_config["json_schema_extra"]["example"]
manual = {**settings_example, "operating_mode": "manual"}
hardware = {**settings_example, "environment_source": "hardware", "operating_mode": "manual"}
reading = {"temperature": 26.4, "humidity": 62.0, "soil_moisture": 47.5, "light_intensity": 71.0}
collection = {
    "info": {
        "name": "Smart Greenhouse Backend",
        "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
    },
    "variable": [{"key": "baseUrl", "value": "http://127.0.0.1:8000"}],
    "item": [
        req("Health", "GET", "/health"),
        req("Sensors - latest", "GET", "/api/v1/sensors/latest"),
        req("Sensors - latest (hardware)", "GET", "/api/v1/sensors/latest", query={"source": "hardware"}),
        req("Sensors - history", "GET", "/api/v1/sensors/history", query={"limit": "50", "order": "desc"}),
        req("Sensors - post reading (ESP32)", "POST", "/api/v1/sensors/readings", reading),
        req("Devices - get", "GET", "/api/v1/devices"),
        req("Devices - patch (manual mode)", "PATCH", "/api/v1/devices", {"fan": {"is_on": True, "speed": 70}, "servo": {"angle": 90}}),
        req("Devices - pending commands (ESP32)", "GET", "/api/v1/devices/commands/pending"),
        req("Devices - ack command (ESP32)", "POST", "/api/v1/devices/commands/1/ack", {"success": True, "message": "applied"}),
        req("Settings - get", "GET", "/api/v1/settings"),
        req("Settings - put (auto/simulation defaults)", "PUT", "/api/v1/settings", settings_example),
        req("Settings - put (manual mode)", "PUT", "/api/v1/settings", manual),
        req("Settings - put (manual + hardware)", "PUT", "/api/v1/settings", hardware),
        req("Alerts - list", "GET", "/api/v1/alerts", query={"unread_only": "false"}),
        req("Alerts - mark read", "PATCH", "/api/v1/alerts/1", {"is_read": True}),
        req("Alerts - read all", "POST", "/api/v1/alerts/read-all"),
        req("System - status", "GET", "/api/v1/system/status"),
        req("System - simulation stop", "POST", "/api/v1/system/simulation/stop"),
        req("System - simulation start", "POST", "/api/v1/system/simulation/start"),
        req("System - simulation reset", "POST", "/api/v1/system/simulation/reset"),
        req("Predictions - latest", "GET", "/api/v1/predictions/latest"),
    ],
}
(ROOT / "docs" / "postman_collection.json").write_text(json.dumps(collection, indent=2), encoding="utf-8")
print("docs/openapi.json and docs/postman_collection.json written")
