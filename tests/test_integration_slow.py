import shutil
import subprocess
from pathlib import Path

import pytest

from app.media import extract_audio, probe_duration
from app.transcribe import Segment

pytestmark = [
    pytest.mark.slow,
    pytest.mark.skipif(
        shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
        reason="ffmpeg/ffprobe ausente",
    ),
]


def test_upload_wav_sintetico_com_ffmpeg_real(make_client, tmp_path):
    # CA-01 com midia real: probe/extract reais; STT/LLM falsos
    wav = tmp_path / "tom.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=2", str(wav)],
        check=True,
        capture_output=True,
    )
    vistos: list[tuple[Path, float]] = []

    class Gravador:
        def transcribe(self, audio_path: Path):
            vistos.append((audio_path, probe_duration(audio_path)))
            return [Segment(0.0, 2.0, "tom puro")]

    client = make_client(
        transcriber=Gravador(), probe_duration=probe_duration, extract_audio=extract_audio
    )
    r = client.post("/jobs", files={"file": ("tom.wav", wav.read_bytes(), "audio/wav")})
    assert r.status_code == 200
    job = client.get(f"/jobs/{r.json()['id']}").json()
    assert job["state"] == "pronto", job["error"]
    assert job["history"] == ["recebido", "extraindo", "transcrevendo", "resumindo", "pronto"]
    assert "## Tema" in job["markdown"]
    audio, dur = vistos[0]
    assert audio.name == "audio.wav"
    assert 1.5 < dur < 2.5
    assert not audio.parent.exists()  # CA-06


def test_upload_de_lixo_com_ffmpeg_real_vira_erro(make_client):
    client = make_client(probe_duration=probe_duration, extract_audio=extract_audio)
    r = client.post("/jobs", files={"file": ("lixo.wav", b"nao sou audio", "audio/wav")})
    job = client.get(f"/jobs/{r.json()['id']}").json()
    assert job["state"] == "erro"
