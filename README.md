# video-summarizer

Resumo detalhado em PT-BR de vídeo ou áudio enviado pelo usuário. O áudio é transcrito **localmente** (faster-whisper) e só o **texto** vai ao Claude Sonnet 5.5 para resumir. Exercício da esteira SDLC AI-native.

Ainda **não** aceita link (YouTube/yt-dlp): é o incremento seguinte.

## Como rodar

Requisitos: Python 3.11+, `ffmpeg` no PATH, `make` (Git Bash no Windows) e uma chave da Anthropic.

```bash
python -m venv .venv
make build
# defina ANTHROPIC_API_KEY no ambiente (ou num .env local, que o git ignora)
make run          # http://127.0.0.1:8000
```

Variável opcional: `WHISPER_MODEL` (padrão `base`; `tiny` é mais rápido, `small` mais preciso). Na primeira execução o modelo é baixado.

## Testes

```bash
make test         # testes rápidos com STT e LLM falsos
make lint
python -m pytest -m slow   # teste real com ffmpeg
```

## Limites

Até 60 min e 500 MB; formatos mp4, mkv, webm, mp3, wav, m4a; um job por vez; estado em memória (reiniciar o servidor perde os jobs). Repositório público: nunca versione mídia ou transcrições reais.

Artefatos da esteira em `intent/0001-resumo-video/` e `docs/`.
