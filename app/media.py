"""Validacao de upload, medicao de duracao e extracao de audio (ffprobe/ffmpeg, sem shell)."""

import math
import subprocess
from pathlib import Path

MAX_DURATION_S = 60 * 60  # 60 min
MAX_UPLOAD_BYTES = 500 * 1024 * 1024  # 500 MB
ALLOWED_EXT = {".mp4", ".mkv", ".webm", ".mp3", ".wav", ".m4a"}


class MediaError(Exception):
    """Erro de entrada do usuario (formato, duracao) ou de processamento de midia."""


def safe_extension(filename: str) -> str:
    """Devolve a extensao permitida (minuscula). O nome do usuario nunca vira caminho."""
    ext = Path(filename.replace("\\", "/")).suffix.lower()
    if ext not in ALLOWED_EXT:
        raise MediaError(f"formato nao suportado; use: {', '.join(sorted(ALLOWED_EXT))}")
    return ext


def check_duration(seconds: float) -> None:
    if not math.isfinite(seconds) or seconds <= 0:
        raise MediaError("nao foi possivel medir a duracao da midia (arquivo sem audio?)")
    if seconds > MAX_DURATION_S:
        raise MediaError("duracao acima de 60 min")


def probe_duration(path: Path) -> float:
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(path),
    ]  # fmt: skip
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=True)
        return float(out.stdout.strip())
    except FileNotFoundError as exc:
        raise MediaError("ffprobe nao encontrado no servidor (instale o ffmpeg)") from exc
    except (subprocess.SubprocessError, ValueError) as exc:
        raise MediaError("arquivo de midia invalido ou corrompido") from exc


def extract_audio(src: Path, dst: Path) -> None:
    """Extrai audio mono 16 kHz (formato ideal para o Whisper)."""
    cmd = ["ffmpeg", "-y", "-i", str(src), "-vn", "-ac", "1", "-ar", "16000", str(dst)]
    try:
        subprocess.run(cmd, capture_output=True, timeout=1800, check=True)
    except FileNotFoundError as exc:
        raise MediaError("ffmpeg nao encontrado no servidor (instale o ffmpeg)") from exc
    except subprocess.SubprocessError as exc:
        raise MediaError("falha ao extrair o audio (arquivo sem trilha de audio?)") from exc
