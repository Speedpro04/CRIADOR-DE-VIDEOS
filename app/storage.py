"""Upload do vídeo final para o Supabase Storage.

Fallback: se o Supabase não estiver configurado, devolve um caminho local
(file://) — útil para rodar tudo em dev sem credenciais.
"""

from __future__ import annotations

import logging
from pathlib import Path

from app.config import get_settings

logger = logging.getLogger("solara_video.storage")


def upload_video(tenant_id: str, job_id: str, path: Path) -> str:
    """Sobe o MP4 e retorna a URL pública (ou file:// em dev)."""
    s = get_settings()
    if not (s.supabase_url and s.supabase_service_key):
        logger.warning("Supabase não configurado — retornando caminho local")
        return path.resolve().as_uri()

    from supabase import create_client

    client = create_client(s.supabase_url, s.supabase_service_key)
    key = f"{tenant_id}/{job_id}.mp4"
    with open(path, "rb") as f:
        client.storage.from_(s.supabase_bucket).upload(
            key, f, {"content-type": "video/mp4", "upsert": "true"}
        )
    return client.storage.from_(s.supabase_bucket).get_public_url(key)
