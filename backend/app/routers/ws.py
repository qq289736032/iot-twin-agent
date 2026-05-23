"""
WebSocket 路由

/ws/twins — 订阅设备孪生状态变化事件
连接后立即推送全量快照，后续实时推送增量事件。
"""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from ..config import settings
from ..logger import get_logger
from ..services.twin_store import twin_store

logger = get_logger("router.ws")
router = APIRouter(tags=["websocket"])


@router.websocket("/ws/twins")
async def ws_twins(websocket: WebSocket):
    await websocket.accept()
    twin_store.register_ws(websocket)
    logger.info(f"WebSocket 连接建立 | client={websocket.client}")

    try:
        # 连接后立即推送全量快照（支持断线重连恢复）
        await twin_store.send_snapshot(websocket)

        # 保持连接，定时发送心跳
        while True:
            try:
                # 等待客户端消息（心跳 pong 或主动断开）
                data = await asyncio.wait_for(
                    websocket.receive_text(),
                    timeout=settings.ws_heartbeat_interval,
                )
                logger.debug(f"WebSocket 收到消息 | client={websocket.client} data={data[:100]}")
            except asyncio.TimeoutError:
                # 超时发送心跳 ping
                try:
                    await websocket.send_text('{"event":"ping"}')
                    logger.debug(f"WebSocket 心跳发送 | client={websocket.client}")
                except Exception:
                    break

    except WebSocketDisconnect:
        logger.info(f"WebSocket 客户端主动断开 | client={websocket.client}")
    except Exception as e:
        logger.warning(f"WebSocket 异常断开 | client={websocket.client} error={e}")
    finally:
        twin_store.unregister_ws(websocket)
