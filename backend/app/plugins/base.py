"""
插件基类 — AI Agent 工具扩展点
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from ..logger import get_logger


class BasePlugin(ABC):
    """
    AI Agent 工具插件基类

    子类需要实现：
    - name: 工具名称（对应 Function Calling 的 function name）
    - description: 工具描述（给 LLM 看的，影响 AI 是否选择调用）
    - parameters_schema: 参数 JSON Schema
    - execute(**kwargs): 执行逻辑
    """

    def __init__(self) -> None:
        self._logger = get_logger(f"plugin.{self.name}")

    @property
    @abstractmethod
    def name(self) -> str:
        ...

    @property
    @abstractmethod
    def description(self) -> str:
        ...

    @property
    @abstractmethod
    def parameters_schema(self) -> dict:
        """
        OpenAI Function Calling 格式的参数 schema。
        示例：
        {
            "type": "object",
            "properties": {
                "city": {"type": "string", "description": "城市名称"}
            },
            "required": ["city"]
        }
        """
        ...

    @abstractmethod
    async def execute(self, **kwargs) -> dict[str, Any]:
        """执行工具逻辑，返回结果字典"""
        ...

    def to_openai_tool(self) -> dict:
        """转换为 OpenAI Function Calling 格式"""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters_schema,
            },
        }
