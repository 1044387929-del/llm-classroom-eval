"""说话人分割"""
import math
import tempfile
from pathlib import Path
from typing import Generator

import torch
import torchaudio

from pyannote.audio import Pipeline
from pyannote.core import Annotation

from .config import CONFIG_PATH

_pipeline: Pipeline | None = None


def _get_pipeline() -> Pipeline:
    global _pipeline
    if _pipeline is None:
        _pipeline = Pipeline.from_pretrained(str(CONFIG_PATH))
        if torch.cuda.is_available():
            _pipeline.to(torch.device("cuda"))
    return _pipeline


def diarize_whole(audio_path: str | Path) -> Annotation:
    """整体切分：对整段音频一次性做说话人分割。"""
    pipeline = _get_pipeline()
    result = pipeline(str(audio_path))
    return result.speaker_diarization


def diarize_chunked(
    audio_path: str | Path,
    chunk_duration: float = 15,
) -> Generator[tuple[float, float, str], None, None]:
    """按块切分：每块算完就 yield 该块结果。"""
    pipeline = _get_pipeline()
    waveform, sample_rate = torchaudio.load(str(audio_path))
    duration_s = waveform.shape[1] / sample_rate
    num_chunks = max(1, math.ceil(duration_s / chunk_duration))

    for i in range(num_chunks):
        start_s = i * chunk_duration
        end_s = min(start_s + chunk_duration, duration_s)
        if start_s >= duration_s:
            break
        start_sample = int(start_s * sample_rate)
        end_sample = int(end_s * sample_rate)
        chunk_wav = waveform[:, start_sample:end_sample]
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            tmp_path = f.name
        torchaudio.save(tmp_path, chunk_wav, sample_rate)
        try:
            result = pipeline(tmp_path)
            anno = result.speaker_diarization
            for turn, _, speaker in anno.itertracks(yield_label=True):
                yield start_s + turn.start, start_s + turn.end, speaker
        finally:
            Path(tmp_path).unlink(missing_ok=True)
