# Plan: Resumo detalhado de vídeo por link ou arquivo (de spec.md 2026-12-04)

## Context
Spec e ADR 0001 aceitos (Gate 2, `205d235`). Dois incrementos no exercício. **Corte aceito:** o link (yt-dlp) fica para o incremento seguinte (fora deste plano); o incremento 1 entrega o **upload de arquivo** ponta a ponta. Repo só tem fundação (Makefile com TODO, CI com placeholder). Python 3.13, ffmpeg instalado, sem GPU.

## Files that change
Novos: `pyproject.toml` (deps + config ruff/pytest), `app/__init__.py`, `app/main.py`, `app/jobs.py`, `app/media.py`, `app/transcribe.py`, `app/summarize.py`, `app/static/index.html`, `tests/test_health.py`, `tests/test_jobs_api.py`, `tests/test_media.py`, `tests/test_summarize.py`, `tests/conftest.py`, `.env.example` (humano cria, hook bloqueia o agente), `README.md` (seção de uso).
Alterados: `Makefile` (alvos reais), `.github/workflows/ci.yml` (setup Python + ffmpeg + instalar deps), `CLAUDE.md` (comandos reais), `docs/STATE.md`.

## Order of work
0. **Walking skeleton** (PR: mesma branch, 1º commit do build)
   - `pyproject.toml`, venv `.venv` (ignorado), deps: fastapi, uvicorn, python-multipart, anthropic, faster-whisper, pytest, httpx, ruff.
   - `app/main.py` com `GET /health` -> `{"status":"ok"}` e `GET /` servindo `index.html` mínimo.
   - Makefile: `build` (instala deps e compila `python -m compileall app`), `test` (`pytest -m "not slow"`), `lint` (`ruff check .`), `run` (`uvicorn app.main:app --host 127.0.0.1`).
   - CI: `actions/setup-python@v5` 3.11, `apt-get install ffmpeg`, `make build/lint/test`. Teste: `tests/test_health.py` (primeiro teste, vermelho antes do endpoint).
   - Prova: `make build/test/lint` verdes localmente e CI verde no PR.
1. **Upload ponta a ponta** (RF-01 upload, 03–07; CA-01 parcial, CA-02 a CA-06) — teste primeiro:
   - `media.py`: `validate_upload` (extensão/tamanho <= 500 MB), `probe_duration` (ffprobe) e `extract_audio` (ffmpeg mono 16 kHz, args em lista); rejeita > 60 min.
   - `transcribe.py`: protocolo `Transcriber` + `FasterWhisperTranscriber` (modelo `WHISPER_MODEL`, padrão `base`, int8, CPU), retorna segmentos com tempo.
   - `summarize.py`: protocolo `Summarizer` + `AnthropicSummarizer` (`claude-sonnet-5-5`, esforço médio [Validar na doc do SDK], prompt de sistema fixo em PT-BR, transcrição como dado), monta Markdown com seções; omite "Decisões e ações" se vazio.
   - `jobs.py`: job em memória, estados (recebido, extraindo, transcrevendo, resumindo, pronto, erro), 1 job por vez, limpeza do diretório temporário em `finally` (RF-07).
   - `main.py`: `POST /jobs` (multipart), `GET /jobs/{id}`, `GET /jobs/{id}/download`; injeção de Transcriber/Summarizer via dependência (fakes nos testes).
   - `index.html`: formulário de upload + polling de status + exibição e botão de download do resumo.
   - Mapa de prova: CA-01 e CA-02 em `test_media.py`/`test_jobs_api.py`; CA-03 estados; CA-04 em `test_summarize.py`; CA-05 download; CA-06 diretório temporário removido.
   - Teste `slow` opt-in: áudio sintético curto (gerado pelo ffmpeg `sine`), Whisper `tiny`, ffmpeg real.
   - Demo manual (humano): mídia pública curta + `ANTHROPIC_API_KEY` real.

## Risks
- **Passo mais arriscado:** `faster-whisper` no Windows/Python 3.13 (wheels de `ctranslate2`/`onnxruntime`); validar já no skeleton com `pip install`. Plano B: Python 3.12 no venv ou modelo via `openai-whisper`.
- Primeiro run baixa ~150 MB do modelo; CI **não** baixa (testes usam fakes).
- Esforço médio: nome do parâmetro do SDK a confirmar na doc.
- Hooks dependem de `jq` no PATH; upload grande trava a máquina em CPU; texto vai à Anthropic (privacidade).
- O que pode quebrar: Makefile em Windows exige Git Bash (`make` instalado?) — verificar no skeleton; senão, instalar `make` (winget) ou rodar os comandos equivalentes e documentar.

## Alternatives considered
- Link + upload juntos no incremento 1: descartado por prazo (corte aceito).
- Fila Celery/Redis: descartado; `BackgroundTasks` + 1 job por vez basta no exercício.
- Streaming de resultado (SSE): descartado; polling é mais simples.
- Chunking do transcript: descartado; 60 min cabem em uma chamada.

## Proof
Incremento 0: `make build`, `make test`, `make lint` verdes (saída literal colada) e CI verde. Incremento 1: todos os CA-01..CA-06 por testes automatizados (fakes), saída literal do `make test` e `make lint`; verifier em contexto novo; demo manual do upload.

## Rollback
`git revert` do commit/PR de cada incremento; não há migração nem estado persistente, nem produção.

## Out of scope
Link do YouTube/yt-dlp (incremento seguinte), tradução, links do Teams autenticados, diarização, login, banco, histórico, deploy público, evals formais.
