"""
FastAPI 应用主入口

启动流程：
1. 初始化日志系统
2. 创建 FastAPI 应用，注册路由
3. 启动时：从 DB 恢复孪生状态 → 生成虚拟设备 → 启动模拟器后台任务
4. 关闭时：停止模拟器
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pathlib import Path

from .config import settings
from .logger import setup_logging, get_logger
from .routers import (
    twins_router,
    firmware_router,
    simulator_router,
    agent_router,
    ws_router,
    device_report_router,
)
from .services.simulator import simulator
from .services.twin_store import twin_store

# 初始化日志（必须在所有其他 import 之前完成）
setup_logging(settings.log_level)
logger = get_logger("main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # ── 启动 ────────────────────────────────────────────────────────
    logger.info("=" * 60)
    logger.info(f"启动 {settings.app_name} v{settings.app_version}")
    logger.info(f"LLM Provider: {settings.llm_provider}")
    logger.info(f"模拟设备数量: {settings.simulator_device_count}")
    logger.info("=" * 60)

    # 从数据库恢复孪生状态
    recovered = twin_store.load_from_db()
    logger.info(f"数据库恢复完成 | 恢复设备数={recovered}")

    # 生成虚拟设备（如果 DB 为空）
    total = simulator.generate_devices()
    logger.info(f"设备初始化完成 | 总设备数={total}")

    # 启动模拟器后台任务
    await simulator.start()

    logger.info("应用启动完成，开始接受请求")
    yield

    # ── 关闭 ────────────────────────────────────────────────────────
    logger.info("应用开始关闭...")
    await simulator.stop()
    logger.info("应用已安全关闭")


# ── 创建 FastAPI 应用 ────────────────────────────────────────────────

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="AI + 数字孪生 IoT 照明设备管理系统",
    lifespan=lifespan,
)

# CORS（允许前端开发服务器访问）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── 注册路由（统一 /api 前缀）────────────────────────────────────
app.include_router(twins_router, prefix="/api")
app.include_router(firmware_router, prefix="/api")
app.include_router(simulator_router, prefix="/api")
app.include_router(agent_router, prefix="/api")
app.include_router(device_report_router, prefix="/api")
app.include_router(ws_router)  # WebSocket 不加 /api 前缀


@app.get("/api/status", tags=["health"])
async def root():
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "status": "running",
        "devices": twin_store.count(),
    }


@app.get("/api/health", tags=["health"])
async def health():
    twins = twin_store.get_all()
    online = sum(1 for t in twins if t.online)
    return {
        "status": "healthy",
        "total_devices": len(twins),
        "online_devices": online,
        "simulator_running": simulator._running,
    }


# ── 静态文件（前端构建产物）────────────────────────────────────────
# 必须在所有 API 路由注册之后挂载，/ 直接服务前端 index.html
_static_dir = Path(__file__).parent.parent / "static"
if _static_dir.exists():
    app.mount("/", StaticFiles(directory=str(_static_dir), html=True), name="static")
    logger.info(f"前端静态文件已挂载 | 目录={_static_dir}")
else:
    logger.warning(f"前端静态文件目录不存在，跳过挂载 | 目录={_static_dir}")
    logger.warning("请先运行 `cd frontend && npm run build` 构建前端")
