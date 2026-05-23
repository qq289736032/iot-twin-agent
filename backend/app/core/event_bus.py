"""
事件总线 — 模块间解耦通信

设计思路：
  模块之间不直接调用，而是通过事件通信。
  例如：设备上报 → 发布 "device.state_changed" 事件
       → TwinStore 订阅并更新状态
       → WebSocket 订阅并广播前端
       → AI Agent 订阅并检测异常

这样新增功能（如告警、日志分析）只需订阅事件，不需要修改现有代码。

使用方式：
  # 订阅
  @event_bus.on("device.state_changed")
  async def handle_state_change(event: Event):
      ...

  # 发布
  await event_bus.emit("device.state_changed", Event(
      source="simulator",
      data={"device_id": "xxx", "state": {...}}
  ))
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Coroutine

from ..logger import get_logger

logger = get_logger("event_bus")


@dataclass
class Event:
    """事件数据结构"""
    source: str                                    # 事件来源模块
    data: dict[str, Any] = field(default_factory=dict)  # 事件数据
    timestamp: datetime = field(default_factory=datetime.now)
    event_type: str = ""                           # 由 emit 时自动填充


# 事件处理器类型
EventHandler = Callable[[Event], Coroutine[Any, Any, None]]


class EventBus:
    """
    异步事件总线

    支持：
    - 精确匹配：on("device.state_changed", handler)
    - 通配符匹配：on("device.*", handler) — 匹配所有 device 开头的事件
    - 全局监听：on("*", handler) — 监听所有事件
    """

    def __init__(self) -> None:
        self._handlers: dict[str, list[EventHandler]] = {}
        self._stats: dict[str, int] = {}  # 事件触发计数
        logger.info("事件总线初始化完成")

    def on(self, event_type: str, handler: EventHandler | None = None):
        """
        注册事件处理器。可作为装饰器使用：

        @event_bus.on("device.state_changed")
        async def handle(event): ...
        """
        def decorator(fn: EventHandler) -> EventHandler:
            if event_type not in self._handlers:
                self._handlers[event_type] = []
            self._handlers[event_type].append(fn)
            logger.debug(f"注册事件处理器 | event={event_type} handler={fn.__name__}")
            return fn

        if handler is not None:
            decorator(handler)
            return handler
        return decorator

    def off(self, event_type: str, handler: EventHandler) -> None:
        """移除事件处理器"""
        if event_type in self._handlers:
            self._handlers[event_type] = [
                h for h in self._handlers[event_type] if h != handler
            ]

    async def emit(self, event_type: str, event: Event | None = None) -> None:
        """
        发布事件，异步调用所有匹配的处理器。
        处理器异常不会影响其他处理器执行。
        """
        if event is None:
            event = Event(source="unknown")
        event.event_type = event_type

        # 统计
        self._stats[event_type] = self._stats.get(event_type, 0) + 1

        # 收集匹配的处理器
        handlers = self._match_handlers(event_type)
        if not handlers:
            return

        logger.debug(
            f"事件发布 | type={event_type} source={event.source} "
            f"handlers={len(handlers)}"
        )

        # 并发执行所有处理器
        tasks = []
        for handler in handlers:
            tasks.append(self._safe_call(handler, event, event_type))
        await asyncio.gather(*tasks)

    def _match_handlers(self, event_type: str) -> list[EventHandler]:
        """匹配事件处理器（支持通配符）"""
        matched = []

        # 精确匹配
        if event_type in self._handlers:
            matched.extend(self._handlers[event_type])

        # 通配符匹配：device.* 匹配 device.state_changed
        prefix = event_type.rsplit(".", 1)[0] + ".*" if "." in event_type else ""
        if prefix and prefix in self._handlers:
            matched.extend(self._handlers[prefix])

        # 全局监听
        if "*" in self._handlers:
            matched.extend(self._handlers["*"])

        return matched

    async def _safe_call(
        self, handler: EventHandler, event: Event, event_type: str
    ) -> None:
        """安全调用处理器，捕获异常避免影响其他处理器"""
        try:
            await handler(event)
        except Exception as e:
            logger.error(
                f"事件处理器异常 | event={event_type} "
                f"handler={handler.__name__} error={e}",
                exc_info=True,
            )

    def get_stats(self) -> dict[str, int]:
        """获取事件触发统计"""
        return dict(self._stats)

    def list_handlers(self) -> dict[str, list[str]]:
        """列出所有注册的处理器（调试用）"""
        return {
            event: [h.__name__ for h in handlers]
            for event, handlers in self._handlers.items()
        }


# 全局单例
event_bus = EventBus()
