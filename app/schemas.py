"""Contratos de entrada/saída da API e do pipeline."""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class Platform(str, Enum):
    reels = "reels"      # Instagram Reels 9:16
    tiktok = "tiktok"    # TikTok 9:16
    status = "status"    # WhatsApp/Telegram Status 9:16


class JobStatus(str, Enum):
    queued = "queued"
    running = "running"
    done = "done"
    failed = "failed"


class Branding(BaseModel):
    """Identidade visual do tenant aplicada no vídeo."""

    logo_url: Optional[str] = None
    primary_color: str = "#1A1A2E"
    accent_color: str = "#E8A020"
    cta_text: Optional[str] = Field(default=None, description="Chamada final, ex: 'Agende pelo link da bio'")


class VideoRequest(BaseModel):
    """Pedido de geração de um vídeo de ~30s."""

    tenant_id: str = Field(..., description="Cliente isolado (clínica, marcenaria, etc.)")
    product: str = Field(..., description="Produto Axos que pediu: solara-estetica | solara-auto | opus ...")

    avatar_id: str = Field(..., description="Avatar/'garota propaganda' a usar (ref. de voz + face)")
    theme: str = Field(..., description="Tema do vídeo OU roteiro pronto se script_override=True")
    script_override: bool = Field(default=False, description="Se True, 'theme' já é o roteiro final")

    platform: Platform = Platform.reels
    language: str = "pt-BR"
    duration_s: int = Field(default=30, ge=10, le=60)

    branding: Branding = Field(default_factory=Branding)
    background_id: Optional[str] = Field(default=None, description="B-roll/ambiente; None = fundo da marca")
    music_id: Optional[str] = Field(default=None, description="Trilha; None = trilha padrão suave")

    callback_url: Optional[str] = Field(default=None, description="Webhook chamado ao concluir")
    notify_telegram_chat_id: Optional[str] = None


class VideoResult(BaseModel):
    job_id: str
    status: JobStatus
    video_url: Optional[str] = None
    script: Optional[str] = None
    duration_s: Optional[float] = None
    cost_estimate_brl: Optional[float] = None
    error: Optional[str] = None
