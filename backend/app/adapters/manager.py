"""
适配器管理器 — 统一管理所有设备接入适配器的生命周期

职责：
- 注册/注销适配器
- 统一启动/停止
- 路由下行指令到正确的适配器
"""

from __future__ import annotations

from typing import Any

from ..logger import get_logger
from .base import BaseAdapter

logger = get_logger("adapter_manager")


class AdapterManager:
    """适配器管理器"""

    def __init__(self) -> None:
        self._adapters: dict[str, BaseAdapter] = {}

    def register(self, adapter: BaseAdapter) -> None:
        """注册适配器"""
        self._adapters[adapter.name] = adapter
        logger.info(f"适配器注册 | name={adapter.name}")

    def unregister(self, name: str) -> None:
        """注销适配器"""
        if name in self._adapters:
            del self._adapters[name]
            logger.info(f"适配器注销 | name={name}")

    def get(self, name: str) -> BaseAdapter | None:
        return self._adapters.get(name)

    def list_all(self) -> list[str]:
        return list(self._adapters.keys())

    async def start_all(self) -> None:
        """启动所有已注册的适配器"""
        for name, adapter in self._adapters.items():
            try:
                await adapter.start()
                logger.info(f"适配器启动成功 | name={name}")
            except Exception as e:
                logger.error(f"适配器启动失败 | name={name} error={e}", exc_info=True)

    async def stop_all(self) -> None:
        """停止所有适配器"""
        for name, adapter in self._adapters.items():
            try:
                await adapter.stop()
                logger.info(f"适配器停止 | name={name}")
            except Exception as e:
                logger.error(f"适配器停止失败 | name={name} error={e}")

    async def send_command(
        self, device_id: str, command: dict[str, Any], adapter_name: str | None = None
    ) -> dict:
        """
        向设备发送指令。
        如果指定 adapter_name，则使用指定适配器；
        否则尝试所有适配器。
        """
        if adapter_name:
            adapter = self._adapters.get(adapter_name)
            if not adapter:
                return {"success": False, "error": f"适配器 {adapter_name} 不存在"}
            return await adapter.send_command(device_id, command)

        # 尝试所有适配器
        for name, adapter in self._adapters.items():
            result = await adapter.send_command(device_id, command)
            if result.get("success"):
                return result

        return {"success": False, "error": "没有适配器能处理此指令"}


# 全局单例
adapter_manager = AdapterManager()
