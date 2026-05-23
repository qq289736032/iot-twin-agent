from .twins import router as twins_router
from .firmware import router as firmware_router
from .simulator import router as simulator_router
from .agent import router as agent_router
from .ws import router as ws_router
from .device_report import router as device_report_router

__all__ = [
    "twins_router",
    "firmware_router",
    "simulator_router",
    "agent_router",
    "ws_router",
    "device_report_router",
]
