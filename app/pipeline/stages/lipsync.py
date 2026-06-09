"""Estágio 3 — clip do avatar sincronizado com a voz.

Production: MuseTalk (open-source, ByteDance) num endpoint GPU. Recebe a face do
           avatar + o áudio e devolve um vídeo com os lábios sincronizados.
Fallback:  sem GPU — gera um clip a partir da imagem parada do avatar com um leve
           movimento Ken Burns (zoom/pan), na duração do áudio. Não há lip-sync,
           mas o pipeline produz um MP4 real para validar tudo o resto.

Se o avatar não tiver imagem cadastrada, o fallback cria um placeholder com a
cor da marca para que o pipeline nunca trave.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import httpx

from app.config import get_settings
from app.pipeline.base import PipelineContext, Stage, StageError

# resolução do quadro do avatar antes da composição final
AVATAR_W, AVATAR_H = 1080, 1080


class LipsyncStage(Stage):
    name = "lipsync"

    def _avatar_image(self, ctx: PipelineContext) -> Path | None:
        s = get_settings()
        for ext in (".png", ".jpg", ".jpeg"):
            p = s.assets_dir / "avatars" / f"{ctx.request.avatar_id}{ext}"
            if p.exists():
                return p
        return None


class MuseTalkStage(LipsyncStage):
    """Chama o endpoint MuseTalk na GPU."""

    def run(self, ctx: PipelineContext) -> PipelineContext:
        s = get_settings()
        if not s.musetalk_endpoint:
            raise StageError(self.name, "MUSETALK_ENDPOINT não configurado")
        if not ctx.audio_path:
            raise StageError(self.name, "áudio ausente")

        out = ctx.work_dir / "avatar.mp4"
        try:
            with open(ctx.audio_path, "rb") as audio_f:
                resp = httpx.post(
                    s.musetalk_endpoint,
                    headers={"Authorization": f"Bearer {s.gpu_api_key}"},
                    data={"avatar_id": ctx.request.avatar_id},
                    files={"audio": audio_f},
                    timeout=600,
                )
            resp.raise_for_status()
            out.write_bytes(resp.content)
        except Exception as e:  # noqa: BLE001
            raise StageError(self.name, f"MuseTalk falhou: {e}") from e

        ctx.avatar_clip_path = out
        ctx.cost_brl += 0.60  # parcela dominante de GPU (lip-sync)
        return ctx


class StaticAvatarStage(LipsyncStage):
    """Fallback sem GPU: imagem parada + Ken Burns na duração do áudio."""

    def run(self, ctx: PipelineContext) -> PipelineContext:
        if not ctx.audio_duration_s:
            raise StageError(self.name, "duração do áudio desconhecida")

        dur = ctx.audio_duration_s
        out = ctx.work_dir / "avatar.mp4"
        img = self._avatar_image(ctx)

        if img is not None:
            inp = ["-loop", "1", "-i", str(img)]
            # zoompan: leve zoom-in ao longo do clip
            vf = (
                f"scale={AVATAR_W*2}:-1,"
                f"zoompan=z='min(zoom+0.0005,1.15)':d={int(dur*25)}:"
                f"s={AVATAR_W}x{AVATAR_H}:fps=25,format=yuv420p"
            )
        else:
            color = ctx.request.branding.primary_color.lstrip("#")
            inp = ["-f", "lavfi", "-i", f"color=c=0x{color}:s={AVATAR_W}x{AVATAR_H}:r=25"]
            vf = "format=yuv420p"

        cmd = [
            "ffmpeg", "-y", *inp,
            "-t", f"{dur:.2f}", "-vf", vf, "-an", str(out),
        ]
        try:
            subprocess.run(cmd, capture_output=True, text=True, check=True)
        except subprocess.CalledProcessError as e:
            raise StageError(self.name, f"ffmpeg avatar falhou: {e.stderr[-500:]}") from e
        except FileNotFoundError as e:
            raise StageError(self.name, "FFmpeg não encontrado no PATH") from e

        ctx.avatar_clip_path = out
        return ctx


def get(backend: str) -> LipsyncStage:
    return MuseTalkStage() if backend == "production" else StaticAvatarStage()
