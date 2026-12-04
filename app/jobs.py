"""Jobs em memoria e o pipeline: extrair audio -> transcrever -> resumir. Limpa o temporario sempre."""

import logging
import os
import shutil
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from app.media import MediaError, check_duration
from app.summarize import Summarizer, SummaryError, render_markdown
from app.transcribe import Transcriber

log = logging.getLogger("video_summarizer")

RECEBIDO, EXTRAINDO, TRANSCREVENDO, RESUMINDO, PRONTO, ERRO = (
    "recebido",
    "extraindo",
    "transcrevendo",
    "resumindo",
    "pronto",
    "erro",
)

DEFAULT_TTL_S = 3600  # 1 hora


@dataclass
class Deps:
    transcriber: Transcriber
    summarizer: Summarizer
    probe_duration: Callable[[Path], float]
    extract_audio: Callable[[Path, Path], None]


@dataclass
class Job:
    id: str
    state: str = RECEBIDO
    error: str | None = None
    markdown: str | None = None
    history: list[str] = field(default_factory=lambda: [RECEBIDO])
    created_at: float = field(default_factory=time.time)
    finished_at: float | None = None

    def set_state(self, state: str) -> None:
        self.state = state
        self.history.append(state)
        if state in (PRONTO, ERRO):
            self.finished_at = time.time()

    def public(self) -> dict:
        return {
            "id": self.id,
            "state": self.state,
            "error": self.error,
            "markdown": self.markdown,
            "history": self.history,
        }


def _ttl_from_env() -> float:
    try:
        ttl = float(os.environ.get("JOB_TTL_SECONDS", DEFAULT_TTL_S))
    except ValueError:
        return DEFAULT_TTL_S
    return ttl if ttl > 0 else DEFAULT_TTL_S


class JobStore:
    """Estado em memoria; um job por vez (CPU). Jobs concluidos/erro expiram apos o TTL."""

    def __init__(self, ttl_seconds: float | None = None) -> None:
        self.ttl_seconds = _ttl_from_env() if ttl_seconds is None else ttl_seconds
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()
        self._busy = False

    def _purge(self) -> None:
        """Remove jobs terminais mais antigos que o TTL. Chamar com o lock preso."""
        now = time.time()
        expired = [
            jid
            for jid, j in self._jobs.items()
            if j.finished_at is not None and now - j.finished_at > self.ttl_seconds
        ]
        for jid in expired:
            del self._jobs[jid]

    def try_start(self) -> Job | None:
        with self._lock:
            self._purge()
            if self._busy:
                return None
            self._busy = True
            job = Job(id=uuid.uuid4().hex)
            self._jobs[job.id] = job
            return job

    def finish(self) -> None:
        with self._lock:
            self._busy = False

    def get(self, job_id: str) -> Job | None:
        with self._lock:
            self._purge()
            return self._jobs.get(job_id)


def run_job(job: Job, store: JobStore, upload: Path, workdir: Path, deps: Deps) -> None:
    """Executa o pipeline. O diretorio temporario e removido em qualquer desfecho (RF-07).

    Logs: apenas ids, estados, tamanhos e duracoes; nunca nome de arquivo, URL ou conteudo.
    """
    t0 = time.time()
    try:
        try:
            upload_bytes = upload.stat().st_size
        except OSError:
            upload_bytes = -1
        log.info("job %s upload_bytes=%d", job.id, upload_bytes)

        job.set_state(EXTRAINDO)
        t = time.time()
        check_duration(deps.probe_duration(upload))
        audio = workdir / "audio.wav"
        deps.extract_audio(upload, audio)
        # O container pode declarar duracao menor que a do audio real: medir de novo.
        check_duration(deps.probe_duration(audio))
        log.info("job %s etapa=extracao duracao=%.1fs", job.id, time.time() - t)

        job.set_state(TRANSCREVENDO)
        t = time.time()
        segments = deps.transcriber.transcribe(audio)
        log.info("job %s etapa=transcricao duracao=%.1fs", job.id, time.time() - t)
        if not segments:
            raise MediaError("nenhuma fala detectada na midia")

        job.set_state(RESUMINDO)
        t = time.time()
        job.markdown = render_markdown(deps.summarizer.summarize(segments))
        log.info("job %s etapa=resumo duracao=%.1fs", job.id, time.time() - t)
        job.set_state(PRONTO)
    except (MediaError, SummaryError) as exc:
        job.error = str(exc)
        job.set_state(ERRO)
    except Exception as exc:  # noqa: BLE001 - mensagem generica; nunca vazar detalhes
        log.error("job %s falhou: %s", job.id, type(exc).__name__)
        job.error = "erro inesperado ao processar a midia"
        job.set_state(ERRO)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
        store.finish()
        log.info("job %s estado=%s duracao=%.1fs", job.id, job.state, time.time() - t0)
