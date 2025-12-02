from pydantic_settings import BaseSettings
from pathlib import Path
from typing import Optional


class Settings(BaseSettings):
    APP_NAME: str = "Local Process Orchestrator"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./orchestrator.db"

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # Process Management
    MAX_CONCURRENT_PROCESSES: int = 50
    PROCESS_LOG_RETENTION_DAYS: int = 7
    LOG_BUFFER_SIZE: int = 10000

    # Paths
    BASE_DIR: Path = Path(__file__).resolve().parent.parent.parent
    LOGS_DIR: Path = BASE_DIR / "logs"
    WORKFLOWS_DIR: Path = BASE_DIR / "workflows"

    # WebSocket
    WS_HEARTBEAT_INTERVAL: int = 30

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()

# Ensure directories exist
settings.LOGS_DIR.mkdir(exist_ok=True)
settings.WORKFLOWS_DIR.mkdir(exist_ok=True)
