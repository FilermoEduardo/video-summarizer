# Intent: Investigar e reduzir a alta da taxa de erro de execução dos jobs
Author: agente (triagem automática, Fase 7). Status: draft. Dono do serviço para triagem: Filermo.

> **Atenção: os dados são SIMULADOS** (exercício). Fonte: `ops/metricas-simuladas.csv`, regras em `ops/bands.yaml`, saída literal do detector em `ops/detector-saida.txt`. Nenhum job real gerou estes números.

## Problem
A métrica `taxa_erro_execucao_pct` (percentual de jobs de resumo que terminam em estado `erro`) saiu da linha de base de **2,007% (desvio 0,141)** para **3,4%** em 2026-11-07. O detector determinístico (Western Electric, sem modelo) marcou **tier 3** (1 ponto além de 3σ, z=+9,86; violações de tier 2 desde 2026-11-03). Ação da faixa: **propose** (PR ou runbook pré-aprovado).

## Proposed outcome
Entender o que mudou a partir de 2026-11-03 e levar a taxa de volta à faixa da linha de base (até ~2,15%, 1σ), com a causa registrada em `docs/lessons/`.

## Success metric
`taxa_erro_execucao_pct` volta a ≤ 2,15% por 7 dias seguidos após a correção; causa-raiz documentada.

## Out of scope
Redesenho do pipeline; troca de provedor de STT ou LLM; novas funcionalidades (o link via yt-dlp tem intent próprio).

## Affected users and systems
Quem envia mídia ao video-summarizer; `app/jobs.py` (estados e mensagens de erro), `app/media.py` (ffprobe/ffmpeg), `app/transcribe.py` (Whisper local), `app/summarize.py` (API Anthropic).

## Constraints
- Diagnóstico em modo leitura (tier 2) antes de qualquer proposta de mudança; correção só por PR com gate humano.
- Sem dados pessoais em logs; sem transcrição nem nome de arquivo nos relatórios.
- Repositório público: nenhuma evidência real versionada.

## Open questions
Não há causa assumida. Hipóteses a investigar, sem nenhuma confirmada:
1. O aumento coincide com um tipo de erro específico (duração acima de 60 min, formato inválido, falha da API de resumo, resposta fora do formato JSON)? O log por etapa permite separar?
2. Mudou o perfil das mídias enviadas (mais arquivos longos, sem trilha de áudio, formatos novos)?
3. Houve mudança de versão das dependências (faster-whisper, anthropic, ffmpeg) ou do modelo no período?
4. Há limite de taxa ou indisponibilidade da API de resumo no período (erros transitórios sem retry)?
5. A métrica conta rejeições legítimas do usuário (duração, formato) como erro de execução? Talvez deva separar erro do sistema de erro de entrada.
