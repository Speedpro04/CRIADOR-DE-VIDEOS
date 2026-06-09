"""Roda o pipeline SINCRONAMENTE, sem Celery/Redis — para testar em dev.

Uso:
    python run_local.py "Seu tema aqui"
    python run_local.py "Roteiro pronto..." --script

Requer FFmpeg no PATH. Com TTS_BACKEND=fallback (gTTS) precisa de internet.
Gera o MP4 em _work/<job_id>/final.mp4 e imprime o caminho.
"""

from __future__ import annotations

import sys
import uuid

from app.pipeline.orchestrator import run_pipeline
from app.schemas import VideoRequest


def main() -> None:
    args = [a for a in sys.argv[1:] if a != "--script"]
    script_override = "--script" in sys.argv
    theme = args[0] if args else "Cuidar da pele é cuidar da sua autoestima"

    req = VideoRequest(
        tenant_id="demo",
        product="solara-estetica",
        avatar_id="ana",
        theme=theme,
        script_override=script_override,
    )
    job_id = uuid.uuid4().hex[:12]
    print(f"== job {job_id} ==")
    ctx = run_pipeline(job_id, req)
    print("\nROTEIRO:\n", ctx.script)
    print(f"\nDuração: {ctx.audio_duration_s:.1f}s | custo est.: R${ctx.cost_brl:.2f}")
    print("VÍDEO:", ctx.final_video_path.resolve())


if __name__ == "__main__":
    main()
