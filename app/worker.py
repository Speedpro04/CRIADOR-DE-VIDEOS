"""Celery worker — executa o pipeline de geração de vídeo de forma assíncrona."""

from __future__ import annotations

import logging

from celery import Celery

from app.config import get_settings
from app.notify import notify_callback, notify_telegram
from app.pipeline.base import StageError
from app.pipeline.orchestrator import run_pipeline
from app.schemas import JobStatus, VideoRequest, VideoResult
from app.storage import upload_video

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("solara_video.worker")

settings = get_settings()
celery_app = Celery("solara_video", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.update(task_track_started=True, result_expires=86400)


@celery_app.task(name="generate_video", bind=True)
def generate_video(self, payload: dict) -> dict:
    """Task principal: roda o pipeline e entrega o resultado."""
    request = VideoRequest.model_validate(payload)
    job_id = self.request.id

    try:
        ctx = run_pipeline(job_id, request)
        video_url = upload_video(request.tenant_id, job_id, ctx.final_video_path)
        result = VideoResult(
            job_id=job_id,
            status=JobStatus.done,
            video_url=video_url,
            script=ctx.script,
            duration_s=ctx.audio_duration_s,
            cost_estimate_brl=round(ctx.cost_brl, 2),
        )
    except StageError as e:
        logger.exception("job=%s falhou no estágio %s", job_id, e.stage)
        result = VideoResult(job_id=job_id, status=JobStatus.failed, error=str(e))
    except Exception as e:  # noqa: BLE001
        logger.exception("job=%s falhou", job_id)
        result = VideoResult(job_id=job_id, status=JobStatus.failed, error=str(e))

    if request.callback_url:
        notify_callback(request.callback_url, result)
    if request.notify_telegram_chat_id:
        notify_telegram(request.notify_telegram_chat_id, result)

    return result.model_dump(mode="json")
