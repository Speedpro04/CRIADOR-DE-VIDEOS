# Solara Video — Engine de Vídeo Axos Hub

Serviço **compartilhado** de geração de vídeos curtos (Reels/TikTok/Status) com
**avatar falante** ("garota propaganda"), 100% sobre stack open-source — sem
mensalidade em dólar. Nasce como microsserviço próprio do ecossistema Axos Hub e
é consumido por **todos os produtos** (OPUS arquitetos, Solara Auto, Solara
Estética…) e oferecido como **upsell** para os clientes deles.

> Você manda o tema → a engine devolve um MP4 9:16 pronto pra postar.

---

## Por que existe

Ferramentas prontas (HeyGen, Synthesia, Runway, Dreamina) cobram mensalidade em
dólar **por produto/por cliente** — não escala no nosso modelo. Nós já temos 80%
da infra (FFmpeg, Celery/Redis, Supabase, FastAPI, deploy EasyPanel). Falta só a
**peça do avatar falante**, que é open-source. Construindo internamente:

- Custo marginal por vídeo: **~R$ 0,30–1,00** (só GPU sob demanda) vs. ~US$ 1,20+ no HeyGen.
- **Nossos avatares**, nossa marca, sem depender de terceiros.
- Vira **feature/serviço** vendável dentro de cada produto Axos.

---

## Pipeline (4 estágios)

```
  tema + avatar + branding
            │
   ┌────────▼────────┐  1. SCRIPT   roteiro de ~30s (~75 palavras)
   │  script stage   │  Gemini/Claude  → fallback: template
   └────────┬────────┘
   ┌────────▼────────┐  2. TTS      voz clonada da avatar
   │   tts stage     │  OmniVoice (GPU) → fallback: gTTS
   └────────┬────────┘
   ┌────────▼────────┐  3. LIPSYNC  lábios sincronizados
   │  lipsync stage  │  MuseTalk (GPU) → fallback: avatar parado (Ken Burns)
   └────────┬────────┘
   ┌────────▼────────┐  4. COMPOSE  montagem final (FFmpeg)
   │  compose stage  │  avatar + B-roll + legenda + música + logo/CTA
   └────────┬────────┘
            ▼
   MP4 1080x1920 → Supabase Storage → notifica via Telegram
```

### Estratégia de adapters (o ponto-chave)

Cada estágio tem uma **interface** (`app/pipeline/base.py`) com:

- um **adapter de produção** (modelo GPU: OmniVoice, MuseTalk) — roda no Modal/RunPod;
- um **fallback** que **já funciona sem GPU** e produz um MP4 real.

Isso permite rodar o pipeline **end-to-end hoje** (modo degradado: avatar parado +
voz + legenda + música) e **ligar a GPU depois** sem tocar no resto do código. A
escolha é por variável de ambiente (`TTS_BACKEND`, `LIPSYNC_BACKEND`).

---

## Reality-check de custo (honesto)

O software é grátis; **GPU não**. MuseTalk/OmniVoice precisam de GPU e o
Modal/RunPod cobram por segundo de GPU ligada, incluindo *cold start* (carregar o
modelo na VRAM). Estimativa realista por vídeo de 30s:

| Item | Custo |
|---|---|
| Roteiro (Gemini/Claude) | centavos |
| OmniVoice (TTS, GPU) | incluído no tempo de GPU |
| MuseTalk (lip-sync, GPU) | dominante |
| FFmpeg + Storage | ~grátis |
| **Total realista** | **~R$ 0,30–1,00** |

Imbatível vs. HeyGen, mas **não é zero**. Para volume alto, manter GPU "quente"
(warm pool no Modal) reduz cold start ao custo de GPU ociosa — trade-off a calibrar.

---

## Stack

| Camada | Tecnologia |
|---|---|
| API | FastAPI |
| Fila | Celery + Redis |
| Roteiro | Gemini / Claude (Solara AI) |
| Voz | OmniVoice (open-source, voz clonada) · fallback gTTS |
| Lip-sync | MuseTalk (open-source, ByteDance) · fallback estático |
| Composição | FFmpeg |
| GPU | Modal.com (serverless) ou RunPod — sob demanda |
| Storage | Supabase Storage |
| Entrega | Telegram Bot / Evolution API |

---

## Como rodar (modo degradado, sem GPU)

```bash
cd video-engine
python -m venv .venv && .venv\Scripts\activate     # Windows
pip install -r requirements.txt
copy .env.example .env                              # edite os valores

# pré-requisito de sistema: FFmpeg no PATH
#   winget install Gyan.FFmpeg     (Windows)

# sobe Redis (Docker) e o worker + API
docker run -d -p 6379:6379 redis:7-alpine
celery -A app.worker.celery_app worker --loglevel=info --pool=solo   # solo: Windows
uvicorn app.main:app --reload
```

Dispara um job:

```bash
curl -X POST http://localhost:8000/v1/videos -H "Content-Type: application/json" -d "{
  \"tenant_id\": \"clinica-bella\",
  \"product\": \"solara-estetica\",
  \"avatar_id\": \"ana\",
  \"theme\": \"Você sabia? Limpeza de pele profunda remove cravos sem machucar.\",
  \"platform\": \"reels\"
}"
```

---

## Como cada produto consome

Qualquer produto Axos chama `POST /v1/videos` com seu `tenant_id`, `product` e o
tema. O resultado (URL do MP4) volta no webhook/notificação. Ex.: Solara Estética
expõe "kit de conteúdo mensal" — a clínica manda o tema, esta engine entrega 4
vídeos prontos.

## Status

- [x] Arquitetura + interfaces de adapter
- [x] Pipeline end-to-end com fallbacks (roda sem GPU)
- [x] Estágio FFmpeg (composição 9:16, legenda, música, logo/CTA)
- [ ] Adapter OmniVoice no Modal
- [ ] Adapter MuseTalk no Modal
- [ ] Auth multi-tenant + cobrança
- [ ] Painel de avatares por tenant
