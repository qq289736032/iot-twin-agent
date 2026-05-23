"""应用配置，通过环境变量或 .env 文件覆盖默认值"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # 应用
    app_name: str = "IoT Digital Twin AI"
    app_version: str = "0.1.0"
    log_level: str = "INFO"
    debug: bool = False

    # 数据库
    database_url: str = "sqlite:///./data/twin.db"

    # LLM 配置
    llm_provider: str = "openai"          # openai | ollama
    openai_api_key: str = ""
    openai_base_url: str = ""             # 留空则用 OpenAI 官方
    openai_model: str = "deepseek-chat"
    deepseek_api_key: str = ""            # 环境变量 DEEPSEEK_API_KEY
    deepseek_base_url: str = ""           # 环境变量 DEEPSEEK_BASE_URL
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b"

    # 模拟器
    simulator_device_count: int = 50
    simulator_update_interval: float = 5.0   # 秒
    simulator_offline_probability: float = 0.02  # 每次更新随机离线概率

    # WebSocket
    ws_heartbeat_interval: float = 30.0


settings = Settings()
