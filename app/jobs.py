"""Jobs em memoria e o pipeline: extrair audio -> transcrever -> resumir. Limpa o temporario sempre."""

import logging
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

    def set_state(self, state: str) -> None:
        self.state = state
        self.history.append(state)

    def public(self) -> dict:
        return {
            "id": self.id,
            "state": self.state,
            "error": self.error,
            "markdown": self.markdown,
            "history": self.history,
        }


class JobStore:
    """Estado em memoria; um job por vez (CPU)."""

    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()
        self._busy = False

    def try_start(self) -> Job | None:
        with self._lock:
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
        return self._jobs.get(job_id)


def run_job(job: Job, store: JobStore, upload: Path, workdir: Path, deps: Deps) -> None:
    """Executa o pipeline. O diretorio temporario e removido em qualquer desfecho (RF-07)."""
    t0 = time.time()
    try:
        job.set_state(EXTRAINDO)
        check_duration(deps.probe_duration(upload))
        audio = workdir / "audio.wav"
        deps.extract_audio(upload, audio)

        job.set_state(TRANSCREVENDO)
        segments = deps.transcriber.transcribe(audio)
        if not segments:
            raise MediaError("nenhuma fala detectada na midia")

        job.set_state(RESUMINDO)
        job.markdown = render_markdown(deps.summarizer.summarize(segments))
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
