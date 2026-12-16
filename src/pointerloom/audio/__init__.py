"""Audio: sources (WAV, mic), energy VAD, pluggable STT."""

from .sources import mic_chunks, read_wav, wav_chunks, write_wav
from .stt import FakeSTT, make_stt
from .vad import EnergyVAD, rms_dbfs

__all__ = [
    "EnergyVAD",
    "FakeSTT",
    "make_stt",
    "mic_chunks",
    "read_wav",
    "rms_dbfs",
    "wav_chunks",
    "write_wav",
]
