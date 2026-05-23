"""
静态数据注册表
- MODEL_REGISTRY: 产品型号定义
- FIRMWARE_COMPATIBILITY: 固件兼容性矩阵

这是系统的"知识库"，AI Agent 通过查询这里理解设备能力和固件约束。
"""

from .device import DeviceCapability, ModelDefinition
from .firmware import FirmwareCompatibility

# ── 型号注册表 ──────────────────────────────────────────────────────
#
# LB100: 入门款，仅支持亮度调节，固件 1.x
# LB200: 中端款，支持亮度+色温+RGB，固件 2.x
# LB300: 旗舰款，全能力，仅支持固件 3.x
#
MODEL_REGISTRY: dict[str, ModelDefinition] = {
    "LB100": ModelDefinition(
        model_id="LB100",
        name="智能灯泡入门款",
        description="基础款智能灯泡，支持亮度调节，适合对价格敏感的场景",
        product_type="smart_light",
        hardware_versions=["v1", "v2"],
        capabilities=[DeviceCapability.BRIGHTNESS],
        supported_firmware_prefix=["1."],
        lifecycle_status="active",
    ),
    "LB200": ModelDefinition(
        model_id="LB200",
        name="智能灯泡中端款",
        description="中端智能灯泡，支持亮度、色温和 RGB 调色，适合家居场景",
        product_type="smart_light",
        hardware_versions=["v1", "v2", "v3"],
        capabilities=[
            DeviceCapability.BRIGHTNESS,
            DeviceCapability.COLOR_TEMP,
            DeviceCapability.RGB,
        ],
        supported_firmware_prefix=["2."],
        lifecycle_status="active",
    ),
    "LB300": ModelDefinition(
        model_id="LB300",
        name="智能灯泡旗舰款",
        description="旗舰智能灯泡，支持全部能力包括场景模式和设备联动",
        product_type="smart_light",
        hardware_versions=["v2", "v3"],
        capabilities=[
            DeviceCapability.BRIGHTNESS,
            DeviceCapability.COLOR_TEMP,
            DeviceCapability.RGB,
            DeviceCapability.SCENE,
            DeviceCapability.LINKAGE,
        ],
        supported_firmware_prefix=["3."],
        lifecycle_status="active",
    ),
}

# ── 固件兼容性矩阵 ──────────────────────────────────────────────────
#
# 1.x 系列：仅 LB100，无硬件版本限制
# 2.x 系列：仅 LB200，v1 及以上
# 3.x 系列：仅 LB300，需要 v2 及以上硬件
#
FIRMWARE_COMPATIBILITY: dict[str, FirmwareCompatibility] = {
    "1.": FirmwareCompatibility(
        firmware_prefix="1.",
        firmware_series="1.x",
        compatible_models=["LB100"],
        min_hardware_version={},
        release_notes="LB100 基础固件系列，支持亮度控制",
        is_latest=False,
    ),
    "2.": FirmwareCompatibility(
        firmware_prefix="2.",
        firmware_series="2.x",
        compatible_models=["LB200"],
        min_hardware_version={"LB200": "v1"},
        release_notes="LB200 标准固件系列，支持色温和 RGB",
        is_latest=False,
    ),
    "3.": FirmwareCompatibility(
        firmware_prefix="3.",
        firmware_series="3.x",
        compatible_models=["LB300"],
        min_hardware_version={"LB300": "v2"},
        release_notes="LB300 旗舰固件系列，支持场景和联动，需要 v2 以上硬件",
        is_latest=True,
    ),
}

# 预定义固件版本列表（用于模拟器生成）
FIRMWARE_VERSIONS: dict[str, list[str]] = {
    "LB100": ["1.0.0", "1.1.0", "1.2.0", "1.3.1"],
    "LB200": ["2.0.0", "2.1.0", "2.2.0", "2.3.0", "2.3.1"],
    "LB300": ["3.0.0", "3.0.1", "3.1.0"],
}

# 房间定义（用于模拟器分配设备位置）
ROOMS = ["living_room", "bedroom", "kitchen", "study", "bathroom"]
