"""
孪生状态存储服务

职责：
- 内存缓存（dict）提供低延迟读写
- SQLite 持久化，服务重启后恢复状态
- WebSocket 广播：状态变化时通知所有连接的客户端
- 固件升级历史记录
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from ..config import settings
from ..logger import get_logger
from ..models.device import DeviceTwin, FirmwareHistory, DeviceState
from ..models.registry import MODEL_REGISTRY, FIRMWARE_VERSIONS

logger = get_logger("twin_store")


class TwinStore:
    """
    设备孪生状态存储，单例模式。
    提供内存缓存 + SQLite 持久化 + WebSocket 广播。
    """

    def __init__(self) -> None:
        self._twins: dict[str, DeviceTwin] = {}
        self._firmware_history: list[FirmwareHistory] = []
        self._ws_clients: set[Any] = set()  # WebSocket 连接集合
        self._engine = self._init_db()
        logger.info("TwinStore 初始化完成")

    # ── 数据库初始化 ────────────────────────────────────────────────

    def _init_db(self):
        db_path = Path(settings.database_url.replace("sqlite:///", ""))
        db_path.parent.mkdir(parents=True, exist_ok=True)
        engine = create_engine(settings.database_url, echo=False)
        with engine.connect() as conn:
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS device_twins (
                    device_id TEXT PRIMARY KEY,
                    data      TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """))
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS firmware_history (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    device_id   TEXT NOT NULL,
                    from_version TEXT,
                    to_version  TEXT NOT NULL,
                    upgraded_at TEXT NOT NULL,
                    success     INTEGER NOT NULL DEFAULT 1,
                    note        TEXT DEFAULT ''
                )
            """))
            conn.commit()
        logger.info(f"SQLite 数据库就绪 | 路径={db_path.resolve()}")
        return engine

    # ── 设备孪生 CRUD ───────────────────────────────────────────────

    def upsert(self, twin: DeviceTwin) -> None:
        """新增或更新设备孪生（内存 + 持久化）"""
        self._twins[twin.device_id] = twin
        self._persist_twin(twin)
        logger.debug(
            f"孪生更新 | device={twin.device_id} model={twin.model_id} "
            f"fw={twin.firmware_version} online={twin.online}"
        )

    def get(self, device_id: str) -> DeviceTwin | None:
        """按设备ID查询孪生"""
        return self._twins.get(device_id)

    def get_all(self) -> list[DeviceTwin]:
        """获取所有设备孪生"""
        return list(self._twins.values())

    def query(
        self,
        model_id: str | None = None,
        online: bool | None = None,
        firmware_version: str | None = None,
        room: str | None = None,
    ) -> list[DeviceTwin]:
        """按条件过滤查询设备孪生"""
        results = list(self._twins.values())
        if model_id:
            results = [t for t in results if t.model_id == model_id]
        if online is not None:
            results = [t for t in results if t.online == online]
        if firmware_version:
            results = [t for t in results if t.firmware_version == firmware_version]
        if room:
            results = [t for t in results if t.room == room]
        logger.debug(
            f"孪生查询 | model={model_id} online={online} "
            f"firmware={firmware_version} room={room} | 结果={len(results)}台"
        )
        return results

    async def update_state(
        self, device_id: str, state_patch: dict[str, Any], broadcast: bool = True
    ) -> DeviceTwin | None:
        """
        更新设备实时状态，并广播 WebSocket 事件。
        state_patch 只需包含要更新的字段。
        """
        twin = self._twins.get(device_id)
        if not twin:
            logger.warning(f"update_state: 设备不存在 | device={device_id}")
            return None

        # 更新状态字段
        current_state = twin.state.model_dump()
        current_state.update(state_patch)
        twin.state = DeviceState(**current_state)
        twin.last_seen = datetime.now()
        self._persist_twin(twin)

        logger.debug(f"状态更新 | device={device_id} patch={state_patch}")

        if broadcast:
            await self._broadcast({
                "event": "state_changed",
                "device_id": device_id,
                "state": twin.state.model_dump(),
                "online": twin.online,
                "last_seen": twin.last_seen.isoformat(),
            })
        return twin

    async def set_online(self, device_id: str, online: bool) -> None:
        """更新设备在线状态并广播"""
        twin = self._twins.get(device_id)
        if not twin:
            return
        twin.online = online
        twin.last_seen = datetime.now()
        self._persist_twin(twin)
        status = "上线" if online else "离线"
        logger.info(f"设备{status} | device={device_id} model={twin.model_id}")
        await self._broadcast({
            "event": "online_changed",
            "device_id": device_id,
            "online": online,
            "last_seen": twin.last_seen.isoformat(),
        })

    async def upgrade_firmware(
        self, device_id: str, new_version: str, note: str = ""
    ) -> DeviceTwin | None:
        """执行虚拟固件升级，记录历史"""
        twin = self._twins.get(device_id)
        if not twin:
            logger.warning(f"upgrade_firmware: 设备不存在 | device={device_id}")
            return None

        old_version = twin.firmware_version
        history = FirmwareHistory(
            device_id=device_id,
            from_version=old_version,
            to_version=new_version,
            note=note or f"升级 {old_version} → {new_version}",
        )
        self._firmware_history.append(history)
        self._persist_firmware_history(history)

        twin.firmware_version = new_version
        twin.last_seen = datetime.now()
        self._persist_twin(twin)

        logger.info(
            f"固件升级完成 | device={device_id} {old_version} → {new_version}"
        )
        await self._broadcast({
            "event": "firmware_upgraded",
            "device_id": device_id,
            "from_version": old_version,
            "to_version": new_version,
        })
        return twin

    # ── 统计查询 ────────────────────────────────────────────────────

    def firmware_distribution(self) -> dict[str, dict[str, int]]:
        """
        返回固件版本分布统计。
        结构：{model_id: {firmware_version: count}}
        """
        dist: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for twin in self._twins.values():
            dist[twin.model_id][twin.firmware_version] += 1
        result = {m: dict(v) for m, v in dist.items()}
        logger.debug(f"固件分布统计 | {result}")
        return result

    def outdated_devices(
        self, model_id: str, min_firmware: str
    ) -> list[DeviceTwin]:
        """返回指定型号中固件版本低于 min_firmware 的设备列表"""
        results = [
            t for t in self._twins.values()
            if t.model_id == model_id and t.firmware_version < min_firmware
        ]
        logger.debug(
            f"旧固件设备查询 | model={model_id} min_fw={min_firmware} | 结果={len(results)}台"
        )
        return results

    def get_firmware_history(self, device_id: str) -> list[FirmwareHistory]:
        """获取指定设备的固件升级历史"""
        return [h for h in self._firmware_history if h.device_id == device_id]

    def count(self) -> int:
        return len(self._twins)

    # ── WebSocket 广播 ──────────────────────────────────────────────

    def register_ws(self, ws: Any) -> None:
        self._ws_clients.add(ws)
        logger.info(f"WebSocket 客户端连接 | 当前连接数={len(self._ws_clients)}")

    def unregister_ws(self, ws: Any) -> None:
        self._ws_clients.discard(ws)
        logger.info(f"WebSocket 客户端断开 | 当前连接数={len(self._ws_clients)}")

    async def send_snapshot(self, ws: Any) -> None:
        """向新连接的客户端发送全量状态快照"""
        snapshot = {
            "event": "snapshot",
            "twins": [t.to_dict() for t in self._twins.values()],
        }
        try:
            await ws.send_text(json.dumps(snapshot, ensure_ascii=False))
            logger.info(f"快照已发送 | 设备数={len(self._twins)}")
        except Exception as e:
            logger.warning(f"快照发送失败 | error={e}")

    async def _broadcast(self, message: dict[str, Any]) -> None:
        """广播消息到所有 WebSocket 客户端"""
        if not self._ws_clients:
            return
        payload = json.dumps(message, ensure_ascii=False, default=str)
        dead_clients = set()
        for ws in self._ws_clients:
            try:
                await ws.send_text(payload)
            except Exception as e:
                logger.warning(f"WebSocket 广播失败，移除客户端 | error={e}")
                dead_clients.add(ws)
        self._ws_clients -= dead_clients

    # ── SQLite 持久化 ───────────────────────────────────────────────

    def _persist_twin(self, twin: DeviceTwin) -> None:
        try:
            with Session(self._engine) as session:
                session.execute(
                    text("""
                        INSERT INTO device_twins (device_id, data, updated_at)
                        VALUES (:device_id, :data, :updated_at)
                        ON CONFLICT(device_id) DO UPDATE SET
                            data=excluded.data,
                            updated_at=excluded.updated_at
                    """),
                    {
                        "device_id": twin.device_id,
                        "data": twin.model_dump_json(),
                        "updated_at": datetime.now().isoformat(),
                    },
                )
                session.commit()
        except Exception as e:
            logger.error(f"持久化失败 | device={twin.device_id} error={e}")

    def _persist_firmware_history(self, history: FirmwareHistory) -> None:
        try:
            with Session(self._engine) as session:
                session.execute(
                    text("""
                        INSERT INTO firmware_history
                            (device_id, from_version, to_version, upgraded_at, success, note)
                        VALUES
                            (:device_id, :from_version, :to_version, :upgraded_at, :success, :note)
                    """),
                    {
                        "device_id": history.device_id,
                        "from_version": history.from_version,
                        "to_version": history.to_version,
                        "upgraded_at": history.upgraded_at.isoformat(),
                        "success": int(history.success),
                        "note": history.note,
                    },
                )
                session.commit()
        except Exception as e:
            logger.error(f"固件历史持久化失败 | device={history.device_id} error={e}")

    def load_from_db(self) -> int:
        """从 SQLite 恢复孪生状态（服务重启时调用）"""
        count = 0
        try:
            with Session(self._engine) as session:
                rows = session.execute(
                    text("SELECT data FROM device_twins")
                ).fetchall()
                for row in rows:
                    twin = DeviceTwin.model_validate_json(row[0])
                    self._twins[twin.device_id] = twin
                    count += 1

                history_rows = session.execute(
                    text("SELECT device_id, from_version, to_version, upgraded_at, success, note FROM firmware_history")
                ).fetchall()
                for row in history_rows:
                    self._firmware_history.append(FirmwareHistory(
                        device_id=row[0],
                        from_version=row[1],
                        to_version=row[2],
                        upgraded_at=datetime.fromisoformat(row[3]),
                        success=bool(row[4]),
                        note=row[5] or "",
                    ))
        except Exception as e:
            logger.error(f"从数据库恢复失败 | error={e}")
        logger.info(f"从数据库恢复 {count} 台设备孪生")
        return count


# 全局单例
twin_store = TwinStore()
