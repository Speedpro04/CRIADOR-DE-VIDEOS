"""Estágio 2 — voz a partir do roteiro.

Production: OmniVoice (open-source, voz clonada da avatar) num endpoint GPU.
Fallback:  gTTS (Google TTS, grátis, exige internet) — voz genérica, serve para
           validar o pipeline end-to-end sem GPU.
"""

from __future__ import annotations

import wave
from pathlib import Path

import httpx

from app.config import get_settings
from app.pipeline.base import PipelineContext, Stage, StageError


def _probe_duration_s(path: Path) -> float:
    """Duração de um arquivo de áudio. Usa wave p/ wav; senão estima por ffprobe."""
    if path.suffix.lower() == ".wav":
        with wave.open(str(path), "rb") as w:
            return w.getnframes() / float(w.getframerate())
    # mp3/outros: ffprobe
    import subprocess

    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(out.stdout.strip())


class TTSStage(Stage):
    name = "tts"


class OmniVoiceStage(TTSStage):
    """Chama o endpoint OmniVoice na GPU (Modal/RunPod)."""

    def run(self, ctx: PipelineContext) -> PipelineContext:
        s = get_settings()
        if not s.omnivoice_endpoint:
            raise StageError(self.name, "OMNIVOICE_ENDPOINT não configurado")

        out = ctx.work_dir / "voice.wav"
        try:
            resp = httpx.post(
                s.omnivoice_endpoint,
                headers={"Authorization": f"Bearer {s.gpu_api_key}"},
                json={
                    "text": ctx.script,
                    "voice_ref": ctx.request.avatar_id,  # ref de voz do avatar
                    "language": ctx.request.language,
                },
                timeout=300,
            )
            resp.raise_for_status()
            out.write_bytes(resp.content)
        except Exception as e:  # noqa: BLE001
            raise StageError(self.name, f"OmniVoice falhou: {e}") from e

        ctx.audio_path = out
        ctx.audio_duration_s = _probe_duration_s(out)
        ctx.cost_brl += 0.15  # parcela de GPU atribuída ao TTS
        return ctx


class GTTSStage(TTSStage):
    """Fallback sem GPU: gTTS → mp3."""

    def run(self, ctx: PipelineContext) -> PipelineContext:
        from gtts import gTTS

        if not ctx.script:
            raise StageError(self.name, "roteiro vazio")

        out = ctx.work_dir / "voice.mp3"
        lang = ctx.request.language.split("-")[0]  # "pt-BR" -> "pt"
        try:
            gTTS(text=ctx.script, lang=lang).save(str(out))
        except Exception as e:  # noqa: BLE001
            raise StageError(self.name, f"gTTS falhou (precisa de internet): {e}") from e

        ctx.audio_path = out
        ctx.audio_duration_s = _probe_duration_s(out)
        return ctx


def get(backend: str) -> TTSStage:
    return OmniVoiceStage() if backend == "production" else GTTSStage()
