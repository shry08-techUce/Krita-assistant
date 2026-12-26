from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


PACKAGE_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PACKAGE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    openai_api_key: SecretStr | None = None
    openai_model: str = "gpt-4.1-mini"
    openai_vision_model: str = "gpt-4.1-mini"
    ai_provider: str = "openai"
    openai_image_model: str = "gpt-image-1"
    local_ai_base_url: str | None = None
    local_ai_api_key: SecretStr | None = None
    local_ai_model: str | None = None
    api_host: str = "127.0.0.1"
    api_port: int = Field(default=8001, ge=1, le=65535)
    request_timeout_seconds: float = Field(default=60.0, gt=0, le=300)
    max_upload_bytes: int = Field(default=10 * 1024 * 1024, gt=0)
    max_total_upload_bytes: int = Field(default=20 * 1024 * 1024, gt=0)
    max_image_dimension: int = Field(default=8192, gt=0)
    max_image_pixels: int = Field(default=25_000_000, gt=0)
    max_reference_images: int = Field(default=3, ge=0, le=10)
    max_session_messages: int = Field(default=40, ge=2)
    context_storage_path: Path = PACKAGE_DIR / "storage" / "projects"
    asset_storage_path: Path = PACKAGE_DIR / "storage" / "assets"
    job_storage_path: Path = PACKAGE_DIR / "storage" / "jobs"
    ffmpeg_path: str = "ffmpeg"
    blender_path: str | None = None
    allow_destructive_operations: bool = False

    @field_validator("context_storage_path", mode="before")
    @classmethod
    def resolve_context_storage_path(cls, value: str | Path) -> Path:
        if not str(value).strip():
            raise ValueError("context_storage_path cannot be empty")
        path = Path(value)
        if not path.is_absolute():
            path = PACKAGE_DIR.parent / path
        return path.resolve()

    @field_validator("asset_storage_path", "job_storage_path", mode="before")
    @classmethod
    def resolve_storage_paths(cls, value: str | Path) -> Path:
        if not str(value).strip():
            raise ValueError("storage paths cannot be empty")
        path = Path(value)
        if not path.is_absolute():
            path = PACKAGE_DIR.parent / path
        return path.resolve()

    @property
    def openai_configured(self) -> bool:
        return bool(
            self.openai_api_key
            and self.openai_api_key.get_secret_value().strip()
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
