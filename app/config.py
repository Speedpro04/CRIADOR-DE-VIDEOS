"""Configuração central, carregada de variáveis de ambiente (.env)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # fila
    redis_url: str = "redis://localhost:6379/0"

    # escolha de backend por estágio: "production" (GPU) ou "fallback" (sem GPU)
    script_backend: str = "fallback"
    tts_backend: str = "fallback"
    lipsync_backend: str = "fallback"

    # LLM (roteiro)
    llm_provider: str = "gemini"  # gemini | claude
    gemini_api_key: str = ""
    anthropic_api_key: str = ""

    # endpoints GPU
    omnivoice_endpoint: str = ""
    musetalk_endpoint: str = ""
    gpu_api_key: str = ""

    # supabase storage
    supabase_url: str = ""
    supabase_service_key: str = ""
    supabase_bucket: str = "solara-video"

    # entrega
    telegram_bot_token: str = ""

    # paths
    work_dir: Path = Path("./_work")
    assets_dir: Path = Path("./assets")

    def ensure_dirs(self) -> None:
        self.work_dir.mkdir(parents=True, exist_ok=True)
        (self.assets_dir / "music").mkdir(parents=True, exist_ok=True)
        (self.assets_dir / "avatars").mkdir(parents=True, exist_ok=True)
        (self.assets_dir / "fonts").mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.ensure_dirs()
    return s
