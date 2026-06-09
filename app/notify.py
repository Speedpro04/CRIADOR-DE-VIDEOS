"""Entrega/notificação do vídeo pronto: webhook do produto e/ou Telegram."""

from __future__ import annotations

import logging

import httpx

from app.config import get_settings
from app.schemas import VideoResult

logger = logging.getLogger("solara_video.notify")


def notify_callback(callback_url: str, result: VideoResult) -> None:
    try:
        httpx.post(callback_url, json=result.model_dump(mode="json"), timeout=30)
    except Exception as e:  # noqa: BLE001 - notificação não deve derrubar o job
        logger.warning("callback falhou: %s", e)


def notify_telegram(chat_id: str, result: VideoResult) -> None:
    s = get_settings()
    if not s.telegram_bot_token:
        logger.warning("TELEGRAM_BOT_TOKEN ausente — pulando notificação")
        return
    text = (
        f"🎬 Vídeo pronto!\n{result.video_url}"
        if result.status == "done"
        else f"⚠️ Falha ao gerar vídeo: {result.error}"
    )
    try:
        httpx.post(
            f"https://api.telegram.org/bot{s.telegram_bot_token}/sendMessage",
            json={"chat_id": chat_id, "text": text},
            timeout=30,
        )
    except Exception as e:  # noqa: BLE001
        logger.warning("telegram falhou: %s", e)
