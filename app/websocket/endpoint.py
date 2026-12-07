import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool

from app.services.events import build_snapshot, status_event

logger = logging.getLogger(__name__)
router = APIRouter()


def _snapshot(app):
    with app.state.session_factory() as db:
        return build_snapshot(db, app.state.config)


def _status(app):
    with app.state.session_factory() as db:
        return status_event(db, app.state.config)


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """Live events. Every message: {"type", "timestamp", "data"}.

    On connect the client receives system_status, device_update, sensor_update (and prediction_update if any).
    Sending the text "ping" returns a fresh system_status event.
    """
    app = websocket.app
    manager = app.state.ws_manager
    await manager.connect(websocket)
    try:
        for event_type, data in await run_in_threadpool(_snapshot, app):
            await manager.send_event(websocket, event_type, data)
        while True:
            text = await websocket.receive_text()
            if text.strip().lower() == "ping":
                event_type, data = await run_in_threadpool(_status, app)
                await manager.send_event(websocket, event_type, data)
    except WebSocketDisconnect:
        pass
    except Exception:  # noqa: BLE001
        logger.info("WebSocket connection closed with an error", exc_info=True)
    finally:
        manager.disconnect(websocket)
