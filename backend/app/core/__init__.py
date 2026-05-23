"""
核心模块 — 提供跨模块共享的基础设施

- event_bus: 事件总线，模块间通过事件通信而非直接调用
- protocols: 抽象协议/接口定义，各模块面向接口编程
"""

from .event_bus import event_bus, Event
from .protocols import DeviceAdapter, AgentTool

__all__ = ["event_bus", "Event", "DeviceAdapter", "AgentTool"]
