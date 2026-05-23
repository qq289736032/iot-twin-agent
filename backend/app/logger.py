"""
统一日志配置模块
- 控制台：彩色输出（rich），显示时间、级别、模块名
- 文件：JSON 格式，按日期滚动，保留 30 天
"""

import logging
import logging.handlers
import sys
from pathlib import Path
from datetime import datetime

from rich.console import Console
from rich.logging import RichHandler

# 日志目录
LOG_DIR = Path(__file__).parent.parent / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

# 日志文件路径（按日期命名）
LOG_FILE = LOG_DIR / f"app_{datetime.now().strftime('%Y%m%d')}.log"


def setup_logging(level: str = "INFO") -> None:
    """初始化全局日志配置，应在应用启动时调用一次"""

    log_level = getattr(logging, level.upper(), logging.INFO)

    # ── 控制台 Handler（rich 彩色输出）──────────────────────────────
    console_handler = RichHandler(
        console=Console(stderr=True),
        show_time=True,
        show_path=True,
        rich_tracebacks=True,
        tracebacks_show_locals=False,
        markup=True,
    )
    console_handler.setLevel(log_level)
    console_format = logging.Formatter("%(message)s", datefmt="[%X]")
    console_handler.setFormatter(console_format)

    # ── 文件 Handler（按日期滚动，保留 30 天）──────────────────────
    file_handler = logging.handlers.TimedRotatingFileHandler(
        filename=LOG_FILE,
        when="midnight",
        interval=1,
        backupCount=30,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)  # 文件记录所有级别
    file_format = logging.Formatter(
        fmt='{"time":"%(asctime)s","level":"%(levelname)s","module":"%(name)s","message":"%(message)s"}',
        datefmt="%Y-%m-%dT%H:%M:%S",
    )
    file_handler.setFormatter(file_format)

    # ── Root Logger 配置 ────────────────────────────────────────────
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)
    root_logger.handlers.clear()
    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)

    # 抑制第三方库的冗余日志
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("openai").setLevel(logging.WARNING)

    logging.getLogger(__name__).info(
        f"日志系统初始化完成 | 级别={level} | 文件={LOG_FILE}"
    )


def get_logger(name: str) -> logging.Logger:
    """获取指定名称的 logger，统一命名前缀为 'twin'"""
    return logging.getLogger(f"twin.{name}")
