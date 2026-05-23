"""
AI Agent 可调用的 Function 定义

每个 function 对应一个设备操作或查询，
LLM 通过 Function Calling 选择并调用这些函数。
"""

from __future__ import annotations

# OpenAI Function Calling 格式的工具定义
TOOLS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "query_devices",
            "description": "查询设备列表，支持按型号、在线状态、房间、固件版本过滤",
            "parameters": {
                "type": "object",
                "properties": {
                    "model": {
                        "type": "string",
                        "description": "型号过滤，如 LB100、LB200、LB300，不填则查询所有型号",
                    },
                    "online": {
                        "type": "boolean",
                        "description": "在线状态过滤，true=在线，false=离线，不填则查询所有",
                    },
                    "room": {
                        "type": "string",
                        "description": "房间过滤，如 living_room、bedroom、kitchen、study、bathroom",
                    },
                    "firmware": {
                        "type": "string",
                        "description": "固件版本精确过滤，如 2.3.1",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "set_device_state",
            "description": "设置指定设备或房间内所有设备的状态（亮度、色温、RGB）。执行前会自动检查设备能力，不支持的操作会跳过并说明原因。",
            "parameters": {
                "type": "object",
                "properties": {
                    "device_id": {
                        "type": "string",
                        "description": "单台设备ID，如 lb200-0001。与 room 二选一。",
                    },
                    "room": {
                        "type": "string",
                        "description": "房间名称，对房间内所有在线设备执行操作。与 device_id 二选一。",
                    },
                    "brightness": {
                        "type": "integer",
                        "description": "亮度百分比，0-100",
                        "minimum": 0,
                        "maximum": 100,
                    },
                    "color_temp": {
                        "type": "integer",
                        "description": "色温（开尔文），2700（暖黄）到 6500（冷白）",
                        "minimum": 2700,
                        "maximum": 6500,
                    },
                    "rgb": {
                        "type": "object",
                        "description": "RGB 颜色值，如 {r: 255, g: 128, b: 0}",
                        "properties": {
                            "r": {"type": "integer", "minimum": 0, "maximum": 255},
                            "g": {"type": "integer", "minimum": 0, "maximum": 255},
                            "b": {"type": "integer", "minimum": 0, "maximum": 255},
                        },
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_firmware_impact",
            "description": "分析指定固件版本的发版影响范围，返回兼容和不兼容的设备数量及原因",
            "parameters": {
                "type": "object",
                "properties": {
                    "firmware_version": {
                        "type": "string",
                        "description": "要分析的固件版本，如 3.0.0、2.3.1",
                    }
                },
                "required": ["firmware_version"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_firmware_distribution",
            "description": "获取当前在网设备的固件版本分布统计，按型号分组",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_model_info",
            "description": "获取指定型号的详细信息，包括支持的能力、固件版本范围等",
            "parameters": {
                "type": "object",
                "properties": {
                    "model_id": {
                        "type": "string",
                        "description": "型号ID，如 LB100、LB200、LB300",
                    }
                },
                "required": ["model_id"],
            },
        },
    },
]
