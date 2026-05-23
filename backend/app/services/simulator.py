"""
设备模拟器

职责：
- 批量生成虚拟照明设备（LB100/LB200/LB300，覆盖多个固件版本）
- 后台异步任务持续上报设备状态变化
- 随机模拟设备离线/上线事件
- 支持触发虚拟固件升级
"""

from __future__ import annotations

import asyncio
import random
import uuid
from datetime import datetime

from ..config import settings
from ..logger import get_logger
from ..models.device import DeviceTwin, DeviceState, FirmwareHistory
from ..models.registry import MODEL_REGISTRY, FIRMWARE_VERSIONS, ROOMS
from .twin_store import twin_store

logger = get_logger("simulator")

# 各型号设备数量比例（总数由 settings.simulator_device_count 控制）
MODEL_DISTRIBUTION = {
    "LB100": 0.40,  # 40% 入门款
    "LB200": 0.40,  # 40% 中端款
    "LB300": 0.20,  # 20% 旗舰款
}

# 固件版本分布权重（模拟历史积累，旧版本设备更多）
FIRMWARE_WEIGHTS = {
    "LB100": [0.15, 0.20, 0.30, 0.35],   # 1.0.0 ~ 1.3.1，越新越多
    "LB200": [0.10, 0.15, 0.25, 0.25, 0.25],  # 2.0.0 ~ 2.3.1
    "LB300": [0.20, 0.30, 0.50],          # 3.0.0 ~ 3.1.0
}


