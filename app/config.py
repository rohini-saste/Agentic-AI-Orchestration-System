"""Application configuration loaded from environment variables and .env."""

from __future__ import annotations

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Runtime settings for FactoryMind."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # NVIDIA NIM configuration
    nvidia_api_key: str = ""
    nvidia_base_url: str = "https://integrate.api.nvidia.com/v1"
    nvidia_nemotron_model: str = "nvidia/llama-3.3-nemotron-super-49b-v1"
    nvidia_embedding_model: str = "nvidia/nv-embedqa-e5-v5"
    llm_timeout_seconds: float = 20.0
    llm_max_retries: int = 2

    # Server & runtime
    host: str = "0.0.0.0"
    port: int = 8000
    log_level: str = "INFO"
    simulator_tick_seconds: float = 1.0
    db_path: str = str(BASE_DIR / "factorymind.db")
    usd_output_path: str = str(BASE_DIR / "digital_twin" / "factory.usda")
    knowledge_base_dir: str = str(BASE_DIR / "knowledge_base")
    business_rules_path: str = str(BASE_DIR / "config" / "business_rules.yaml")

    @property
    def has_nvidia_key(self) -> bool:
        """Return True if a non-empty NVIDIA API key is configured."""
        key = (self.nvidia_api_key or "").strip()
        return bool(key) and not key.startswith("your_")


settings = Settings()
