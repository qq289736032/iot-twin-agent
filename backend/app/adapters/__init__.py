"""
设备接入适配器

每种接入方式一个适配器，实现 DeviceAdapter 协议。
通过配置选择启用哪些适配器。

已实现：
- SimulatorAdapter: 虚拟设备模拟器（开发/演示用）
- EmqxWebhookAdapter: EMQX Rule Engine Webhook 接入

待实现：
- MqttDirectAdapter: 直接 MQTT 订阅（aiomqtt）
- AwsIotAdapter: AWS IoT Core 接入
- HttpPollingAdapter: HTTP 轮询外部 API
"""

from .base import BaseAdapter
from .simulator_adapter import SimulatorAdapter
from .emqx_adapter import EmqxWebhookAdapter

__all__ = ["BaseAdapter", "SimulatorAdapter", "EmqxWebhookAdapter"]
