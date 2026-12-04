# Intent: Resumo detalhado de vídeo por link ou arquivo
Author: Filermo (Pessoa 1). Status: draft (aguarda Gate 0 — PO: Luiz).

## Problem
Entender o conteúdo de um vídeo (YouTube, reunião gravada do Teams etc.) exige assistir ao vídeo inteiro ou transcrever e resumir à mão. Quem precisa do conteúdo (participantes ausentes, quem consome material longo) perde tempo e perde decisões/ações.

## Proposed outcome
Uma aplicação (CLI no exercício) que recebe **um link público** (ex.: YouTube) **ou um arquivo de vídeo/áudio local** (ex.: reunião do Teams baixada pelo usuário), transcreve a fala com speech-to-text e gera um **resumo detalhado em PT-BR**, em Markdown (terminal e arquivo): tema, resumo executivo, tópicos com marcação de tempo e, quando for reunião, decisões e ações. Tradução para outros idiomas fica para depois (opção futura).

## Success metric
Para uma gravação de exemplo de ~30 min, gerar o resumo completo (todas as seções preenchidas) em até 2 min após a transcrição, sem intervenção manual; verificado por teste automatizado com STT e LLM simulados (mock) e uma execução manual real de demonstração.

## Out of scope
- Autenticação no Teams/SharePoint/OneDrive (links privados): o usuário baixa a gravação e passa o arquivo.
- Tradução do resumo (próxima intent).
- Interface web, contas de usuário, banco de dados, histórico.
- Identificação de falantes (diarização).
- Garantia de uso de vídeos protegidos por DRM.

## Affected users and systems
- Usuários: quem resume vídeos/reuniões (no exercício: a dupla).
- Sistemas: provedor de speech-to-text (Whisper); provedor de LLM para resumir; `yt-dlp` e `ffmpeg` para obter e extrair áudio; GitHub (repo + Actions).

## Constraints
- **Privacidade (R12):** reuniões contêm fala de pessoas = dado pessoal/sensível. No exercício usar apenas mídia pública ou sintética; nenhum áudio real de reunião corporativa enviado a serviço externo sem decisão sobre base legal, retenção e provedor aprovado.
- **Segredos (R5):** chaves de API só por variável de ambiente, nunca em arquivos/commits.
- **STT:** Whisper em modo gratuito — candidatos: `faster-whisper`/`openai-whisper` rodando **local** (grátis, sem enviar áudio, mas lento/pesado sem GPU) ou API com camada gratuita (ex.: Groq; limites de uso). A API oficial da OpenAI é paga. A decidir na spec (ADR).
- **Conformidade de uso:** baixar vídeo do YouTube via `yt-dlp` pode violar termos do serviço; registrar como risco.
- Stack: Python 3.11+, `pytest`, `ruff`; GitHub Actions. Produção não existe; só "dev".
- Prazo: ciclo de ~60 min — risco alto de estourar pela STT; cortes serão oferecidos, não aplicados sozinhos.

## Open questions
1. Interface do "upload": no exercício, CLI com caminho de arquivo (`resumir <link|arquivo>`) é suficiente, ou o PO quer uma interface web de upload desde já?
2. Provedor de LLM para o resumo e quem fornece a chave (ex.: Anthropic, OpenAI, Groq)? Usar a mesma camada gratuita do STT?
3. Whisper local ou API gratuita (Groq)? Depende de a máquina ter GPU/CPU e de aceitar enviar o áudio a terceiro.
4. Limite de duração/tamanho de arquivo aceito?
5. `ffmpeg` e `yt-dlp` estão instalados na máquina (ou instalamos no walking skeleton)?
