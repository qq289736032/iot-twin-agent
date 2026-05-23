"""
模拟器适配器 — 包装现有的 DeviceSimulator

将模拟器纳入适配器体系，统一生命周期管理。
"""

from __future__ import annotations

from typing import Any

from .base import BaseAdapter
from ..services.simulator import simulator


class SimulatorAdapter(BaseAdapter):
    """虚拟设备模拟器适配器"""

    @property
    def name(self) -> str:
        return "simulator"

    async def start(self) -> None:
        self._running = True
        simulator.generate_devices()
        await simulator.start()
        self._logger.info("模拟器适配器启动完成")

    async def stop(self) -> None:
        self._running = False
        await simulator.stop()
        self._logger.info("模拟器适配器已停止")

    async def send_command(self, device_id: str, command: dict[str, Any]) -> dict:
        """模拟器支持虚拟固件升级指令"""
        action = command.get("action")
        if action == "upgrade_firmware":
            target_fw = command.get("target_firmware", "")
            result = await simulator.trigger_upgrade(device_id, target_fw)
            return result
        return {"success": False, "error": f"模拟器不支持指令: {action}"}
