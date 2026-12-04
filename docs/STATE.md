# Estado do projeto

Atualizado em: 2026-12-04 por: agente (Claude)

## Fase atual
Fase 4-5 (build), incremento 0 (walking skeleton) em andamento; Bloco 2: Luiz no teclado — intent 0001-resumo-video. Modo exercício. Branch feat/0001-resumo-video.

## Gates aceitos
| Gate | Artefato | Data | Quem aceitou | SHA |
|---|---|---|---|---|
| 3 | plan.md (2 incrementos) | 2026-12-04 | Filermo (aceite explícito no chat) | 97b5965 |
| 2 | spec.md + ADR 0001 | 2026-12-04 | Luiz (PO) | 205d235 |
| 1 | Fundação (bootstrap, hooks, CI, STATE) | 2026-12-04 | Filermo | 2b3add4 |
| 0 | intent/0001-resumo-video/intent.md (v2) | 2026-12-04 | Luiz (PO), aceite relatado no chat por Filermo | ffcea9a |

## Papéis
- Pessoa 1 = Filermo; Pessoa 2 = Luiz.
- Bloco 1 (Fases 0–3): Filermo engenheiro; Luiz PO (Gates 0 e 2); Filermo aceita o plano (Gate 3).
- Bloco 2 (Fases 4–7): Luiz engenheiro de build; Filermo code owner, release manager e dono do serviço.

## Premissas e respostas
- 2026-12-04: briefing → próprio (resumo de vídeo por link/arquivo), não os do exercício.
- 2026-12-04: stack → Python + pytest + ruff; GitHub (repo privado FilermoEduardo/video-summarizer, main inicial com README).
- 2026-12-04: interface → web; STT → Whisper local; LLM → Anthropic claude-sonnet-5-5 esforço médio; limite 60 min.
- 2026-12-04: aprovação prévia Arquitetura/SI Positivo → não aplicada (exercício sem produção). Premissa.
- 2026-12-04: ajustes menores do intent a tratar na spec: saída é exibida na página + download .md (linha 8); métrica de tempo renegociada p/ CPU (linha 11).
- 2026-12-04: Gate 2 aceito sem ressalvas: corte (link/yt-dlp fica p/ incremento seguinte), upload 500 MB, Whisper base. ADR 0001 aceito.
- 2026-12-04: framework web FastAPI (Filermo); ADR 0001 proposto.
- 2026-12-04: repo público (decisão do Filermo) — nunca commitar segredos nem mídia/transcrição reais.
- 2026-12-04: ferramentas instaladas via winget: ffmpeg, yt-dlp, gh, jq.

## Perguntas pendentes
- Corte do link/yt-dlp para o incremento seguinte, limite de upload (500 MB) e Whisper base: Open questions da spec.

## Ações pendentes do humano
- Filermo: definir ANTHROPIC_API_KEY como variável de ambiente do usuário (pendente; necessária no incremento 1).
- Proteção de branch em main: FEITA em 2026-12-04 (PR obrigatório, sem bypass, sem force push/deleção), verificada via gh. Repo tornado PÚBLICO para habilitar (plano free). Checks obrigatórios: marcar após o 1º run do CI.
- gh autenticado: feito.

## Bloqueios
- Nenhum.

## Próximos passos
1. Incremento 0 (skeleton): pyproject, /health, Makefile real, CI.
2. Incremento 1: upload ponta a ponta (CA-01..CA-06).
