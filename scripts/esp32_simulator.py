"""Fake ESP32 for testing the hardware path without a board (standard library only).

Usage (backend running, environment_source = hardware):
    python scripts/esp32_simulator.py --base http://127.0.0.1:8000 --seconds 30
It posts a reading every 2 s, polls /devices/commands/pending every 1 s and acknowledges every command.
"""
import argparse
import json
import random
import time
import urllib.request


def call(method, url, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=5) as resp:
        return json.loads(resp.read().decode())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    ap.add_argument("--seconds", type=int, default=30)
    args = ap.parse_args()
    api = args.base + "/api/v1"
    temp, soil = 27.0, 40.0
    last_post = 0.0
    end = time.time() + args.seconds
    while time.time() < end:
        now = time.time()
        if now - last_post >= 2:
            temp += random.uniform(-0.2, 0.4)
            soil -= 0.3
            r = call("POST", api + "/sensors/readings", {
                "temperature": round(temp, 2), "humidity": 62.0,
                "soil_moisture": round(soil, 2), "light_intensity": 70.0})
            print("POST reading ->", r["id"], r["temperature"])
            last_post = now
        for cmd in call("GET", api + "/devices/commands/pending")["commands"]:
            print("  command:", cmd["device"], cmd["payload"])
            call("POST", f"{api}/devices/commands/{cmd['id']}/ack", {"success": True, "message": "applied"})
            print("  acked", cmd["id"])
        time.sleep(1)


if __name__ == "__main__":
    main()
