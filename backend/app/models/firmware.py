"""固件兼容性数据模型"""

from __future__ import annotations
from pydantic import BaseModel, Field


class FirmwareCompatibility(BaseModel):
    """描述一个固件版本系列的兼容性约束"""

    firmware_prefix: str = Field(..., description="固件版本前缀，如 '1.' / '2.' / '3.'")
    firmware_series: str = Field(..., description="固件系列名称，如 '1.x' / '2.x' / '3.x'")
    compatible_models: list[str] = Field(..., description="兼容的型号ID列表")
    min_hardware_version: dict[str, str] = Field(
        default_factory=dict,
        description="各型号所需的最低硬件版本，如 {'LB200': 'v2'}",
    )
    release_notes: str = Field(default="", description="版本说明")
    is_latest: bool = Field(default=False, description="是否为最新系列")

    def is_compatible_with(self, model_id: str, hardware_version: str) -> bool:
        """检查指定型号和硬件版本是否兼容此固件系列"""
        if model_id not in self.compatible_models:
            return False
        min_hw = self.min_hardware_version.get(model_id)
        if min_hw is None:
            return True
        # 简单版本比较：v1 < v2 < v3
        return hardware_version >= min_hw
