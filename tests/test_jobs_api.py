from pathlib import Path

from tests.conftest import FakeSummarizer, Probe


def _upload(client, name="reuniao.wav", data=b"fake-bytes"):
    return client.post("/jobs", files={"file": (name, data, "application/octet-stream")})


def test_upload_cria_job_e_conclui(make_client):
    # CA-01 (RF-01/02)
    client = make_client()
    r = _upload(client)
    assert r.status_code == 200
    job_id = r.json()["id"]
    s = client.get(f"/jobs/{job_id}").json()
    assert s["state"] == "pronto"


def test_sem_arquivo_retorna_erro(make_client):
    client = make_client()
    assert client.post("/jobs").status_code in (400, 422)


def test_extensao_invalida_retorna_400(make_client):
    client = make_client()
    assert _upload(client, name="malware.exe").status_code == 400


def test_nome_com_path_traversal_nao_escapa(make_client, probe):
    client = make_client()
    r = _upload(client, name="../../evil.wav")
    assert r.status_code == 200
    assert probe.last_dir is not None
    assert ".." not in str(probe.last_dir.name)


def test_duracao_acima_de_60min_e_rejeitada(make_client):
    # CA-02 (RF-03)
    client = make_client(probe_duration=Probe(61 * 60))
    r = _upload(client)
    job = client.get(f"/jobs/{r.json()['id']}").json()
    assert job["state"] == "erro"
    assert "60 min" in job["error"]


def test_estados_em_ordem(make_client):
    # CA-03 (RF-04)
    client = make_client()
    job = client.get(f"/jobs/{_upload(client).json()['id']}").json()
    assert job["history"] == [
        "recebido",
        "extraindo",
        "transcrevendo",
        "resumindo",
        "pronto",
    ]


def test_markdown_tem_secoes_obrigatorias(make_client):
    # CA-04 (RF-05)
    client = make_client()
    job = client.get(f"/jobs/{_upload(client).json()['id']}").json()
    md = job["markdown"]
    for secao in ("## Tema", "## Resumo executivo", "## Tópicos", "## Decisões e ações"):
        assert secao in md
    assert "00:05" in md


def test_sem_decisoes_omite_quarta_secao(make_client):
    client = make_client(summarizer=FakeSummarizer([]))
    md = client.get(f"/jobs/{_upload(client).json()['id']}").json()["markdown"]
    assert "## Resumo executivo" in md
    assert "## Decisões e ações" not in md


def test_download_devolve_markdown(make_client):
    # CA-05 (RF-06)
    client = make_client()
    job_id = _upload(client).json()["id"]
    r = client.get(f"/jobs/{job_id}/download")
    assert r.status_code == 200
    assert "attachment" in r.headers["content-disposition"]
    assert ".md" in r.headers["content-disposition"]
    assert "## Tema" in r.text


def test_download_de_job_inexistente_404(make_client):
    assert make_client().get("/jobs/nao-existe/download").status_code == 404


def test_diretorio_temporario_removido_no_sucesso(make_client, probe):
    # CA-06 (RF-07)
    client = make_client()
    _upload(client)
    assert probe.last_dir is not None
    assert not Path(probe.last_dir).exists()


def test_diretorio_temporario_removido_no_erro(make_client):
    probe = Probe(61 * 60)
    client = make_client(probe_duration=probe)
    _upload(client)
    assert probe.last_dir is not None
    assert not Path(probe.last_dir).exists()


def test_falha_do_llm_vira_erro_sem_vazar_chave(make_client):
    class Quebrado:
        def summarize(self, segments):
            raise RuntimeError("falha de rede")

    client = make_client(summarizer=Quebrado())
    job = client.get(f"/jobs/{_upload(client).json()['id']}").json()
    assert job["state"] == "erro"
    assert "sk-ant" not in job["error"]


def test_content_length_acima_do_limite_e_rejeitado_cedo(make_client):
    client = make_client()
    r = client.post(
        "/jobs",
        content=b"x",
        headers={"content-length": str(600 * 1024 * 1024), "content-type": "multipart/form-data"},
    )
    assert r.status_code == 413


def test_job_so_e_reservado_apos_upload_valido(make_client):
    client = make_client()
    assert _upload(client, name="x.exe").status_code == 400
    # a falha de validacao nao pode deixar o app 'ocupado'
    assert _upload(client).status_code == 200
