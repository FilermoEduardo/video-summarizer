import logging
import threading
from pathlib import Path

import pytest

from app.summarize import SummaryError
from app.transcribe import Segment
from tests.conftest import FakeSummarizer, Probe, get_store

SECRET = "sk-ant-FAKE-123456"


def _upload(client, name="reuniao.wav", data=b"fake-bytes"):
    return client.post("/jobs", files={"file": (name, data, "application/octet-stream")})


def _job(client, resp):
    return client.get(f"/jobs/{resp.json()['id']}").json()


# --- CA-04: ordem e conteudo das secoes -------------------------------------------------


def test_secoes_em_ordem_e_topicos_com_conteudo(make_client):
    client = make_client()
    md = _job(client, _upload(client))["markdown"]
    secoes = ("## Tema", "## Resumo executivo", "## Tópicos", "## Decisões e ações")
    posicoes = [md.index(s) for s in secoes]
    assert posicoes == sorted(posicoes)
    assert "Reuniao de teste" in md
    assert "Resumo executivo de teste." in md
    assert "- **[00:00]** Abertura" in md
    assert "- **[00:05]** Prazo" in md
    assert md.index("Abertura") < md.index("Prazo")
    assert "- Fechar o prazo ate sexta" in md.split("## Decisões e ações")[1]


def test_sem_decisoes_mantem_tres_secoes_em_ordem(make_client):
    client = make_client(summarizer=FakeSummarizer([]))
    md = _job(client, _upload(client))["markdown"]
    posicoes = [md.index(s) for s in ("## Tema", "## Resumo executivo", "## Tópicos")]
    assert posicoes == sorted(posicoes)
    assert md.count("## ") == 3


# --- Path traversal / arquivo salvo -------------------------------------------------------


@pytest.mark.parametrize(
    ("nome", "ext"),
    [("../../evil.wav", ".wav"), ("..\\..\\evil.MP4", ".mp4"), ("/etc/passwd.mp3", ".mp3")],
)
def test_arquivo_salvo_como_input_e_nada_fora_do_temp(make_client, tmp_root, nome, ext):
    recebidos: list[Path] = []

    def probe(path: Path) -> float:
        recebidos.append(path)
        assert path.exists()
        return 10.0

    client = make_client(probe_duration=probe)
    assert _upload(client, name=nome).status_code == 200
    assert len(recebidos) >= 1
    p = recebidos[0]  # 1a chamada = arquivo enviado (as seguintes medem o audio extraido)
    assert p.name == f"input{ext}"
    assert p.parent.parent == tmp_root
    assert all(r.parent == p.parent for r in recebidos)
    assert "evil" not in str(p)
    assert "passwd" not in str(p)
    # nada escrito fora do diretorio temporario (e o proprio workdir foi limpo)
    assert list(tmp_root.iterdir()) == []
    assert not (tmp_root.parent / "evil.wav").exists()
    assert not (tmp_root.parent.parent / "evil.wav").exists()


# --- Download -------------------------------------------------------------------------------


def test_download_content_type_markdown(make_client):
    client = make_client()
    job_id = _upload(client).json()["id"]
    r = client.get(f"/jobs/{job_id}/download")
    assert r.headers["content-type"].startswith("text/markdown")
    assert f"resumo-{job_id[:8]}.md" in r.headers["content-disposition"]


def test_download_404_para_job_em_andamento(make_client):
    client = make_client()
    job = get_store(client).try_start()
    assert job is not None
    assert client.get(f"/jobs/{job.id}").status_code == 200
    assert client.get(f"/jobs/{job.id}/download").status_code == 404


def test_download_404_para_job_com_erro(make_client):
    client = make_client(probe_duration=Probe(61 * 60))
    job = _job(client, _upload(client))
    assert job["state"] == "erro"
    assert client.get(f"/jobs/{job['id']}/download").status_code == 404


def test_download_e_status_404_para_inexistente(make_client):
    client = make_client()
    assert client.get("/jobs/xyz/download").status_code == 404
    assert client.get("/jobs/xyz").status_code == 404


# --- CA-06: limpeza em todas as falhas -----------------------------------------------------


def _boom(*_a, **_k):
    raise RuntimeError(f"explodiu com {SECRET}")


class _TranscriberQuebrado:
    def transcribe(self, audio_path):
        raise RuntimeError(f"stt falhou {SECRET}")


class _SummarizerQuebrado:
    def summarize(self, segments):
        raise RuntimeError(f"llm falhou {SECRET}")


