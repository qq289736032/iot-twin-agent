"""
示例插件：设备健康检查

展示如何为 AI Agent 添加新工具。
AI 可以调用此工具检查设备的健康状态。
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from .base import BasePlugin
from ..services.twin_store import twin_store


class DeviceHealthPlugin(BasePlugin):
    """设备健康检查工具"""

    @property
    def name(self) -> str:
        return "check_device_health"

    @property
    def description(self) -> str:
        return (
            "检查设备健康状态，包括：长时间离线设备、"
            "固件版本过旧设备、异常状态设备。"
            "用于巡检和问题排查。"
        )

    @property
    def parameters_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "check_type": {
                    "type": "string",
                    "enum": ["offline", "outdated_firmware", "all"],
                    "description": "检查类型：offline=离线设备, outdated_firmware=旧固件, all=全部",
                },
                "threshold_minutes": {
                    "type": "integer",
                    "description": "离线阈值（分钟），超过此时间视为异常离线，默认10分钟",
                    "default": 10,
                },
            },
            "required": [],
        }

    async def execute(self, **kwargs) -> dict[str, Any]:
        check_type = kwargs.get("check_type", "all")
        threshold = kwargs.get("threshold_minutes", 10)

        results = {}

        if check_type in ("offline", "all"):
            # 检查离线设备
            offline_devices = twin_store.query(online=False)
            long_offline = []
            threshold_time = datetime.now() - timedelta(minutes=threshold)
            for d in offline_devices:
                if d.last_seen < threshold_time:
                    long_offline.append({
                        "device_id": d.device_id,
                        "model": d.model_id,
                        "last_seen": d.last_seen.isoformat(),
                        "offline_minutes": int(
                            (datetime.now() - d.last_seen).total_seconds() / 60
                        ),
                    })
            results["offline"] = {
                "total_offline": len(offline_devices),
                "long_offline": len(long_offline),
                "threshold_minutes": threshold,
                "devices": long_offline[:10],
            }

        if check_type in ("outdated_firmware", "all"):
            # 检查旧固件设备（使用最旧的版本作为标准）
            all_twins = twin_store.get_all()
            outdated = []
            # 简单规则：1.0.0 和 2.0.0 视为过旧
            old_versions = {"1.0.0", "2.0.0"}
            for d in all_twins:
                if d.firmware_version in old_versions:
                    outdated.append({
                        "device_id": d.device_id,
                        "model": d.model_id,
                        "firmware": d.firmware_version,
                    })
            results["outdated_firmware"] = {
                "count": len(outdated),
                "devices": outdated[:10],
            }

        self._logger.info(f"健康检查完成 | type={check_type} results_keys={list(results.keys())}")
        return results


# 实例化（启动时自动注册）
device_health_plugin = DeviceHealthPlugin()
