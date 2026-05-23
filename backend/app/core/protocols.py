"""
抽象协议定义 — 各模块面向接口编程

通过 Protocol 定义接口，具体实现可以替换：
- DeviceAdapter: 设备接入适配器（EMQX Webhook / AWS IoT / MQTT 直连 / 模拟器）
- AgentTool: AI Agent 可扩展工具
- StateStore: 状态存储（当前 SQLite，未来可换 Redis/Ditto）
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class DeviceAdapter(Protocol):
    """
    设备接入适配器协议

    实现此协议即可接入新的设备数据源。
    例如：EmqxWebhookAdapter, AwsIotAdapter, MqttDirectAdapter, SimulatorAdapter
    """

    @property
    def name(self) -> str:
        """适配器名称，用于日志和配置"""
        ...

    async def start(self) -> None:
        """启动适配器（如建立 MQTT 连接、启动轮询等）"""
        ...

    async def stop(self) -> None:
        """停止适配器"""
        ...

    async def send_command(self, device_id: str, command: dict[str, Any]) -> dict:
        """
        向设备发送控制指令

        Args:
            device_id: 目标设备ID
            command: 指令内容，如 {"action": "set_brightness", "value": 50}

        Returns:
            执行结果
        """
        ...


@runtime_checkable
class AgentTool(Protocol):
    """
    AI Agent 可扩展工具协议

    实现此协议即可为 AI Agent 添加新能力。
    工具注册后，AI 可以通过 Function Calling 调用。
    """

    @property
    def name(self) -> str:
        """工具名称（对应 function name）"""
        ...

    @property
    def description(self) -> str:
        """工具描述（给 LLM 看的）"""
        ...

    @property
    def parameters_schema(self) -> dict:
        """参数 JSON Schema"""
        ...

    async def execute(self, **kwargs) -> dict[str, Any]:
        """执行工具逻辑"""
        ...


@runtime_checkable
class StateStore(Protocol):
    """
    状态存储协议

    当前实现：SQLite + 内存缓存
    未来可替换为：Redis、Eclipse Ditto、Azure Digital Twins
    """

    async def get(self, device_id: str) -> dict | None:
        ...

    async def upsert(self, device_id: str, data: dict) -> None:
        ...

    async def query(self, **filters) -> list[dict]:
        ...

    async def delete(self, device_id: str) -> bool:
        ...
