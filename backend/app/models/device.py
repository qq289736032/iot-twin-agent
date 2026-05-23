"""
设备孪生数据模型

DeviceCapability  — 设备能力枚举
ModelDefinition   — 型号定义（静态，来自注册表）
DeviceTwin        — 设备孪生实例（动态，每台设备一个）
FirmwareHistory   — 固件升级历史记录
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


# ── 设备能力枚举 ────────────────────────────────────────────────────

class DeviceCapability(str, Enum):
    """设备支持的操作能力"""
    BRIGHTNESS = "brightness"       # 调节亮度
    COLOR_TEMP = "color_temp"       # 调节色温
    RGB = "rgb"                     # RGB 调色
    SCENE = "scene"                 # 场景模式
    LINKAGE = "linkage"             # 设备联动


# ── 型号定义 ────────────────────────────────────────────────────────

class ModelDefinition(BaseModel):
    """型号注册表条目，描述一个产品型号的静态属性"""

    model_id: str = Field(..., description="型号唯一标识，如 LB100")
    name: str = Field(..., description="型号名称")
    description: str = Field(default="", description="型号描述")
    product_type: str = Field(default="smart_light", description="产品类型ID，关联 ProductType")
    hardware_versions: list[str] = Field(..., description="支持的硬件版本列表")
    capabilities: list[DeviceCapability] = Field(..., description="该型号支持的能力集合")
    supported_firmware_prefix: list[str] = Field(
        ..., description="支持的固件版本前缀，如 ['1.', '2.']"
    )
    lifecycle_status: str = Field(
        default="active", description="生命周期状态：active | eol | discontinued"
    )

    def supports_capability(self, cap: DeviceCapability | str) -> bool:
        """检查该型号是否支持指定能力"""
        if isinstance(cap, str):
            try:
                cap = DeviceCapability(cap)
            except ValueError:
                return False
        return cap in self.capabilities

    def supports_firmware(self, firmware_version: str) -> bool:
        """检查该型号是否支持指定固件版本"""
        return any(firmware_version.startswith(prefix) for prefix in self.supported_firmware_prefix)


# ── 设备孪生实例 ────────────────────────────────────────────────────

class DeviceState(BaseModel):
    """设备实时状态数据"""
    brightness: int = Field(default=100, ge=0, le=100, description="亮度百分比 0-100")
    color_temp: int | None = Field(default=None, description="色温 K，如 2700-6500")
    rgb: dict[str, int] | None = Field(default=None, description="RGB 值，如 {r:255,g:128,b:0}")
    scene: str | None = Field(default=None, description="当前场景模式名称")


class DeviceTwin(BaseModel):
    """设备数字孪生实例，镜像一台物理设备的完整状态"""

    # 身份信息
    device_id: str = Field(..., description="设备唯一标识")
    model_id: str = Field(..., description="型号ID，关联 ModelDefinition")
    hardware_version: str = Field(..., description="硬件版本，如 v1/v2/v3")
    serial_number: str = Field(..., description="序列号")
    room: str = Field(default="unknown", description="所在房间，如 living_room/bedroom/kitchen")

    # 固件信息
    firmware_version: str = Field(..., description="当前运行的固件版本")

    # 运行状态
    online: bool = Field(default=True, description="是否在线")
    last_seen: datetime = Field(default_factory=datetime.now, description="最后上报时间")

    # 实时状态
    state: DeviceState = Field(default_factory=DeviceState, description="设备实时状态")

    # 元数据
    created_at: datetime = Field(default_factory=datetime.now, description="孪生创建时间")

    def to_dict(self) -> dict[str, Any]:
        """序列化为字典，用于 WebSocket 推送和 API 响应"""
        return self.model_dump(mode="json")


# ── 固件升级历史 ────────────────────────────────────────────────────

class FirmwareHistory(BaseModel):
    """设备固件升级历史记录"""

    device_id: str
    from_version: str | None = Field(default=None, description="升级前版本，None 表示初始安装")
    to_version: str = Field(..., description="升级后版本")
    upgraded_at: datetime = Field(default_factory=datetime.now)
    success: bool = Field(default=True)
    note: str = Field(default="", description="备注，如升级原因或失败原因")
