"""Estágio 4 — composição final em 1080x1920 (9:16) com FFmpeg.

Monta: fundo (B-roll/ambiente ou cor da marca) → avatar sobreposto → legenda
queimada (SRT) → voz + música suave mixadas → CTA final. Sai um MP4 pronto pra
postar em Reels/TikTok/Status.

É o único estágio sempre local (FFmpeg) — não depende de GPU.
"""

from __future__ import annotations

import subprocess
import textwrap
from pathlib import Path

from app.config import get_settings
from app.pipeline.base import PipelineContext, Stage, StageError

OUT_W, OUT_H = 1080, 1920
AVATAR_TARGET_W = 1080  # avatar ocupa a largura toda, centralizado verticalmente


def _ts(seconds: float) -> str:
    """segundos -> 'HH:MM:SS,mmm' para SRT."""
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _write_srt(script: str, duration: float, path: Path) -> None:
    """Divide o roteiro em blocos curtos distribuídos linearmente na duração.

    Timing aproximado (proporcional ao nº de palavras de cada bloco). Suficiente
    para legenda de Reels; lip-sync real (MuseTalk) não depende disto.
    """
    chunks = textwrap.wrap(script, width=42) or [script]
    total_words = sum(len(c.split()) for c in chunks) or 1
    lines, cursor = [], 0.0
    for i, chunk in enumerate(chunks, start=1):
        share = len(chunk.split()) / total_words
        start, end = cursor, min(duration, cursor + share * duration)
        cursor = end
        lines.append(f"{i}\n{_ts(start)} --> {_ts(end)}\n{chunk}\n")
    path.write_text("\n".join(lines), encoding="utf-8")


def _srt_filter_path(path: Path) -> str:
    """Escapa o caminho do SRT para o filtro subtitles (Windows é chato com isto)."""
    p = str(path.resolve()).replace("\\", "/")
    p = p.replace(":", "\\:")  # escapa o ':' do drive C\:
    return p


class ComposeStage(Stage):
    name = "compose"

    def run(self, ctx: PipelineContext) -> PipelineContext:
        s = get_settings()
        if not ctx.avatar_clip_path or not ctx.audio_path:
            raise StageError(self.name, "avatar ou áudio ausente")

        dur = ctx.audio_duration_s or 30.0
        srt = ctx.work_dir / "captions.srt"
        _write_srt(ctx.script or "", dur, srt)

        out = ctx.work_dir / "final.mp4"
        accent = ctx.request.branding.accent_color.lstrip("#")
        primary = ctx.request.branding.primary_color.lstrip("#")

        # --- entradas ---
        inputs: list[str] = []
        # 0: fundo
        bg = self._background(ctx)
        if bg:
            inputs += ["-i", str(bg)]
        else:
            inputs += ["-f", "lavfi", "-i",
                       f"color=c=0x{primary}:s={OUT_W}x{OUT_H}:r=25:d={dur:.2f}"]
        # 1: avatar
        inputs += ["-i", str(ctx.avatar_clip_path)]
        # 2: voz
        inputs += ["-i", str(ctx.audio_path)]
        # 3: música (opcional)
        music = self._music(ctx)
        if music:
            inputs += ["-stream_loop", "-1", "-i", str(music)]

        # --- filtros de vídeo ---
        sub_style = (
            f"FontName=DejaVu Sans,FontSize=14,PrimaryColour=&H00FFFFFF,"
            f"OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=0,"
            f"Alignment=2,MarginV=120"
        )
        vfilters = [
            f"[0:v]scale={OUT_W}:{OUT_H}:force_original_aspect_ratio=increase,"
            f"crop={OUT_W}:{OUT_H},setsar=1[bg]",
            f"[1:v]scale={AVATAR_TARGET_W}:-1[av]",
            f"[bg][av]overlay=(W-w)/2:(H-h)/2[comp]",
            f"[comp]subtitles='{_srt_filter_path(srt)}':force_style='{sub_style}'[vout]",
        ]

        # --- filtros de áudio ---
        if music:
            afilters = (
                "[3:a]volume=0.12[bgm];"
                "[2:a][bgm]amix=inputs=2:duration=first:dropout_transition=2[aout]"
            )
            amap = "[aout]"
        else:
            afilters = ""
            amap = "2:a"

        filter_complex = ";".join(vfilters) + ((";" + afilters) if afilters else "")

        cmd = [
            "ffmpeg", "-y", *inputs,
            "-filter_complex", filter_complex,
            "-map", "[vout]", "-map", amap,
            "-t", f"{dur:.2f}",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium", "-crf", "20",
            "-c:a", "aac", "-b:a", "128k",
            "-movflags", "+faststart",
            str(out),
        ]
        try:
            subprocess.run(cmd, capture_output=True, text=True, check=True)
        except subprocess.CalledProcessError as e:
            raise StageError(self.name, f"ffmpeg compose falhou: {e.stderr[-800:]}") from e
        except FileNotFoundError as e:
            raise StageError(self.name, "FFmpeg não encontrado no PATH") from e

        ctx.final_video_path = out
        ctx.meta["accent"] = accent
        return ctx

    def _background(self, ctx: PipelineContext) -> Path | None:
        if not ctx.request.background_id:
            return None
        s = get_settings()
        for ext in (".mp4", ".mov", ".png", ".jpg"):
            p = s.assets_dir / "backgrounds" / f"{ctx.request.background_id}{ext}"
            if p.exists():
                return p
        return None

    def _music(self, ctx: PipelineContext) -> Path | None:
        s = get_settings()
        name = ctx.request.music_id or "default"
        p = s.assets_dir / "music" / f"{name}.mp3"
        return p if p.exists() else None


def get() -> ComposeStage:
    return ComposeStage()
