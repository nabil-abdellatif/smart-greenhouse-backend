"""Print WebSocket events (needs the 'websockets' package, installed with uvicorn[standard])."""
import asyncio
import json
import sys

import websockets


async def main(url, limit):
    async with websockets.connect(url) as ws:
        for _ in range(limit):
            msg = json.loads(await ws.recv())
            print(msg["type"], msg["timestamp"], json.dumps(msg["data"])[:160])


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "ws://127.0.0.1:8000/ws", int(sys.argv[2]) if len(sys.argv) > 2 else 8))
