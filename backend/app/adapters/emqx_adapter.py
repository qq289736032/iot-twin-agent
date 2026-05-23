"""
EMQX Webhook 适配器

接收 EMQX Rule Engine 通过 Webhook 推送的设备数据。
这是一个被动适配器（由 HTTP 请求触发），不需要主动连接。

EMQX 配置：
  Rule SQL: SELECT * FROM "devices/+/state"
  Action:   Webhook → POST http://your-service/api/device-report
"""

from __future__ import annotations

from typing import Any

from .base import BaseAdapter


class EmqxWebhookAdapter(BaseAdapter):
    """
    EMQX Webhook 被动适配器

    不需要 start/stop（由 HTTP 路由触发），
    但保留接口以统一管理。
    """

    @property
    def name(self) -> str:
        return "emqx_webhook"

    async def start(self) -> None:
        self._running = True
        self._logger.info(
            "EMQX Webhook 适配器就绪 | "
            "等待 POST /api/device-report 接收数据"
        )

    async def stop(self) -> None:
        self._running = False
        self._logger.info("EMQX Webhook 适配器已停止")

    async def send_command(self, device_id: str, command: dict[str, Any]) -> dict:
        """
        通过 EMQX HTTP API 向设备发送指令（发布 MQTT 消息）

        需要配置 EMQX 的 HTTP API 地址和认证信息。
        TODO: 实现 EMQX Publish API 调用
        """
        self._logger.warning(
            f"EMQX 下行指令暂未实现 | device={device_id} command={command}"
        )
        return {
            "success": False,
            "error": "EMQX 下行指令功能待实现，需配置 EMQX HTTP API",
        }
