"""
能力约束校验服务

在执行设备操作前，检查目标设备型号是否支持该操作。
这是 AI Agent 感知设备限制的核心机制。
"""

from __future__ import annotations

from ..logger import get_logger
from ..models.device import DeviceCapability, DeviceTwin
from ..models.registry import MODEL_REGISTRY

logger = get_logger("capability_checker")

# 操作名称到能力的映射
OPERATION_CAPABILITY_MAP: dict[str, DeviceCapability] = {
    "set_brightness": DeviceCapability.BRIGHTNESS,
    "set_color_temp": DeviceCapability.COLOR_TEMP,
    "set_rgb": DeviceCapability.RGB,
    "set_scene": DeviceCapability.SCENE,
    "set_linkage": DeviceCapability.LINKAGE,
}


class CapabilityChecker:
    """设备能力约束校验器"""

    @staticmethod
    def check(twin: DeviceTwin, operation: str) -> tuple[bool, str]:
        """
        检查设备是否支持指定操作。

        Returns:
            (supported: bool, reason: str)
            - supported=True 时 reason 为空字符串
            - supported=False 时 reason 描述不支持的原因
        """
        model_def = MODEL_REGISTRY.get(twin.model_id)
        if not model_def:
            reason = f"未知型号 {twin.model_id}，无法校验能力"
            logger.warning(f"能力校验失败 | device={twin.device_id} op={operation} | {reason}")
            return False, reason

        required_cap = OPERATION_CAPABILITY_MAP.get(operation)
        if required_cap is None:
            # 未知操作，允许通过（不在约束范围内）
            logger.debug(f"未知操作类型，跳过能力校验 | op={operation}")
            return True, ""

        if not model_def.supports_capability(required_cap):
            reason = (
                f"型号 {twin.model_id} 不支持 {required_cap.value} 能力，"
                f"该型号仅支持：{[c.value for c in model_def.capabilities]}"
            )
            logger.info(
                f"能力不支持 | device={twin.device_id} model={twin.model_id} "
                f"op={operation} required={required_cap.value}"
            )
            return False, reason

        logger.debug(
            f"能力校验通过 | device={twin.device_id} model={twin.model_id} op={operation}"
        )
        return True, ""

    @staticmethod
    def check_batch(
        twins: list[DeviceTwin], operation: str
    ) -> tuple[list[DeviceTwin], list[tuple[DeviceTwin, str]]]:
        """
        批量校验设备能力。

        Returns:
            (supported_twins, skipped_twins_with_reason)
        """
        supported = []
        skipped = []
        for twin in twins:
            ok, reason = CapabilityChecker.check(twin, operation)
            if ok:
                supported.append(twin)
            else:
                skipped.append((twin, reason))

        logger.info(
            f"批量能力校验 | op={operation} "
            f"支持={len(supported)}台 跳过={len(skipped)}台"
        )
        return supported, skipped

    @staticmethod
    def get_model_capabilities(model_id: str) -> list[str]:
        """获取型号支持的能力列表（字符串形式，供 AI 读取）"""
        model_def = MODEL_REGISTRY.get(model_id)
        if not model_def:
            return []
        return [c.value for c in model_def.capabilities]


capability_checker = CapabilityChecker()
