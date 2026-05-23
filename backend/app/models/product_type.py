"""
产品类型定义 — 支持不同类型产品的接入扩展

设计思路：
  ProductType 定义一类产品的通用属性和行为模板。
  ModelDefinition 是某个 ProductType 下的具体型号。

  例如：
    ProductType: "smart_light" (智能照明)
      → LB100, LB200, LB300

    ProductType: "sensor" (传感器)
      → TH100 (温湿度), PM200 (空气质量)

    ProductType: "gateway" (网关)
      → GW100 (Zigbee网关), GW200 (蓝牙Mesh网关)

扩展新产品类型：
  1. 定义 ProductType（名称、能力集合、状态字段模板）
  2. 注册到 PRODUCT_TYPES
  3. 在 registry.py 中添加该类型下的具体型号
  4. AI Agent 自动适配（通过 capabilities 感知）
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


# ── 产品类别枚举 ────────────────────────────────────────────────────

class ProductCategory(str, Enum):
    """产品大类"""
    LIGHTING = "lighting"           # 照明设备
    SENSOR = "sensor"               # 传感器
    GATEWAY = "gateway"             # 网关
    SWITCH = "switch"               # 开关/插座
    CAMERA = "camera"               # 摄像头
    APPLIANCE = "appliance"         # 家电
    WEARABLE = "wearable"           # 可穿戴
    INDUSTRIAL = "industrial"       # 工业设备


# ── 产品类型定义 ────────────────────────────────────────────────────

class StateFieldDef(BaseModel):
    """状态字段定义模板"""
    name: str = Field(..., description="字段名")
    type: str = Field(..., description="字段类型: int, float, str, bool, dict")
    description: str = Field(default="", description="字段描述")
    unit: str = Field(default="", description="单位，如 %, °C, lux")
    min_value: float | None = Field(default=None, description="最小值")
    max_value: float | None = Field(default=None, description="最大值")
    default: Any = Field(default=None, description="默认值")


class ProductType(BaseModel):
    """
    产品类型定义

    描述一类产品的通用特征，包括：
    - 该类产品可能具备的所有能力（具体型号是子集）
    - 状态字段模板（该类产品上报哪些数据）
    - 控制指令模板（该类产品支持哪些操作）
    """

    type_id: str = Field(..., description="产品类型唯一标识，如 smart_light")
    name: str = Field(..., description="产品类型名称")
    category: ProductCategory = Field(..., description="产品大类")
    description: str = Field(default="", description="类型描述")

    # 该类产品可能具备的所有能力（具体型号是子集）
    available_capabilities: list[str] = Field(
        default_factory=list,
        description="该类产品所有可能的能力",
    )

    # 状态字段模板
    state_fields: list[StateFieldDef] = Field(
        default_factory=list,
        description="该类产品上报的状态字段定义",
    )

    # 控制指令模板
    commands: list[dict[str, Any]] = Field(
        default_factory=list,
        description="该类产品支持的控制指令定义",
    )

    # 3D 可视化配置
    visualization: dict[str, Any] = Field(
        default_factory=dict,
        description="3D 渲染配置，如几何体类型、颜色映射规则",
    )


# ── 预定义产品类型 ──────────────────────────────────────────────────

PRODUCT_TYPES: dict[str, ProductType] = {
    "smart_light": ProductType(
        type_id="smart_light",
        name="智能照明",
        category=ProductCategory.LIGHTING,
        description="智能灯泡、灯带、面板灯等照明设备",
        available_capabilities=[
            "brightness", "color_temp", "rgb", "scene", "linkage",
        ],
        state_fields=[
            StateFieldDef(name="brightness", type="int", unit="%", min_value=0, max_value=100, default=100, description="亮度"),
            StateFieldDef(name="color_temp", type="int", unit="K", min_value=2700, max_value=6500, description="色温"),
            StateFieldDef(name="rgb", type="dict", description="RGB颜色值 {r,g,b}"),
            StateFieldDef(name="scene", type="str", description="当前场景模式"),
        ],
        commands=[
            {"name": "set_brightness", "params": {"brightness": "int(0-100)"}},
            {"name": "set_color_temp", "params": {"color_temp": "int(2700-6500)"}},
            {"name": "set_rgb", "params": {"rgb": "{r,g,b}"}},
            {"name": "set_scene", "params": {"scene": "str"}},
        ],
        visualization={
            "geometry": "sphere",
            "size": 0.25,
            "emissive": True,
            "color_mapping": "color_temp_to_hex",
            "intensity_mapping": "brightness",
        },
    ),

    "sensor": ProductType(
        type_id="sensor",
        name="传感器",
        category=ProductCategory.SENSOR,
        description="温湿度传感器、空气质量传感器、光照传感器等",
        available_capabilities=[
            "temperature", "humidity", "pm25", "co2", "lux", "motion",
        ],
        state_fields=[
            StateFieldDef(name="temperature", type="float", unit="°C", min_value=-40, max_value=80, description="温度"),
            StateFieldDef(name="humidity", type="float", unit="%", min_value=0, max_value=100, description="湿度"),
            StateFieldDef(name="pm25", type="int", unit="μg/m³", min_value=0, max_value=500, description="PM2.5"),
            StateFieldDef(name="co2", type="int", unit="ppm", min_value=0, max_value=5000, description="CO2浓度"),
            StateFieldDef(name="lux", type="int", unit="lux", min_value=0, max_value=100000, description="光照强度"),
            StateFieldDef(name="motion", type="bool", description="是否检测到运动"),
        ],
        commands=[],  # 传感器通常没有控制指令
        visualization={
            "geometry": "box",
            "size": 0.15,
            "emissive": False,
            "color_mapping": "status_color",  # 正常=绿，异常=红
        },
    ),

    "gateway": ProductType(
        type_id="gateway",
        name="网关",
        category=ProductCategory.GATEWAY,
        description="Zigbee网关、蓝牙Mesh网关、LoRa网关等",
        available_capabilities=[
            "sub_device_management", "protocol_bridge", "local_scene",
            "ota_proxy", "data_cache",
        ],
        state_fields=[
            StateFieldDef(name="sub_device_count", type="int", description="子设备连接数"),
            StateFieldDef(name="cpu_usage", type="float", unit="%", description="CPU使用率"),
            StateFieldDef(name="memory_usage", type="float", unit="%", description="内存使用率"),
            StateFieldDef(name="uptime", type="int", unit="s", description="运行时长"),
            StateFieldDef(name="network_type", type="str", description="网络类型: wifi/ethernet"),
        ],
        commands=[
            {"name": "reboot", "params": {}},
            {"name": "add_sub_device", "params": {"timeout": "int"}},
            {"name": "remove_sub_device", "params": {"sub_device_id": "str"}},
        ],
        visualization={
            "geometry": "cylinder",
            "size": 0.3,
            "emissive": False,
            "color_mapping": "load_color",  # 负载低=绿，高=红
        },
    ),

    "switch": ProductType(
        type_id="switch",
        name="开关/插座",
        category=ProductCategory.SWITCH,
        description="智能开关、智能插座、排插等",
        available_capabilities=[
            "on_off", "power_metering", "timer", "overload_protection",
        ],
        state_fields=[
            StateFieldDef(name="on", type="bool", description="开关状态"),
            StateFieldDef(name="power", type="float", unit="W", description="当前功率"),
            StateFieldDef(name="voltage", type="float", unit="V", description="电压"),
            StateFieldDef(name="current", type="float", unit="A", description="电流"),
            StateFieldDef(name="energy_today", type="float", unit="kWh", description="今日用电量"),
        ],
        commands=[
            {"name": "turn_on", "params": {}},
            {"name": "turn_off", "params": {}},
            {"name": "set_timer", "params": {"action": "str", "delay_seconds": "int"}},
        ],
        visualization={
            "geometry": "box",
            "size": 0.2,
            "emissive": False,
            "color_mapping": "on_off_color",  # 开=亮，关=暗
        },
    ),
}
