"""
设备孪生 REST API

GET  /twins                          — 批量查询（支持过滤）
GET  /twins/{device_id}              — 查询单台设备
PUT  /twins/{device_id}/state        — 更新设备状态
GET  /twins/stats/firmware-distribution — 固件版本分布统计
GET  /twins/stats/outdated           — 旧固件设备列表
GET  /twins/{device_id}/firmware-history — 固件升级历史
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from ..logger import get_logger
from ..services.twin_store import twin_store

logger = get_logger("router.twins")
router = APIRouter(prefix="/twins", tags=["twins"])


# ── 请求/响应模型 ────────────────────────────────────────────────────

class StateUpdateRequest(BaseModel):
    brightness: int | None = None
    color_temp: int | None = None
    rgb: dict[str, int] | None = None
    scene: str | None = None


# ── 路由 ─────────────────────────────────────────────────────────────

@router.get("", summary="批量查询设备孪生")
async def list_twins(
    model: str | None = Query(None, description="按型号过滤，如 LB200"),
    online: bool | None = Query(None, description="按在线状态过滤"),
    firmware: str | None = Query(None, description="按固件版本精确过滤"),
    room: str | None = Query(None, description="按房间过滤"),
):
    logger.info(f"查询设备列表 | model={model} online={online} firmware={firmware} room={room}")
    twins = twin_store.query(
        model_id=model, online=online, firmware_version=firmware, room=room
    )
    return {"total": len(twins), "devices": [t.to_dict() for t in twins]}


@router.get("/stats/firmware-distribution", summary="固件版本分布统计")
async def firmware_distribution():
    logger.info("查询固件版本分布统计")
    dist = twin_store.firmware_distribution()
    return {"distribution": dist}


@router.get("/stats/outdated", summary="旧固件设备列表")
async def outdated_devices(
    model: str = Query(..., description="型号ID，如 LB200"),
    min_firmware: str = Query(..., description="最低固件版本，低于此版本视为旧固件"),
):
    logger.info(f"查询旧固件设备 | model={model} min_firmware={min_firmware}")
    devices = twin_store.outdated_devices(model_id=model, min_firmware=min_firmware)
    return {
        "model": model,
        "min_firmware": min_firmware,
        "count": len(devices),
        "devices": [t.to_dict() for t in devices],
    }


@router.get("/{device_id}", summary="查询单台设备孪生")
async def get_twin(device_id: str):
    logger.info(f"查询设备孪生 | device={device_id}")
    twin = twin_store.get(device_id)
    if not twin:
        logger.warning(f"设备不存在 | device={device_id}")
        raise HTTPException(status_code=404, detail=f"设备 {device_id} 不存在")
    return twin.to_dict()


@router.put("/{device_id}/state", summary="更新设备实时状态")
async def update_state(device_id: str, body: StateUpdateRequest):
    logger.info(f"更新设备状态 | device={device_id} patch={body.model_dump(exclude_none=True)}")
    patch = body.model_dump(exclude_none=True)
    if not patch:
        raise HTTPException(status_code=400, detail="请求体不能为空")
    twin = await twin_store.update_state(device_id, patch)
    if not twin:
        raise HTTPException(status_code=404, detail=f"设备 {device_id} 不存在")
    return {"success": True, "device": twin.to_dict()}


@router.get("/{device_id}/firmware-history", summary="固件升级历史")
async def firmware_history(device_id: str):
    logger.info(f"查询固件历史 | device={device_id}")
    twin = twin_store.get(device_id)
    if not twin:
        raise HTTPException(status_code=404, detail=f"设备 {device_id} 不存在")
    history = twin_store.get_firmware_history(device_id)
    return {
        "device_id": device_id,
        "count": len(history),
        "history": [h.model_dump(mode="json") for h in history],
    }
