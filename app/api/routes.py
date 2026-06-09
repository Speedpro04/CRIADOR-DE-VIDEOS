"""Rotas HTTP da engine de vídeo."""

from __future__ import annotations

from celery.result import AsyncResult
from fastapi import APIRouter, HTTPException

from app.schemas import JobStatus, VideoRequest, VideoResult
from app.worker import celery_app, generate_video

router = APIRouter(prefix="/v1", tags=["videos"])


@router.post("/videos", response_model=VideoResult, status_code=202)
def create_video(req: VideoRequest) -> VideoResult:
    """Enfileira a geração de um vídeo. Retorna job_id para acompanhar."""
    task = generate_video.delay(req.model_dump(mode="json"))
    return VideoResult(job_id=task.id, status=JobStatus.queued)


@router.get("/videos/{job_id}", response_model=VideoResult)
def get_video(job_id: str) -> VideoResult:
    """Consulta o estado/resultado de um job."""
    res = AsyncResult(job_id, app=celery_app)
    if res.state == "PENDING":
        return VideoResult(job_id=job_id, status=JobStatus.queued)
    if res.state == "STARTED":
        return VideoResult(job_id=job_id, status=JobStatus.running)
    if res.state == "SUCCESS":
        return VideoResult.model_validate(res.result)
    if res.state == "FAILURE":
        return VideoResult(job_id=job_id, status=JobStatus.failed, error=str(res.info))
    raise HTTPException(status_code=404, detail=f"estado desconhecido: {res.state}")
