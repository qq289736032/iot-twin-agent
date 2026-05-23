"""
适配器基类 — 提供通用功能

所有适配器继承此基类，获得：
- 统一的生命周期管理（start/stop）
- 事件发布能力
- 日志记录
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from ..core.event_bus import event_bus, Event
from ..logger import get_logger


class BaseAdapter(ABC):
    """设备接入适配器基类"""

    def __init__(self) -> None:
        self._running = False
        self._logger = get_logger(f"adapter.{self.name}")

    @property
    @abstractmethod
    def name(self) -> str:
        """适配器名称"""
        ...

    @abstractmethod
    async def start(self) -> None:
        """启动适配器"""
        ...

    @abstractmethod
    async def stop(self) -> None:
        """停止适配器"""
        ...

    async def send_command(self, device_id: str, command: dict[str, Any]) -> dict:
        """向设备发送控制指令（默认不支持，子类按需覆盖）"""
        self._logger.warning(
            f"适配器 {self.name} 不支持发送指令 | device={device_id}"
        )
        return {"success": False, "error": f"适配器 {self.name} 不支持下行指令"}

    # ── 事件发布快捷方法 ────────────────────────────────────────────

    async def emit_state_report(self, device_id: str, state: dict) -> None:
        """发布设备状态上报事件"""
        await event_bus.emit("device.state_reported", Event(
            source=self.name,
            data={"device_id": device_id, "state": state},
        ))

    async def emit_device_online(self, device_id: str) -> None:
        """发布设备上线事件"""
        await event_bus.emit("device.online", Event(
            source=self.name,
            data={"device_id": device_id},
        ))

    async def emit_device_offline(self, device_id: str) -> None:
        """发布设备离线事件"""
        await event_bus.emit("device.offline", Event(
            source=self.name,
            data={"device_id": device_id},
        ))

    async def emit_device_registered(self, device_id: str, info: dict) -> None:
        """发布新设备注册事件"""
        await event_bus.emit("device.registered", Event(
            source=self.name,
            data={"device_id": device_id, **info},
        ))

    async def emit_firmware_changed(
        self, device_id: str, from_ver: str, to_ver: str
    ) -> None:
        """发布固件版本变更事件"""
        await event_bus.emit("device.firmware_changed", Event(
            source=self.name,
            data={
                "device_id": device_id,
                "from_version": from_ver,
                "to_version": to_ver,
            },
        ))
