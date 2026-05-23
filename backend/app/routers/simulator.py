"""
模拟器控制 API

POST /simulator/upgrade  — 触发虚拟固件升级
GET  /simulator/status   — 查询模拟器运行状态
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..logger import get_logger
from ..services.simulator import simulator
from ..services.twin_store import twin_store

logger = get_logger("router.simulator")
router = APIRouter(prefix="/simulator", tags=["simulator"])


class UpgradeRequest(BaseModel):
    device_id: str
    target_firmware: str


@router.post("/upgrade", summary="触发虚拟固件升级")
async def trigger_upgrade(body: UpgradeRequest):
    logger.info(
        f"收到固件升级请求 | device={body.device_id} target={body.target_firmware}"
    )
    result = await simulator.trigger_upgrade(body.device_id, body.target_firmware)
    if not result["success"]:
        raise HTTPException(status_code=404, detail=result["reason"])
    return result


@router.get("/status", summary="模拟器运行状态")
async def simulator_status():
    twins = twin_store.get_all()
    online_count = sum(1 for t in twins if t.online)
    return {
        "running": simulator._running,
        "total_devices": len(twins),
        "online_devices": online_count,
        "offline_devices": len(twins) - online_count,
    }
