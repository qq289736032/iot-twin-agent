"""
插件系统 — AI Agent 工具可扩展

每个插件是一个独立的 AgentTool 实现，放在此目录下。
系统启动时自动扫描并注册到 AI Agent。

创建新插件：
1. 在此目录下创建 .py 文件
2. 实现 AgentTool 协议（或继承 BasePlugin）
3. 在文件末尾实例化并导出

示例：
  class WeatherPlugin(BasePlugin):
      name = "get_weather"
      description = "查询指定城市的天气"
      ...

  plugin = WeatherPlugin()
"""

from .base import BasePlugin
from .registry import plugin_registry

__all__ = ["BasePlugin", "plugin_registry"]
