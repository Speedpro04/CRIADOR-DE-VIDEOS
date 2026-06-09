"""Orquestra os estágios do pipeline para um job."""

from __future__ import annotations

import logging

from app.config import get_settings
from app.pipeline.base import PipelineContext, StageError
from app.pipeline.stages import build_stages
from app.schemas import VideoRequest

logger = logging.getLogger("solara_video.pipeline")


def run_pipeline(job_id: str, request: VideoRequest) -> PipelineContext:
    """Executa todos os estágios em sequência e devolve o contexto final."""
    s = get_settings()
    work_dir = s.work_dir / job_id
    work_dir.mkdir(parents=True, exist_ok=True)

    ctx = PipelineContext(job_id=job_id, request=request, work_dir=work_dir)
    stages = build_stages()

    for stage in stages:
        logger.info("job=%s estágio=%s iniciando", job_id, stage.name)
        try:
            ctx = stage.run(ctx)
        except StageError:
            raise
        except Exception as e:  # noqa: BLE001
            raise StageError(stage.name, str(e)) from e
        logger.info("job=%s estágio=%s ok (custo acum.=R$%.2f)", job_id, stage.name, ctx.cost_brl)

    return ctx
