"""Estágio 1 — roteiro de ~30s (~75 palavras) a partir do tema.

Production: Gemini ou Claude (Solara AI).
Fallback:  template determinístico (sem rede, sem custo) — gera um roteiro
           decente no formato hook → conteúdo → CTA.
"""

from __future__ import annotations

import textwrap

from app.config import get_settings
from app.pipeline.base import PipelineContext, Stage, StageError

# ~75 palavras ≈ 30s de narração natural em pt-BR.
WORDS_PER_SECOND = 2.5

SYSTEM_PROMPT = textwrap.dedent(
    """
    Você é roteirista de vídeos curtos (Reels/TikTok) para pequenos negócios.
    Escreva um roteiro em pt-BR para a porta-voz da marca falar em até {dur}s
    (~{words} palavras). Estrutura obrigatória:
    - HOOK nos 2 primeiros segundos (frase que prende).
    - Conteúdo de valor, linguagem simples e calorosa.
    - CTA final claro.
    Sem emojis, sem marcações de cena, só a fala corrida. Tema: "{theme}".
    """
).strip()


class ScriptStage(Stage):
    name = "script"


class LLMScriptStage(ScriptStage):
    """Gera o roteiro via Gemini/Claude."""

    def run(self, ctx: PipelineContext) -> PipelineContext:
        req = ctx.request
        if req.script_override:
            ctx.script = req.theme.strip()
            return ctx

        s = get_settings()
        words = int(req.duration_s * WORDS_PER_SECOND)
        prompt = SYSTEM_PROMPT.format(dur=req.duration_s, words=words, theme=req.theme)

        try:
            if s.llm_provider == "claude":
                ctx.script = self._claude(prompt, s.anthropic_api_key)
            else:
                ctx.script = self._gemini(prompt, s.gemini_api_key)
        except Exception as e:  # noqa: BLE001 - degradar pro fallback é melhor que falhar o job
            raise StageError(self.name, f"LLM falhou: {e}") from e

        ctx.cost_brl += 0.05  # centavos por roteiro
        return ctx

    @staticmethod
    def _gemini(prompt: str, api_key: str) -> str:
        import google.generativeai as genai

        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-2.0-flash")
        resp = model.generate_content(prompt)
        return resp.text.strip()

    @staticmethod
    def _claude(prompt: str, api_key: str) -> str:
        import anthropic

        client = anthropic.Anthropic(api_key=api_key)
        msg = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=300,
            messages=[{"role": "user", "content": prompt}],
        )
        return msg.content[0].text.strip()


class TemplateScriptStage(ScriptStage):
    """Fallback sem rede: monta hook → conteúdo → CTA a partir do tema."""

    def run(self, ctx: PipelineContext) -> PipelineContext:
        req = ctx.request
        if req.script_override:
            ctx.script = req.theme.strip()
            return ctx

        theme = req.theme.strip().rstrip(".")
        cta = (req.branding.cta_text or "Chame a gente para saber mais.").strip()
        ctx.script = (
            f"Você sabia? {theme}. "
            f"Muita gente ainda tem dúvida sobre isso, e a verdade é simples: "
            f"quando você conta com quem entende, o resultado aparece e a sua "
            f"confiança também. É isso que a gente faz todos os dias por aqui. "
            f"{cta}"
        )
        return ctx


def get(backend: str) -> ScriptStage:
    return LLMScriptStage() if backend == "production" else TemplateScriptStage()
