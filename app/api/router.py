from fastapi import APIRouter

from app.api import alerts, devices, sensors, settings, system

api_router = APIRouter(prefix="/api/v1")
for module in (sensors, devices, settings, alerts, system):
    api_router.include_router(module.router)