class _SummarizerErroDeDominio:
    def summarize(self, segments):
        raise SummaryError("resposta do modelo fora do formato esperado")


@pytest.mark.parametrize(
    "overrides",
    [
        {"extract_audio": _boom},
        {"transcriber": _TranscriberQuebrado()},
        {"summarizer": _SummarizerQuebrado()},
        {"summarizer": _SummarizerErroDeDominio()},
        {"probe_duration": _boom},
        {"probe_duration": Probe(61 * 60)},
    ],
    ids=["extract", "transcribe", "summarize", "summary_error", "probe_inesperado", "duracao"],
)
def test_temp_removido_em_qualquer_falha(make_client, tmp_root, overrides):
    client = make_client(**overrides)
    job = _job(client, _upload(client))
    assert job["state"] == "erro"
    assert job["markdown"] is None
    assert list(tmp_root.iterdir()) == []
    # o app nao ficou "ocupado" depois da falha
    assert get_store(client).try_start() is not None


def test_temp_removido_no_sucesso_tmp_root(make_client, tmp_root):
    client = make_client()
    assert _job(client, _upload(client))["state"] == "pronto"
    assert list(tmp_root.iterdir()) == []


def test_413_no_stream_limpa_temp_e_nao_trava(make_client, tmp_root, monkeypatch):
    monkeypatch.setattr("app.main.MAX_UPLOAD_BYTES", 10)
    client = make_client()
    r = _upload(client, data=b"x" * 100)
    assert r.status_code == 413
    assert list(tmp_root.iterdir()) == []
    monkeypatch.setattr("app.main.MAX_UPLOAD_BYTES", 500 * 1024 * 1024)
    assert _upload(client).status_code == 200


def test_413_por_content_length_nao_cria_temp(make_client, tmp_root):
    client = make_client()
    r = client.post(
        "/jobs",
        content=b"x",
        headers={"content-length": str(600 * 1024 * 1024), "content-type": "multipart/form-data"},
    )
    assert r.status_code == 413
    assert list(tmp_root.iterdir()) == []


# --- 429: um job por vez ---------------------------------------------------------------------


def test_429_quando_ha_job_em_andamento_e_liberacao(make_client, tmp_root):
    client = make_client()
    store = get_store(client)
    assert store.try_start() is not None
    assert _upload(client).status_code == 429
    assert list(tmp_root.iterdir()) == []  # upload rejeitado nao deixa temporario
    store.finish()
    assert _upload(client).status_code == 200


def test_429_com_job_realmente_bloqueado_numa_thread(make_client):
    iniciou, liberar = threading.Event(), threading.Event()

    class Bloqueante:
        def transcribe(self, audio_path):
            iniciou.set()
            assert liberar.wait(timeout=10)
            return [Segment(0.0, 1.0, "oi")]

    client = make_client(transcriber=Bloqueante())
    resultado: dict = {}

    def primeiro():
        resultado["r"] = _upload(client)

    t = threading.Thread(target=primeiro)
    t.start()
    try:
        assert iniciou.wait(timeout=10)
        assert _upload(client).status_code == 429
    finally:
        liberar.set()
        t.join(timeout=10)
    assert resultado["r"].status_code == 200
    assert _job(client, resultado["r"])["state"] == "pronto"
    assert _upload(client).status_code == 200


# --- Erros sem vazar segredo ---------------------------------------------------------------


@pytest.mark.parametrize(
    "overrides",
    [
        {"extract_audio": _boom},
        {"transcriber": _TranscriberQuebrado()},
        {"summarizer": _SummarizerQuebrado()},
    ],
    ids=["extract", "transcribe", "summarize"],
)
def test_erro_inesperado_nao_vaza_segredo(make_client, overrides, caplog):
    client = make_client(**overrides)
    with caplog.at_level(logging.DEBUG):
        job = _job(client, _upload(client))
    assert job["state"] == "erro"
    assert SECRET not in str(job)
    assert "sk-ant" not in job["error"]
    assert SECRET not in caplog.text


# --- Segmento vazio ------------------------------------------------------------------------


def test_sem_segmentos_vira_erro_nenhuma_fala(make_client, tmp_root):
    class Mudo:
        def transcribe(self, audio_path):
            return []

    client = make_client(transcriber=Mudo())
    job = _job(client, _upload(client))
    assert job["state"] == "erro"
    assert "nenhuma fala" in job["error"]
    assert job["history"][-2:] == ["transcrevendo", "erro"]
    assert list(tmp_root.iterdir()) == []
