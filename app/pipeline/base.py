"""Interfaces dos estágios do pipeline e o contexto que flui entre eles.

Cada estágio tem (no mínimo) dois adapters: um de PRODUÇÃO (modelo GPU) e um
FALLBACK que roda sem GPU. A seleção é feita por env (ver `app/config.py` e os
módulos em `app/pipeline/stages/`). Todos os adapters de um mesmo estágio
implementam a mesma interface, então trocar um pelo outro não toca no resto.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from app.schemas import VideoRequest


@dataclass
class PipelineContext:
    """Estado mutável que atravessa os estágios do pipeline."""

    job_id: str
    request: VideoRequest
    work_dir: Path  # diretório isolado deste job

    # preenchidos ao longo do pipeline
    script: Optional[str] = None          # roteiro final (texto)
    audio_path: Optional[Path] = None     # voz gerada (wav/mp3)
    audio_duration_s: Optional[float] = None
    avatar_clip_path: Optional[Path] = None  # clip do avatar (com ou sem lip-sync)
    final_video_path: Optional[Path] = None  # MP4 final 9:16

    # custo acumulado estimado (BRL), preenchido por estágios que usam GPU/LLM
    cost_brl: float = 0.0
    meta: dict = field(default_factory=dict)


class Stage(ABC):
    """Um estágio do pipeline. Recebe e devolve o mesmo contexto, mutado."""

    name: str = "stage"

    @abstractmethod
    def run(self, ctx: PipelineContext) -> PipelineContext:  # pragma: no cover - interface
        ...


class StageError(RuntimeError):
    """Erro de um estágio; carrega o nome do estágio que falhou."""

    def __init__(self, stage: str, message: str):
        self.stage = stage
        super().__init__(f"[{stage}] {message}")
