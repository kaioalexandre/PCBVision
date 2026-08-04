from functools import lru_cache
import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "PCBVision"
    app_version: str = "0.1.0"
    debug: bool = True
    api_prefix: str = "/api/v1"

    database_url: str = "postgresql+asyncpg://pcbvision:pcbvision@localhost:5432/pcbvision"
    sync_database_url: str = "postgresql://pcbvision:pcbvision@localhost:5432/pcbvision"
    use_sqlite: bool = False
    desktop_mode: bool = False
    desktop_data_dir: Path | None = None

    secret_key: str = "change-me-in-production-use-env-var"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 480

    image_storage_path: Path = Path("image_storage")
    model_storage_path: Path = Path("model_storage")
    demo_images_path: Path = Path("demo_data/images")

    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:3000", "http://127.0.0.1:8000"]

    modbus_host: str = "0.0.0.0"
    modbus_port: int = 5020
    modbus_enabled: bool = True

    worker_poll_interval: float = 0.5
    inspection_timeout_seconds: float = 120.0

    default_admin_email: str = "admin@pcbvision.com"
    default_admin_password: str = "admin123"


@lru_cache
def get_settings() -> Settings:
    settings = Settings()

    if os.getenv("PCBVISION_DESKTOP", "").lower() in ("1", "true", "yes"):
        settings.desktop_mode = True
        settings.use_sqlite = True
        data_dir = Path(os.getenv("PCBVISION_DATA_DIR", Path.home() / "PCBVision"))
        settings.desktop_data_dir = data_dir
        db_path = data_dir / "pcbvision.db"
        settings.database_url = f"sqlite+aiosqlite:///{db_path.as_posix()}"
        settings.sync_database_url = f"sqlite:///{db_path.as_posix()}"
        settings.image_storage_path = data_dir / "image_storage"
        settings.model_storage_path = data_dir / "model_storage"
        settings.demo_images_path = data_dir / "demo_data" / "images"
        settings.cors_origins = list(settings.cors_origins) + [
            "http://localhost:8000",
            "http://127.0.0.1:8000",
        ]

    settings.image_storage_path.mkdir(parents=True, exist_ok=True)
    settings.model_storage_path.mkdir(parents=True, exist_ok=True)
    settings.demo_images_path.mkdir(parents=True, exist_ok=True)
    return settings
