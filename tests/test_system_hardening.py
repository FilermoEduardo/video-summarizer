"""Endurecimento do backend: TTL de jobs, logs por etapa, duracao do audio, erros do probe."""

import logging
import subprocess
from pathlib import Path

import pytest

from app import media
from app.jobs import ERRO, PRONTO, Job, JobStore
from tests.conftest import Probe


def _upload(client, name="aula.wav", data=b"RIFFxxxx"):
    return client.post("/jobs", files={"file": (name, data, "application/octet-stream")})


# (a) TTL -------------------------------------------------------------------


def test_store_remove_jobs_terminais_expirados():
    store = JobStore(ttl_seconds=10)
    job = store.try_start()
    job.set_state(PRONTO)
    store.finish()
    job.finished_at -= 100
    assert store.get(job.id) is None


def test_store_nao_remove_job_em_andamento_nem_recente():
    store = JobStore(ttl_seconds=10)
    job = store.try_start()
    job.created_at -= 1000  # antigo, mas ainda em andamento
    assert store.get(job.id) is job
    job.set_state(ERRO)
    assert store.get(job.id) is job  # terminou agora: dentro do TTL


def test_store_purga_ao_criar_novo_job():
    store = JobStore(ttl_seconds=10)
    old = store.try_start()
    old.set_state(PRONTO)
    store.finish()
    old.finished_at -= 100
    new = store.try_start()
    assert new is not None
    assert old.id not in store._jobs


def test_ttl_le_variavel_de_ambiente(monkeypatch):
    monkeypatch.setenv("JOB_TTL_SECONDS", "42")
    assert JobStore().ttl_seconds == 42
    monkeypatch.setenv("JOB_TTL_SECONDS", "lixo")
    assert JobStore().ttl_seconds == 3600


def test_job_expirado_retorna_404_na_api(make_client):
    client = make_client()
    job_id = _upload(client).json()["id"]
    assert client.get(f"/jobs/{job_id}").status_code == 200
    store = client.app.state.store
    store._jobs[job_id].finished_at -= 10_000
    assert client.get(f"/jobs/{job_id}").status_code == 404
    assert client.get(f"/jobs/{job_id}/download").status_code == 404


def test_job_dataclass_tem_finished_at():
    assert Job(id="x").finished_at is None


# (b) logs ------------------------------------------------------------------


def test_logs_por_etapa_sem_dados_sensiveis(make_client, caplog):
    caplog.set_level(logging.INFO, logger="video_summarizer")
    client = make_client()
    _upload(client, name="segredo-do-cliente.wav", data=b"x" * 1234)
    text = " ".join(r.getMessage() for r in caplog.records)
    for etapa in ("extracao", "transcricao", "resumo"):
        assert etapa in text
    assert "upload_bytes=1234" in text
    assert "segredo-do-cliente" not in text
    assert "ola mundo" not in text  # transcricao
    assert "Reuniao de teste" not in text  # resumo


# (c) duracao do audio extraido ---------------------------------------------


def test_audio_extraido_longo_e_rejeitado(make_client):
    class ProbeMentiroso:
        """Container diz 60 s; o audio extraido tem 61 min."""

        def __call__(self, path: Path) -> float:
            return 61 * 60 if path.name == "audio.wav" else 60.0

    client = make_client(probe_duration=ProbeMentiroso())
    job = client.get(f"/jobs/{_upload(client).json()['id']}").json()
    assert job["state"] == ERRO
    assert "60 min" in job["error"]
    assert "transcrevendo" not in job["history"]


def test_checagem_inicial_continua(make_client):
    client = make_client(probe_duration=Probe(61 * 60))
    job = client.get(f"/jobs/{_upload(client).json()['id']}").json()
    assert job["state"] == ERRO


# (e) mensagens do probe ----------------------------------------------------


def test_probe_sem_ffprobe(monkeypatch, tmp_path):
    def boom(*a, **k):
        raise FileNotFoundError(str(tmp_path / "ffprobe"))

    monkeypatch.setattr(media.subprocess, "run", boom)
    with pytest.raises(media.MediaError) as ei:
        media.probe_duration(tmp_path / "x.wav")
    assert "ffprobe nao encontrado" in str(ei.value)
    assert str(tmp_path) not in str(ei.value)


def test_upload_chunked_sem_content_length_acima_do_limite(make_client, monkeypatch):
    # (d) corpo sem Content-Length e contado por chunks e abortado com 413
    import app.main as m

    monkeypatch.setattr(m, "MAX_UPLOAD_BYTES", 1024)
    monkeypatch.setattr(m, "CHUNK", 1024)
    client = make_client()

    def gen():
        for _ in range(8):
            yield b"x" * 1024

    r = client.post(
        "/jobs",
        content=gen(),
        headers={"content-type": "multipart/form-data; boundary=b"},
    )
    assert r.status_code == 413


def test_probe_arquivo_invalido(monkeypatch, tmp_path):
    def boom(*a, **k):
        raise subprocess.CalledProcessError(1, "ffprobe", stderr=str(tmp_path))

    monkeypatch.setattr(media.subprocess, "run", boom)
    with pytest.raises(media.MediaError) as ei:
        media.probe_duration(tmp_path / "x.wav")
    assert "arquivo de midia invalido" in str(ei.value)
    assert "ffprobe" not in str(ei.value)
    assert str(tmp_path) not in str(ei.value)
