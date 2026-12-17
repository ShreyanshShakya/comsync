"""Application configuration management."""

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Database
    database_path: Path = Field(
        default=Path("./data/shoppy.db"), description="Path to SQLite database file"
    )

    # Server
    host: str = Field(default="0.0.0.0", description="Server host")
    port: int = Field(default=8000, description="Server port")

    # Explicit browser origins; same-origin deployments need no CORS entry.
    cors_origins: list[str] = Field(
        default_factory=list, description="Allowed browser origins"
    )

    # NVIDIA NIM LLM
    nvidia_api_key: str | None = Field(
        default=None, description="NVIDIA API key for hosted NIM inference"
    )
    nvidia_model: str = Field(
        default="nvidia/nemotron-3-ultra-550b-a55b",
        description="NVIDIA NIM model identifier",
    )
    nvidia_base_url: str = Field(
        default="https://integrate.api.nvidia.com/v1",
        description="NVIDIA NIM OpenAI-compatible API base URL",
    )
    nvidia_timeout: float = Field(
        default=60.0, description="NVIDIA NIM request timeout in seconds"
    )

    # Timezone
    timezone: str = Field(default="Asia/Kolkata", description="Application timezone")

    # Demo
    seed_demo_on_empty: bool = Field(
        default=True, description="Seed demo data on empty database"
    )


settings = Settings()
