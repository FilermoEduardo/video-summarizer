# Intent: Resumo detalhado de vídeo por link ou arquivo
Author: Filermo (Pessoa 1). Status: draft v2 (ajustes da rodada 1; aguarda Gate 0 — PO: Luiz).

## Problem
Entender o conteúdo de um vídeo (YouTube, reunião gravada do Teams etc.) exige assistir ao vídeo inteiro ou transcrever e resumir à mão. Quem precisa do conteúdo (participantes ausentes, quem consome material longo) perde tempo e perde decisões/ações.

## Proposed outcome
Uma **aplicação web com interface** que recebe **um link público** (ex.: YouTube) **ou um arquivo de vídeo/áudio local** (ex.: reunião do Teams baixada pelo usuário), transcreve a fala com speech-to-text e gera um **resumo detalhado em PT-BR**, em Markdown (terminal e arquivo): tema, resumo executivo, tópicos com marcação de tempo e, quando for reunião, decisões e ações. Tradução para outros idiomas fica para depois (opção futura).

## Success metric
Para uma gravação de exemplo de ~30 min, gerar o resumo completo (todas as seções preenchidas) em até 2 min após a transcrição, sem intervenção manual; verificado por teste automatizado com STT e LLM simulados (mock) e uma execução manual real de demonstração.

## Out of scope
- Autenticação no Teams/SharePoint/OneDrive (links privados): o usuário baixa a gravação e passa o arquivo.
- Tradução do resumo (próxima intent).
- Contas de usuário, login, banco de dados, histórico persistente, deploy público.
- Identificação de falantes (diarização).
- Garantia de uso de vídeos protegidos por DRM.

## Affected users and systems
- Usuários: quem resume vídeos/reuniões (no exercício: a dupla).
- Sistemas: provedor de speech-to-text (Whisper); provedor de LLM para resumir; `yt-dlp` e `ffmpeg` para obter e extrair áudio; GitHub (repo + Actions).

## Constraints
- **Privacidade (R12):** reuniões contêm fala de pessoas = dado pessoal/sensível. No exercício usar apenas mídia pública ou sintética; nenhum áudio real de reunião corporativa enviado a serviço externo sem decisão sobre base legal, retenção e provedor aprovado.
- **Segredos (R5):** chaves de API só por variável de ambiente, nunca em arquivos/commits.
- **STT (decidido):** Whisper **local** (`faster-whisper`), sem enviar áudio a terceiros. A máquina não tem GPU detectada: transcrição em CPU é lenta, então o modelo será pequeno (tiny/base/small, a decidir) e o critério de tempo da métrica será ajustado na spec.
- **LLM (decidido):** API da Anthropic, Claude Sonnet 5.5 (`claude-sonnet-5-5`), esforço médio. Chave **apenas** em `ANTHROPIC_API_KEY` (R5). Atenção: o **texto** da transcrição vai à Anthropic; mídia pública/sintética no exercício.
- **Limite:** mídia de até **60 minutos**; acima disso, rejeitar com mensagem clara.
- **Ferramentas:** `ffmpeg` e `yt-dlp` instalados via winget em 2026-12-04 (podem exigir reabrir o shell para entrar no PATH).
- **Conformidade de uso:** baixar vídeo do YouTube via `yt-dlp` pode violar termos do serviço; registrar como risco.
- Stack: Python 3.11+, `pytest`, `ruff`; framework web leve a definir na spec (ADR); GitHub Actions. Produção não existe; só "dev".
- Prazo: ciclo de ~60 min — risco alto de estourar pela STT; cortes serão oferecidos, não aplicados sozinhos.

## Open questions
1. Framework web (FastAPI vs Flask) e tamanho do modelo Whisper em CPU: decidir na spec (ADR).
2. Quem configura a `ANTHROPIC_API_KEY` na máquina (ação humana, R5)? Sugestão: Filermo, como variável de ambiente do usuário.
3. Tempo-alvo realista: em CPU, 60 min de áudio pode levar vários minutos; a métrica de sucesso será renegociada na spec.

## Decisões da rodada 1 (2026-12-04)
Interface web (upload de arquivo + campo de link); Whisper local; LLM Anthropic Sonnet 5.5 esforço médio; limite 60 min; ffmpeg e yt-dlp instalados.
