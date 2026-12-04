import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import Deps, create_app
from app.summarize import SummaryParts
from app.transcribe import Segment


class FakeTranscriber:
    def transcribe(self, audio_path: Path) -> list[Segment]:
        return [Segment(0.0, 5.0, "ola mundo"), Segment(5.0, 10.0, "vamos decidir o prazo")]


class FakeSummarizer:
    def __init__(self, decisions: list[str] | None = None):
        self.decisions = decisions or []

    def summarize(self, segments: list[Segment]) -> SummaryParts:
        return SummaryParts(
            tema="Reuniao de teste",
            resumo_executivo="Resumo executivo de teste.",
            topicos=[("00:00", "Abertura"), ("00:05", "Prazo")],
            decisoes=self.decisions,
        )


class Probe:
    """Duracao falsa controlavel; registra os caminhos e se o workdir existia."""

    def __init__(self, seconds: float = 60.0):
        self.seconds = seconds
        self.last_dir: Path | None = None

    def __call__(self, path: Path) -> float:
        self.last_dir = path.parent
        return self.seconds


def fake_extract(src: Path, dst: Path) -> None:
    dst.write_bytes(b"audio")


@pytest.fixture
def probe() -> Probe:
    return Probe()


@pytest.fixture
def make_client(probe):
    def _make(summarizer=None, **overrides) -> TestClient:
        deps = Deps(
            transcriber=FakeTranscriber(),
            summarizer=summarizer or FakeSummarizer(["Fechar o prazo ate sexta"]),
            probe_duration=probe,
            extract_audio=fake_extract,
        )
        for k, v in overrides.items():
            setattr(deps, k, v)
        return TestClient(create_app(deps))

    return _make


@pytest.fixture
def tmp_root(tmp_path, monkeypatch) -> Path:
    """Redireciona tempfile.mkdtemp para um diretorio controlado do teste."""
    import tempfile

    root = tmp_path / "tmproot"
    root.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(root))
    return root


def get_store(client: TestClient):
    """Recupera o JobStore (fechado em create_app) pelo closure da rota de status."""
    from app.jobs import JobStore

    for route in client.app.routes:
        if getattr(route, "path", "") == "/jobs/{job_id}":
            for cell in route.endpoint.__closure__ or ():
                if isinstance(cell.cell_contents, JobStore):
                    return cell.cell_contents
    raise AssertionError("JobStore nao encontrado")


@pytest.fixture(autouse=True)
def _no_real_key(monkeypatch):
    # Garante que nenhum teste usa uma chave real por engano.
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert "ANTHROPIC_API_KEY" not in os.environ
