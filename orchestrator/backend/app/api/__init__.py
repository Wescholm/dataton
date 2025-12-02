from fastapi import APIRouter
from .workflows import router as workflows_router
from .runs import router as runs_router
from .schedules import router as schedules_router
from .system import router as system_router
from .websocket import router as websocket_router

api_router = APIRouter()

api_router.include_router(workflows_router, prefix="/workflows", tags=["workflows"])
api_router.include_router(runs_router, prefix="/runs", tags=["runs"])
api_router.include_router(schedules_router, prefix="/schedules", tags=["schedules"])
api_router.include_router(system_router, prefix="/system", tags=["system"])
api_router.include_router(websocket_router, prefix="/ws", tags=["websocket"])
