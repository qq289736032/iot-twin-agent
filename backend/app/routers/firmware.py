"""
固件兼容性 API

GET /firmware/{version}/impact  — 发版影响范围分析
GET /firmware/compatibility     — 查询完整兼容性矩阵
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..logger import get_logger
from ..models.registry import FIRMWARE_COMPATIBILITY, MODEL_REGISTRY
from ..services.twin_store import twin_store

logger = get_logger("router.firmware")
router = APIRouter(prefix="/firmware", tags=["firmware"])


@router.get("/compatibility", summary="查询固件兼容性矩阵")
async def get_compatibility():
    logger.info("查询固件兼容性矩阵")
    return {
        "matrix": [
            {
                "firmware_series": fc.firmware_series,
                "compatible_models": fc.compatible_models,
                "min_hardware_version": fc.min_hardware_version,
                "release_notes": fc.release_notes,
                "is_latest": fc.is_latest,
            }
            for fc in FIRMWARE_COMPATIBILITY.values()
        ]
    }


@router.get("/{version}/impact", summary="固件发版影响范围分析")
async def firmware_impact(version: str):
    """
    分析指定固件版本的发版影响：
    - 兼容设备数量（按型号分组）
    - 不兼容设备数量
    - 建议的灰度发布顺序
    """
    logger.info(f"分析固件发版影响 | version={version}")

    # 找到对应的兼容性规则
    matched_compat = None
    for prefix, compat in FIRMWARE_COMPATIBILITY.items():
        if version.startswith(prefix):
            matched_compat = compat
            break

    if not matched_compat:
        logger.warning(f"未找到固件版本的兼容性规则 | version={version}")
        raise HTTPException(
            status_code=404,
            detail=f"未找到固件版本 {version} 的兼容性规则",
        )

    all_twins = twin_store.get_all()
    compatible_by_model: dict[str, list[str]] = {}
    incompatible_by_model: dict[str, list[str]] = {}
    incompatible_reasons: dict[str, str] = {}

    for twin in all_twins:
        model_id = twin.model_id
        if matched_compat.is_compatible_with(model_id, twin.hardware_version):
            compatible_by_model.setdefault(model_id, []).append(twin.device_id)
        else:
            incompatible_by_model.setdefault(model_id, []).append(twin.device_id)
            if model_id not in incompatible_reasons:
                if model_id not in matched_compat.compatible_models:
                    incompatible_reasons[model_id] = (
                        f"型号 {model_id} 不在固件 {version} 的兼容列表中"
                    )
                else:
                    min_hw = matched_compat.min_hardware_version.get(model_id, "")
                    incompatible_reasons[model_id] = (
                        f"型号 {model_id} 硬件版本 {twin.hardware_version} "
                        f"低于最低要求 {min_hw}"
                    )

    total_compatible = sum(len(v) for v in compatible_by_model.values())
    total_incompatible = sum(len(v) for v in incompatible_by_model.values())

    logger.info(
        f"固件发版影响分析完成 | version={version} "
        f"兼容={total_compatible}台 不兼容={total_incompatible}台"
    )

    return {
        "firmware_version": version,
        "firmware_series": matched_compat.firmware_series,
        "summary": {
            "total_devices": len(all_twins),
            "compatible_count": total_compatible,
            "incompatible_count": total_incompatible,
        },
        "compatible_by_model": {
            model: {"count": len(devices), "device_ids": devices[:10]}  # 最多返回10个示例
            for model, devices in compatible_by_model.items()
        },
        "incompatible_by_model": {
            model: {
                "count": len(devices),
                "reason": incompatible_reasons.get(model, ""),
                "device_ids": devices[:10],
            }
            for model, devices in incompatible_by_model.items()
        },
        "recommendation": (
            f"建议仅对以下型号推送固件 {version}：{matched_compat.compatible_models}。"
            f"共 {total_compatible} 台设备兼容，{total_incompatible} 台设备需排除。"
        ),
    }
