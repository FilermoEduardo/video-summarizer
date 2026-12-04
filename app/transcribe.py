"""Transcricao local com faster-whisper (CPU). O audio nunca sai da maquina."""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class Segment:
    start: float
    end: float
    text: str


class Transcriber(Protocol):
    def transcribe(self, audio_path: Path) -> list[Segment]: ...


class FasterWhisperTranscriber:
    def __init__(self, model_name: str | None = None):
        self.model_name = model_name or os.environ.get("WHISPER_MODEL", "base")
        self._model = None

    def _load(self):
        if self._model is None:
            from faster_whisper import WhisperModel  # import tardio: so quando usado

            self._model = WhisperModel(self.model_name, device="cpu", compute_type="int8")
        return self._model

    def transcribe(self, audio_path: Path) -> list[Segment]:
        segments, _info = self._load().transcribe(str(audio_path))
        return [Segment(s.start, s.end, s.text.strip()) for s in segments if s.text.strip()]
