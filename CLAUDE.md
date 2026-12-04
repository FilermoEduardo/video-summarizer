# video-summarizer

Aplicação web que recebe um link público (YouTube etc.) ou um arquivo de vídeo/áudio, transcreve com Whisper local e gera um resumo detalhado em PT-BR (Claude Sonnet 5.5).
Exercício da esteira SDLC AI-native. Chave só em `ANTHROPIC_API_KEY` (nunca em arquivo).

## Fluxo
- Este repo segue a esteira SDLC AI-native (skill esteira-sdlc-ai-native). Estado atual em docs/STATE.md.
- Intenção, spec e plano de cada mudança ficam em intent/<id>-<slug>/.

## Commands
- Setup (1x): python -m venv .venv  (o Makefile usa .venv se existir)
- Build: make build   (pip install -e ".[dev]" + compileall)
- Test: make test     (pytest, sem os testes `slow`)
- Lint: make lint     (ruff)
- Run: make run       (uvicorn em 127.0.0.1:8000)
- Windows: `make` vem do winget (ezwinports.make); rode em Git Bash.

## Conventions
- Python 3.11+ (máquina: 3.13), pytest, ruff. Framework web e modelo Whisper: ver ADR da spec.
- Dependências externas de sistema: ffmpeg, yt-dlp.
- Nunca commitar segredos. Nunca push direto em main.
- Nunca editar teste para fazê-lo passar.

## Architecture
- app/main.py (rotas FastAPI, create_app), jobs.py (pipeline + estado em memória), media.py (ffprobe/ffmpeg, limites), transcribe.py (faster-whisper), summarize.py (Anthropic claude-sonnet-5-5), static/index.html.
- STT e LLM entram por injeção (Deps); testes usam fakes em tests/conftest.py. Teste real: `pytest -m slow` (precisa de ffmpeg).
- Nunca editar: .venv/, .env (só o humano).

## Things Claude gets wrong
- <adicionar após o segundo erro>

## Verifying your work
- Rode build, test e lint antes de reportar qualquer tarefa como concluída e cole a saída.
- Se um teste falhar, corrija o código, não o teste.
