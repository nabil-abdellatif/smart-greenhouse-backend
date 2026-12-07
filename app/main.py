"""Smart Greenhouse Climate Digital Twin - FastAPI backend (modular monolith)."""
import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.control.provider import get_controller, get_predictor
from app.core.bootstrap import init_db
from app.core.config import AppConfig, get_config
from app.core.database import create_db_engine, make_session_factory
from app.core.errors import register_error_handlers
from app.core.logging import setup_logging
from app.core.time import to_iso, utcnow
from app.services.orchestrator import Orchestrator
from app.simulation.provider import get_simulation_engine
from app.websocket.endpoint import router as ws_router
from app.websocket.manager import ConnectionManager

logger = logging.getLogger(__name__)


def create_app(config: AppConfig | None = None) -> FastAPI:
    config = config or get_config()
    setup_logging(config.log_level)

    engine = create_db_engine(config.database_url)
    session_factory = make_session_factory(engine)
    manager = ConnectionManager()
    orchestrator = Orchestrator(session_factory, config, manager, get_simulation_engine(), get_controller(), get_predictor())

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        init_db(engine, session_factory, config)
        manager.bind_loop(asyncio.get_running_loop())
        if config.orchestrator_enabled:
            await orchestrator.start()
        logger.info("%s started", config.app_name)
        yield
        await orchestrator.stop()
        await manager.close_all()
        engine.dispose()
        logger.info("Shutdown complete")

    app = FastAPI(
        title=config.app_name,
        version=config.app_version,
        description="REST + WebSocket backend for the Smart Greenhouse Digital Twin (simulation mode first, ESP32 ready).",
        lifespan=lifespan,
    )
    app.state.config = config
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.ws_manager = manager
    app.state.orchestrator = orchestrator

    origins = config.cors_origin_list
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials="*" not in origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_error_handlers(app)
    app.include_router(api_router)
    app.include_router(ws_router)

    @app.get("/health", tags=["System"], summary="Liveness probe")
    def health():
        return {"status": "ok", "version": config.app_version, "time": to_iso(utcnow())}

    return app


app = create_app()
