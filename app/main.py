"""Entrypoint FastAPI da Solara Video."""

from __future__ import annotations

from fastapi import FastAPI

from app import __version__
from app.api.routes import router
from app.config import get_settings

app = FastAPI(
    title="Solara Video — Axos Hub",
    version=__version__,
    description="Engine compartilhada de geração de vídeos com avatar falante.",
)
app.include_router(router)


@app.get("/health")
def health() -> dict:
    s = get_settings()
    return {
        "status": "ok",
        "version": __version__,
        "backends": {
            "script": s.script_backend,
            "tts": s.tts_backend,
            "lipsync": s.lipsync_backend,
        },
    }