class DeviceSimulator:
    """虚拟设备模拟器，单例模式"""

    def __init__(self) -> None:
        self._running = False
        self._task: asyncio.Task | None = None
        logger.info("DeviceSimulator 初始化完成")

    # ── 设备生成 ────────────────────────────────────────────────────

    def generate_devices(self, count: int | None = None) -> int:
        """
        批量生成虚拟设备并注册到 TwinStore。
        如果 TwinStore 已有设备（从 DB 恢复），则跳过生成。
        """
        if twin_store.count() > 0:
            logger.info(f"TwinStore 已有 {twin_store.count()} 台设备，跳过生成")
            return twin_store.count()

        total = count or settings.simulator_device_count
        logger.info(f"开始生成 {total} 台虚拟设备...")

        device_index = 1
        for model_id, ratio in MODEL_DISTRIBUTION.items():
            model_count = max(1, round(total * ratio))
            model_def = MODEL_REGISTRY[model_id]
            firmware_list = FIRMWARE_VERSIONS[model_id]
            weights = FIRMWARE_WEIGHTS[model_id]

            for i in range(model_count):
                hw_version = random.choice(model_def.hardware_versions)
                firmware = random.choices(firmware_list, weights=weights)[0]
                room = random.choice(ROOMS)
                device_id = f"{model_id.lower()}-{device_index:04d}"
                sn = f"{model_id}-{datetime.now().strftime('%Y%m')}-{device_index:05d}"

                twin = DeviceTwin(
                    device_id=device_id,
                    model_id=model_id,
                    hardware_version=hw_version,
                    serial_number=sn,
                    room=room,
                    firmware_version=firmware,
                    online=random.random() > 0.05,  # 95% 初始在线
                    state=DeviceState(
                        brightness=random.randint(30, 100),
                        color_temp=random.randint(2700, 6500) if "color_temp" in [c.value for c in model_def.capabilities] else None,
                        rgb=None,
                    ),
                )
                twin_store.upsert(twin)

                # 记录初始固件历史
                history = FirmwareHistory(
                    device_id=device_id,
                    from_version=None,
                    to_version=firmware,
                    note="初始安装",
                )
                twin_store._firmware_history.append(history)
                twin_store._persist_firmware_history(history)

                device_index += 1

        logger.info(
            f"虚拟设备生成完成 | 总数={twin_store.count()} | "
            f"LB100={round(total*0.4)} LB200={round(total*0.4)} LB300={round(total*0.2)}"
        )
        return twin_store.count()

    # ── 后台模拟任务 ────────────────────────────────────────────────

    async def start(self) -> None:
        """启动后台模拟任务"""
        if self._running:
            logger.warning("模拟器已在运行，忽略重复启动")
            return
        self._running = True
        self._task = asyncio.create_task(self._simulation_loop())
        logger.info(
            f"模拟器后台任务启动 | 更新间隔={settings.simulator_update_interval}s "
            f"离线概率={settings.simulator_offline_probability}"
        )

    async def stop(self) -> None:
        """停止后台模拟任务"""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("模拟器后台任务已停止")

    async def _simulation_loop(self) -> None:
        """主模拟循环：定时更新设备状态"""
        logger.info("模拟循环开始运行")
        cycle = 0
        while self._running:
            try:
                await asyncio.sleep(settings.simulator_update_interval)
                cycle += 1
                twins = twin_store.get_all()
                if not twins:
                    continue

                # 每次随机选取 10-20% 的设备更新状态
                sample_size = max(1, len(twins) // random.randint(5, 10))
                selected = random.sample(twins, min(sample_size, len(twins)))

                online_changes = 0
                state_changes = 0

                for twin in selected:
                    # 随机离线/上线事件
                    if twin.online and random.random() < settings.simulator_offline_probability:
                        await twin_store.set_online(twin.device_id, False)
                        online_changes += 1
                        # 30秒后自动恢复（异步，不阻塞循环）
                        asyncio.create_task(
                            self._auto_recover(twin.device_id, delay=30.0)
                        )
                    elif not twin.online and random.random() < 0.3:
                        # 离线设备有 30% 概率自动恢复
                        await twin_store.set_online(twin.device_id, True)
                        online_changes += 1
                    elif twin.online:
                        # 更新实时状态（亮度随机波动）
                        patch: dict = {
                            "brightness": max(10, min(100, twin.state.brightness + random.randint(-5, 5)))
                        }
                        await twin_store.update_state(twin.device_id, patch, broadcast=True)
                        state_changes += 1

                if cycle % 10 == 0:  # 每 10 个周期打印一次汇总日志
                    online_count = sum(1 for t in twins if t.online)
                    logger.info(
                        f"模拟周期 #{cycle} | 总设备={len(twins)} 在线={online_count} "
                        f"本轮状态更新={state_changes} 在线变化={online_changes}"
                    )

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"模拟循环异常 | cycle={cycle} error={e}", exc_info=True)

        logger.info(f"模拟循环结束 | 共运行 {cycle} 个周期")

    async def _auto_recover(self, device_id: str, delay: float) -> None:
        """延迟后自动恢复设备在线状态"""
        await asyncio.sleep(delay)
        twin = twin_store.get(device_id)
        if twin and not twin.online:
            await twin_store.set_online(device_id, True)
            logger.info(f"设备自动恢复在线 | device={device_id}")

    # ── 固件升级触发 ────────────────────────────────────────────────

    async def trigger_upgrade(
        self, device_id: str, target_firmware: str
    ) -> dict:
        """
        触发虚拟固件升级：
        1. 设备先离线 3 秒（模拟升级重启）
        2. 恢复在线，固件版本更新
        """
        twin = twin_store.get(device_id)
        if not twin:
            logger.warning(f"固件升级失败：设备不存在 | device={device_id}")
            return {"success": False, "reason": f"设备 {device_id} 不存在"}

        old_fw = twin.firmware_version
        logger.info(
            f"触发固件升级 | device={device_id} {old_fw} → {target_firmware}"
        )

        # 模拟升级过程：先离线
        await twin_store.set_online(device_id, False)
        await asyncio.sleep(3.0)  # 模拟升级耗时

        # 升级完成，更新固件版本并上线
        await twin_store.upgrade_firmware(device_id, target_firmware, note="模拟升级")
        await twin_store.set_online(device_id, True)

        logger.info(f"固件升级完成 | device={device_id} {old_fw} → {target_firmware}")
        return {
            "success": True,
            "device_id": device_id,
            "from_version": old_fw,
            "to_version": target_firmware,
        }


# 全局单例
simulator = DeviceSimulator()
