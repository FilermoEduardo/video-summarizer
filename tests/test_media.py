import shutil
import subprocess

import pytest

from app.media import MAX_DURATION_S, MediaError, check_duration, safe_extension


def test_extensoes_permitidas():
    for n in ("a.mp4", "a.MKV", "a.webm", "a.mp3", "a.wav", "a.m4a"):
        assert safe_extension(n)


def test_extensao_invalida_levanta():
    with pytest.raises(MediaError):
        safe_extension("a.exe")


def test_nome_sem_extensao_levanta():
    with pytest.raises(MediaError):
        safe_extension("semextensao")


def test_limite_de_duracao_e_60_min():
    assert MAX_DURATION_S == 3600
    check_duration(3600)
    with pytest.raises(MediaError) as e:
        check_duration(3601)
    assert "60 min" in str(e.value)


def test_duracao_zero_ou_negativa_levanta():
    with pytest.raises(MediaError):
        check_duration(0)


@pytest.mark.slow
@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg ausente")
def test_ffmpeg_real_extrai_audio_e_mede_duracao(tmp_path):
    from app.media import extract_audio, probe_duration

    src = tmp_path / "tom.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=2", str(src)],
        check=True,
        capture_output=True,
    )
    dst = tmp_path / "out.wav"
    extract_audio(src, dst)
    assert dst.exists()
    assert 1.5 < probe_duration(dst) < 2.5


@pytest.mark.parametrize("valor", [float("nan"), float("inf")])
def test_duracao_nao_finita_levanta(valor):
    with pytest.raises(MediaError):
        check_duration(valor)
