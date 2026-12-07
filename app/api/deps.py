from typing import Annotated, Iterator

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.config import AppConfig
from app.websocket.manager import ConnectionManager


def get_db(request: Request) -> Iterator[Session]:
    with request.app.state.session_factory() as db:
        yield db


def get_config(request: Request) -> AppConfig:
    return request.app.state.config


def get_manager(request: Request) -> ConnectionManager:
    return request.app.state.ws_manager


def get_orchestrator(request: Request):
    return request.app.state.orchestrator


DbSession = Annotated[Session, Depends(get_db)]
Config = Annotated[AppConfig, Depends(get_config)]
Manager = Annotated[ConnectionManager, Depends(get_manager)]
