# Spec: Resumo detalhado de vídeo por link ou arquivo (de intent.md 2026-12-04)

## Resumo
App web FastAPI: o usuário informa um link público ou envia um arquivo de vídeo/áudio (até 60 min); o app transcreve com Whisper local e o Claude Sonnet 5.5 gera um resumo detalhado em PT-BR (Markdown), exibido na página e disponível para download.

## Requisitos funcionais
- RF-01: Página com campo de link **ou** upload de arquivo (mp4, mkv, webm, mp3, wav, m4a), com botão "Resumir".
- RF-02: Link público (https) é baixado como áudio via yt-dlp; arquivo enviado tem o áudio extraído via ffmpeg.
- RF-03: Mídia com mais de 60 min é rejeitada com mensagem clara, antes de transcrever.
- RF-04: O processamento é assíncrono: a página mostra o estado (baixando, transcrevendo, resumindo, pronto, erro).
- RF-05: O resumo em PT-BR tem seções: Tema, Resumo executivo, Tópicos com marcação de tempo, Decisões e ações (omitida se não houver).
- RF-06: O resultado pode ser baixado como `.md`.
- RF-07: Arquivos temporários (mídia, áudio) são apagados ao fim do job, com sucesso ou erro.

## Requisitos não funcionais
- Segurança: aceitar só `https://`; bloquear hosts locais/privados (SSRF); limite de upload (ver Open questions); `subprocess` sem shell; nome de arquivo do usuário nunca usado como caminho.
- Privacidade e dados: áudio nunca sai da máquina; só o texto vai à Anthropic. Logs sem transcrição, sem URL com token e sem chave. Sem persistência após o job. Repo público: nenhuma mídia/transcrição real versionada.
- Desempenho: informativo, não bloqueante — 60 min de áudio em CPU com modelo `base` em até ~20 min (a confirmar medindo no incremento 1).
- Custo: 1 chamada ao LLM por job (60 min ≈ 15k tokens de entrada cabem em uma chamada); sem chunking.

## Critérios de aceite
- CA-01 (RF-01/02): upload de um `.wav` sintético curto cria um job e retorna id; link inválido (http, localhost) retorna 400.
- CA-02 (RF-03): mídia fake de 61 min é rejeitada com erro "duração acima de 60 min".
- CA-03 (RF-04): o status passa por baixando → transcrevendo → resumindo → pronto (com fakes).
- CA-04 (RF-05): com LLM fake, o Markdown final contém as 3 seções obrigatórias; sem decisões, a quarta é omitida.
- CA-05 (RF-06): `GET /jobs/{id}/download` devolve `.md` com o resumo.
- CA-06 (RF-07): após o job (ok ou erro) o diretório temporário não existe mais.

## Casos de borda
Arquivo sem trilha de áudio; áudio mudo; vídeo sem fala; link privado/removido; yt-dlp indisponível; falha ou timeout da API Anthropic; chave ausente (erro claro, sem stacktrace com segredo); upload enorme; idioma não-português (resumo continua em PT-BR).

## Arquitetura
`app/main.py` (rotas: `GET /`, `POST /jobs`, `GET /jobs/{id}`, `GET /jobs/{id}/download`) · `app/media.py` (yt-dlp, ffmpeg, duração) · `app/transcribe.py` (interface + faster-whisper) · `app/summarize.py` (interface + Anthropic) · `app/jobs.py` (jobs em memória + tarefa de fundo) · `app/static/index.html`. STT e LLM são injetados, para teste com fakes.

## Stack proposta
Python 3.11+, FastAPI, uvicorn, faster-whisper, anthropic, pytest, ruff. Ver ADR 0001.

## Modelo de dados
Job em memória: id, estado, erro, markdown, criado_em. Sem banco. Mídia e transcrição: temporárias, apagadas ao fim.

## Ameaças e mitigações
SSRF por link (só https, bloquear IPs privados/localhost); injeção de comando (sem shell, args em lista); prompt injection no conteúdo falado (a transcrição vai ao LLM como dado, com instrução de sistema separada; o LLM não tem ferramentas); DoS por arquivos grandes (limite de tamanho e 60 min; 1 job por vez); vazamento de chave (só env; hook e .gitignore).

## Observabilidade
Logs estruturados por job (id, estado, durações por etapa, tamanho), sem conteúdo. Sem métricas externas no exercício.

## Estratégia de testes
Unitários com fakes (STT/LLM/media): CA-01 a CA-06. Um teste de integração real marcado `slow`, **opt-in**, com áudio sintético curto, `ffmpeg` real e Whisper `tiny`. Lint com ruff. Sem evals formais (resumo validado por checagem de estrutura; qualidade avaliada manualmente na demo).

## Deploy e rollback
Só dev: `make run` (uvicorn em 127.0.0.1). Produção não existe. Rollback = `git revert` do PR.

## Riscos
yt-dlp pode violar termos de serviço do YouTube e quebra com mudanças do site; transcrição lenta em CPU; primeiro run baixa o modelo; texto de reuniões reais vai a terceiro.

## Áreas de preocupação
1. **Privacidade (R12):** reunião real = dado pessoal; recomendo demo só com vídeo público/sintético. Alternativa: LLM aprovado pela organização (fora do exercício).
2. **Prazo:** web + STT + LLM + yt-dlp em ~15 min de build é inviável. Recomendo **corte**: incremento 1 só com upload de arquivo; link (yt-dlp) vira o incremento seguinte. Alternativa: manter ambos e estourar o tempo.
3. **Métrica:** a de "2 min" do intent não vale em CPU; proponho a de desempenho acima (informativa).
4. **Esforço médio do Sonnet 5.5:** nome do parâmetro a validar na doc do SDK.

## Open questions
1. Aceita o corte da preocupação 2 (link no incremento seguinte)?
2. Limite de tamanho de upload: sugiro 500 MB.
3. Confirma Whisper `base` int8 como padrão?
