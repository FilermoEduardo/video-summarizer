import shutil
import tempfile
from pathlib import Path
from typing import Annotated

from fastapi import BackgroundTasks, FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse

from app.jobs import Deps, JobStore, run_job
from app.media import MAX_UPLOAD_BYTES, MediaError, extract_audio, probe_duration, safe_extension
from app.summarize import AnthropicSummarizer
from app.transcribe import FasterWhisperTranscriber

__all__ = ["Deps", "app", "create_app"]

STATIC_DIR = Path(__file__).parent / "static"
CHUNK = 1024 * 1024


class _TooLarge(Exception):
    pass


class BodyLimitMiddleware:
    """Limita o corpo da requisicao (ASGI puro, sem dependencias).

    1) Content-Length declarado acima do limite (+1 MB de envelope multipart): 413 imediato.
    2) Sem Content-Length (chunked): conta os bytes recebidos e aborta com 413 ao passar do
       limite, antes de o parser multipart acumular o corpo inteiro em disco/memoria.
    """

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        limit = MAX_UPLOAD_BYTES + CHUNK
        headers = dict(scope.get("headers") or [])
        declared = headers.get(b"content-length", b"").decode("latin-1")
        response = JSONResponse({"detail": "arquivo acima de 500 MB"}, status_code=413)
        if declared.isdigit() and int(declared) > limit:
            await response(scope, receive, send)
            return

        received = 0
        exceeded = False

        async def counting_receive():
            nonlocal received, exceeded
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    exceeded = True
                    raise _TooLarge
            return message

        async def guarded_send(message):
            # O parser multipart do Starlette converte a excecao em 400; trocamos por 413.
            if exceeded:
                return
            await send(message)

        try:
            await self.app(scope, counting_receive, guarded_send)
        except _TooLarge:
            pass
        if exceeded:
            await response(scope, receive, send)


def default_deps() -> Deps:
    return Deps(
        transcriber=FasterWhisperTranscriber(),
        summarizer=AnthropicSummarizer(),
        probe_duration=probe_duration,
        extract_audio=extract_audio,
    )


def create_app(deps: Deps | None = None) -> FastAPI:
    app = FastAPI(title="video-summarizer")
    store = JobStore()
    app.state.deps = deps or default_deps()

    app.add_middleware(BodyLimitMiddleware)
    app.state.store = store

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/")
    def home() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.post("/jobs")
    async def create_job(background: BackgroundTasks, file: Annotated[UploadFile, File()]):
        try:
            ext = safe_extension(file.filename or "")
        except MediaError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        workdir = Path(tempfile.mkdtemp(prefix="vs_"))
        upload = workdir / f"input{ext}"  # nome do usuario nunca vira caminho
        job = None
        try:
            size = 0
            with upload.open("wb") as out:
                while chunk := await file.read(CHUNK):
                    size += len(chunk)
                    if size > MAX_UPLOAD_BYTES:
                        raise HTTPException(status_code=413, detail="arquivo acima de 500 MB")
                    out.write(chunk)
            # so reserva o "um job por vez" depois do upload completo (upload lento nao trava)
            job = store.try_start()
            if job is None:
                raise HTTPException(status_code=429, detail="ja existe um job em andamento")
        except BaseException:
            shutil.rmtree(workdir, ignore_errors=True)
            if job is not None:
                store.finish()
            raise

        background.add_task(run_job, job, store, upload, workdir, app.state.deps)
        return JSONResponse({"id": job.id})

    @app.get("/jobs/{job_id}")
    def job_status(job_id: str):
        job = store.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="job nao encontrado")
        return job.public()

    @app.get("/jobs/{job_id}/download")
    def job_download(job_id: str):
        job = store.get(job_id)
        if job is None or job.markdown is None:
            raise HTTPException(status_code=404, detail="resumo nao disponivel")
        return PlainTextResponse(
            job.markdown,
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="resumo-{job.id[:8]}.md"'},
        )

    return app


app = create_app()
