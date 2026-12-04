# ADR 0001: FastAPI + faster-whisper (CPU) + Anthropic Sonnet 5.5

- Status: proposta
- Data: 2026-12-04
- Decidido por: Filermo (FastAPI, Whisper local, Sonnet 5.5); modelo Whisper e demais detalhes: proposta do agente, a confirmar no Gate 2

## Contexto
Aplicação web que transcreve mídia de até 60 min e resume em PT-BR. Máquina sem GPU detectada. Repo público; áudio não deve sair da máquina.

## Decisão
- **Web:** FastAPI (+ uvicorn), página HTML simples servida pelo próprio app, processamento em tarefa de segundo plano com consulta de status.
- **STT:** `faster-whisper` local, modelo `base`, `int8` em CPU, idioma auto-detectado. Modelo configurável por variável de ambiente (`WHISPER_MODEL`).
- **LLM:** SDK `anthropic`, modelo `claude-sonnet-5-5`, esforço médio **[Validar o nome do parâmetro na doc da versão do SDK]**. Chave só em `ANTHROPIC_API_KEY`.
- **Mídia:** `yt-dlp` (links) e `ffmpeg` (extrair áudio mono 16 kHz), chamados por subprocesso com lista de argumentos (sem shell).
- **Testes:** `pytest`; STT e LLM atrás de interfaces, com fakes nos testes; `ruff` para lint.

## Alternativas consideradas
- Flask: mais simples, mas sem tipagem/validação nativas nem tarefas em segundo plano; descartado por escolha do humano.
- Whisper via API (OpenAI/Groq): áudio sai da máquina; descartado por escolha do humano.
- Modelo `small`: mais preciso, ~3x mais lento em CPU; fica como opção via `WHISPER_MODEL`.

## Consequências
- Primeira execução baixa o modelo Whisper (~150 MB) da internet.
- Em CPU a transcrição de 60 min deve levar vários minutos; daí o processamento assíncrono.
- Estado de jobs em memória: reiniciar o servidor perde jobs (aceito no exercício).
- Transcrição (texto) é enviada à Anthropic; áudio nunca.
