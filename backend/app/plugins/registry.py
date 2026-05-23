"""
插件注册表 — 管理所有已注册的 AI Agent 工具插件
"""

from __future__ import annotations

from typing import Any

from ..logger import get_logger
from .base import BasePlugin

logger = get_logger("plugin_registry")


class PluginRegistry:
    """
    插件注册表

    管理所有 AI Agent 可用的工具插件。
    支持动态注册/注销，运行时可扩展。
    """

    def __init__(self) -> None:
        self._plugins: dict[str, BasePlugin] = {}

    def register(self, plugin: BasePlugin) -> None:
        """注册插件"""
        if plugin.name in self._plugins:
            logger.warning(f"插件重复注册，覆盖 | name={plugin.name}")
        self._plugins[plugin.name] = plugin
        logger.info(f"插件注册 | name={plugin.name} desc={plugin.description[:50]}")

    def unregister(self, name: str) -> None:
        """注销插件"""
        if name in self._plugins:
            del self._plugins[name]
            logger.info(f"插件注销 | name={name}")

    def get(self, name: str) -> BasePlugin | None:
        """获取插件"""
        return self._plugins.get(name)

    def list_all(self) -> list[BasePlugin]:
        """列出所有已注册插件"""
        return list(self._plugins.values())

    def to_openai_tools(self) -> list[dict]:
        """将所有插件转换为 OpenAI Function Calling 格式"""
        return [p.to_openai_tool() for p in self._plugins.values()]

    async def execute(self, name: str, **kwargs) -> dict[str, Any]:
        """执行指定插件"""
        plugin = self._plugins.get(name)
        if not plugin:
            logger.warning(f"插件不存在 | name={name}")
            return {"error": f"未知工具: {name}"}
        try:
            result = await plugin.execute(**kwargs)
            logger.debug(f"插件执行完成 | name={name}")
            return result
        except Exception as e:
            logger.error(f"插件执行异常 | name={name} error={e}", exc_info=True)
            return {"error": str(e)}

    @property
    def count(self) -> int:
        return len(self._plugins)


# 全局单例
plugin_registry = PluginRegistry()
