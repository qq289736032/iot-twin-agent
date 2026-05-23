"""
设备上报接口（接收 EMQX Webhook 推送）

EMQX Rule Engine 配置：
  SQL:    SELECT * FROM "devices/+/state"
  Action: Webhook → POST http://your-service:8000/api/device-report

设备上报 payload 格式（MQTT 消息体）：
{
    "device_id": "lb200-0001",
    "model_id": "LB200",              // 可选，首次上报时携带
    "hardware_version": "v2",          // 可选，首次上报时携带
    "firmware_version": "2.3.1",
    "state": {
        "brightness": 75,
        "color_temp": 4000,
        "rgb": null
    }
}

EMQX Webhook 推送的完整结构：
{
    "event": "message.publish",
    "topic": "devices/lb200-0001/state",
    "payload": "...(上面的 JSON 字符串)",
    "clientid": "lb200-0001",
    "timestamp": 1700000000
}
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from ..logger import get_logger
from ..models.device import DeviceTwin, DeviceState
from ..models.registry import MODEL_REGISTRY
from ..services.twin_store import twin_store

logger = get_logger("router.device_report")
router = APIRouter(prefix="/device-report", tags=["device-report"])


# ── 请求模型 ─────────────────────────────────────────────────────────

class DeviceStatePayload(BaseModel):
    """设备上报的状态数据"""
    brightness: int | None = None
    color_temp: int | None = None
    rgb: dict[str, int] | None = None
    scene: str | None = None


class DeviceReportPayload(BaseModel):
    """设备直接上报的 payload（MQTT 消息体解析后）"""
    device_id: str
    model_id: str | None = None
    hardware_version: str | None = None
    serial_number: str | None = None
    firmware_version: str | None = None
    room: str | None = None
    state: DeviceStatePayload | None = None


class EmqxWebhookPayload(BaseModel):
    """EMQX Webhook 推送的完整结构"""
    event: str | None = None
    topic: str | None = None
    payload: str | None = None          # JSON 字符串
    clientid: str | None = None
    timestamp: int | None = None
    # EMQX 可能还有其他字段，忽略
    class Config:
        extra = "allow"


# ── 路由 ─────────────────────────────────────────────────────────────

@router.post("", summary="接收设备状态上报（EMQX Webhook 或直接调用）")
async def device_report(request: Request):
    """
    接收设备状态上报，支持两种格式：
    1. EMQX Webhook 格式（带 event/topic/payload 字段）
    2. 直接设备上报格式（直接是设备 payload）
    """
    body = await request.json()
    logger.debug(f"收到设备上报 | body_keys={list(body.keys())}")

    # 判断是 EMQX Webhook 格式还是直接上报
    if "event" in body and "payload" in body:
        return await _handle_emqx_webhook(body)
    else:
        return await _handle_direct_report(body)


@router.post("/batch", summary="批量设备状态上报")
async def device_report_batch(request: Request):
    """批量接收多台设备的状态上报"""
    body = await request.json()
    if not isinstance(body, list):
        return {"success": False, "error": "请求体必须是数组"}

    results = []
    for item in body:
        try:
            result = await _handle_direct_report(item)
            results.append(result)
        except Exception as e:
            results.append({"success": False, "error": str(e)})

    success_count = sum(1 for r in results if r.get("success"))
    logger.info(f"批量上报处理完成 | 总数={len(body)} 成功={success_count}")
    return {"total": len(body), "success": success_count, "results": results}


# ── 内部处理函数 ─────────────────────────────────────────────────────

async def _handle_emqx_webhook(body: dict) -> dict:
    """处理 EMQX Webhook 推送"""
    event = body.get("event", "")
    topic = body.get("topic", "")
    payload_str = body.get("payload", "")
    client_id = body.get("clientid", "")

    logger.info(f"EMQX Webhook | event={event} topic={topic} clientid={client_id}")

    # 处理设备上下线事件
    if event == "client.connected":
        device_id = client_id
        twin = twin_store.get(device_id)
        if twin:
            await twin_store.set_online(device_id, True)
            logger.info(f"设备上线（EMQX事件）| device={device_id}")
        return {"success": True, "action": "device_online", "device_id": device_id}

    if event == "client.disconnected":
        device_id = client_id
        twin = twin_store.get(device_id)
        if twin:
            await twin_store.set_online(device_id, False)
            logger.info(f"设备离线（EMQX事件）| device={device_id}")
        return {"success": True, "action": "device_offline", "device_id": device_id}

    # 处理消息发布事件（设备状态上报）
    if event in ("message.publish", ""):
        try:
            payload = json.loads(payload_str) if isinstance(payload_str, str) else payload_str
        except json.JSONDecodeError as e:
            logger.warning(f"payload JSON 解析失败 | topic={topic} error={e}")
            return {"success": False, "error": f"payload 解析失败: {e}"}

        # 从 topic 提取 device_id（格式：devices/{device_id}/state）
        if not payload.get("device_id") and topic:
            parts = topic.split("/")
            if len(parts) >= 2:
                payload["device_id"] = parts[1]

        return await _handle_direct_report(payload)

    logger.debug(f"忽略未处理的 EMQX 事件 | event={event}")
    return {"success": True, "action": "ignored", "event": event}


async def _handle_direct_report(body: dict) -> dict:
    """处理直接设备上报"""
    device_id = body.get("device_id")
    if not device_id:
        return {"success": False, "error": "缺少 device_id"}

    twin = twin_store.get(device_id)

    if twin:
        # 已存在的设备：更新状态
        state_data = body.get("state", {})
        if state_data:
            await twin_store.update_state(device_id, state_data, broadcast=True)

        # 更新固件版本（如果上报了新版本）
        new_fw = body.get("firmware_version")
        if new_fw and new_fw != twin.firmware_version:
            await twin_store.upgrade_firmware(device_id, new_fw, note="设备自动上报")

        # 标记在线
        if not twin.online:
            await twin_store.set_online(device_id, True)

        logger.info(f"设备状态更新 | device={device_id} state={state_data}")
        return {"success": True, "action": "updated", "device_id": device_id}

    else:
        # 新设备：自动注册
        model_id = body.get("model_id", "LB100")
        hw_ver = body.get("hardware_version", "v1")
        fw_ver = body.get("firmware_version", "1.0.0")
        room = body.get("room", "unknown")
        sn = body.get("serial_number", f"{model_id}-AUTO-{device_id}")

        state_data = body.get("state", {})
        device_state = DeviceState(
            brightness=state_data.get("brightness", 100),
            color_temp=state_data.get("color_temp"),
            rgb=state_data.get("rgb"),
        )

        new_twin = DeviceTwin(
            device_id=device_id,
            model_id=model_id,
            hardware_version=hw_ver,
            serial_number=sn,
            room=room,
            firmware_version=fw_ver,
            online=True,
            state=device_state,
        )
        twin_store.upsert(new_twin)

        logger.info(
            f"新设备自动注册 | device={device_id} model={model_id} "
            f"hw={hw_ver} fw={fw_ver} room={room}"
        )
        return {"success": True, "action": "registered", "device_id": device_id}
