"""Estágios do pipeline e a fábrica que escolhe production vs fallback."""

from __future__ import annotations

from app.config import get_settings
from app.pipeline.base import Stage
from app.pipeline.stages import compose, lipsync, script, tts


def build_stages() -> list[Stage]:
    """Monta a sequência de estágios conforme os backends configurados."""
    s = get_settings()
    return [
        script.get(s.script_backend),
        tts.get(s.tts_backend),
        lipsync.get(s.lipsync_backend),
        compose.get(),  # composição final é sempre FFmpeg
    ]
