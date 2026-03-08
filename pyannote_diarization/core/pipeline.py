"""综合流程：说话人分割 + 声纹匹配 + Whisper 转写"""
from __future__ import annotations

import tempfile
import time
from pathlib import Path
from typing import TypedDict

import numpy as np
import torch
import torchaudio
from faster_whisper import WhisperModel

from .config import WHISPER_MODEL_PATH
from .diarize import _get_pipeline
from .embedding import get_embedding_from_waveform
from speakers import match_speaker

MIN_DURATION_FOR_EMBEDDING = 0.5


class Utterance(TypedDict):
    start: float
    end: float
    speaker: str
    student_id: str
    text: str


def transcribe_with_speakers(
    audio_path: str | Path,
    speakers: list[dict],
    language: str | None = None,
    match_threshold: float = 0.5,
) -> list[Utterance]:
    """
    对音频做完整转写，用提供的声纹匹配说话人。

    Args:
        audio_path: 音频路径
        speakers: [{"student_id": "xxx", "name": "张三", "embedding": [0.1, ...]}, ...]
        language: Whisper 语言
        match_threshold: 匹配阈值

    Returns:
        [{start, end, speaker, student_id, text}, ...]
    """
    audio_path = Path(audio_path)
    name_to_emb: dict[str, np.ndarray] = {}
    name_to_student_id: dict[str, str] = {}
    for s in speakers:
        name = (s.get("name") or s.get("student_id") or "").strip()
        sid = (s.get("student_id") or name or "unknown").strip()
        emb = s.get("embedding")
        if not name or emb is None:
            continue
        arr = np.array(emb, dtype=np.float32)
        if arr.size == 0:
            continue
        name_to_emb[name] = arr
        name_to_student_id[name] = sid

    allowed_names = frozenset(name_to_emb.keys())
    pipeline = _get_pipeline()
    result = pipeline(str(audio_path))
    anno = result.speaker_diarization
    waveform, sample_rate = torchaudio.load(str(audio_path))

    device = "cuda" if torch.cuda.is_available() else "cpu"
    compute_type = "float16" if device == "cuda" else "int8"
    whisper_model = WhisperModel(str(WHISPER_MODEL_PATH), device=device, compute_type=compute_type)

    utterances: list[Utterance] = []
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        for turn, _, _ in anno.itertracks(yield_label=True):
            t_start, t_end = turn.start, turn.end

            speaker = "unknown"
            student_id = "unknown"
            if name_to_emb and (t_end - t_start) >= MIN_DURATION_FOR_EMBEDDING:
                try:
                    seg_wav = waveform[:, int(t_start * sample_rate) : int(t_end * sample_rate)].numpy()
                    seg_emb = get_embedding_from_waveform(seg_wav, sample_rate)
                    speaker = match_speaker(seg_emb, name_to_emb, threshold=match_threshold)
                    student_id = name_to_student_id.get(speaker, "unknown")
                except (AssertionError, ValueError):
                    pass

            if speaker not in allowed_names:
                speaker = "unknown"
                student_id = "unknown"

            seg_path = tmpdir / f"seg_{t_start:.1f}.wav"
            seg_audio = waveform[:, int(t_start * sample_rate) : int(t_end * sample_rate)]
            torchaudio.save(str(seg_path), seg_audio, sample_rate)

            segments, _ = whisper_model.transcribe(str(seg_path), language=language, vad_filter=True)
            text = "".join(s.text for s in segments).strip()

            utterances.append({
                "start": t_start,
                "end": t_end,
                "speaker": speaker,
                "student_id": student_id,
                "text": text,
            })

    return utterances


def transcribe_chunk_with_speakers(
    audio_bytes: bytes,
    speakers: list[dict],
    language: str | None = None,
    match_threshold: float = 0.5,
) -> list[Utterance]:
    """
    对单块音频（wav 格式）做转写并分人，用于 Live WebSocket 模式。
    流程：pyannote diarization -> 声纹匹配 -> Whisper 逐段转写。
    """
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        f.write(audio_bytes)
        tmp_path = f.name
    try:
        return transcribe_with_speakers(tmp_path, speakers, language=language, match_threshold=match_threshold)
    finally:
        Path(tmp_path).unlink(missing_ok=True)


def transcribe_with_speakers_stream(
    audio_path: str | Path,
    speakers: list[dict],
    language: str | None = None,
    match_threshold: float = 0.5,
):
    """
    流式版本：每完成一个说话片段就 yield 一个 Utterance。
    参数与 transcribe_with_speakers 相同。
    params:
        audio_path: 音频路径
        speakers: [{"student_id": "xxx", "name": "张三", "embedding": [0.1, ...]}, ...]
        language: Whisper 语言
        match_threshold: 匹配阈值

    Returns:
        [{start, end, speaker, student_id, text}, ...]
    """
    audio_path = Path(audio_path)
    name_to_emb: dict[str, np.ndarray] = {}
    name_to_student_id: dict[str, str] = {}
    for s in speakers:
        name = (s.get("name") or s.get("student_id") or "").strip()
        sid = (s.get("student_id") or name or "unknown").strip()
        emb = s.get("embedding")
        if not name or emb is None:
            continue
        arr = np.array(emb, dtype=np.float32)
        if arr.size == 0:
            continue
        name_to_emb[name] = arr
        name_to_student_id[name] = sid

    allowed_names = frozenset(name_to_emb.keys())
    pipeline = _get_pipeline()
    t0_d = time.perf_counter()
    result = pipeline(str(audio_path))
    anno = result.speaker_diarization
    diarization_seconds = round(time.perf_counter() - t0_d, 2)
    waveform, sample_rate = torchaudio.load(str(audio_path))

    device = "cuda" if torch.cuda.is_available() else "cpu"
    compute_type = "float16" if device == "cuda" else "int8"
    whisper_model = WhisperModel(str(WHISPER_MODEL_PATH), device=device, compute_type=compute_type)

    turns = list(anno.itertracks(yield_label=True))
    total = len(turns)
    whisper_total_seconds = 0.0

    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        for idx, (turn, _, _) in enumerate(turns):
            t_start, t_end = turn.start, turn.end

            speaker = "unknown"
            student_id = "unknown"
            if name_to_emb and (t_end - t_start) >= MIN_DURATION_FOR_EMBEDDING:
                try:
                    seg_wav = waveform[:, int(t_start * sample_rate) : int(t_end * sample_rate)].numpy()
                    seg_emb = get_embedding_from_waveform(seg_wav, sample_rate)
                    speaker = match_speaker(seg_emb, name_to_emb, threshold=match_threshold)
                    student_id = name_to_student_id.get(speaker, "unknown")
                except (AssertionError, ValueError):
                    pass

            if speaker not in allowed_names:
                speaker = "unknown"
                student_id = "unknown"

            seg_path = tmpdir / f"seg_{t_start:.1f}.wav"
            seg_audio = waveform[:, int(t_start * sample_rate) : int(t_end * sample_rate)]
            torchaudio.save(str(seg_path), seg_audio, sample_rate)

            t0_w = time.perf_counter()
            segments, _ = whisper_model.transcribe(str(seg_path), language=language, vad_filter=True)
            whisper_total_seconds += time.perf_counter() - t0_w
            text = "".join(s.text for s in segments).strip()

            index = idx + 1
            progress = round(index / total * 100, 1) if total else 100.0
            yield {
                "start": t_start,
                "end": t_end,
                "speaker": speaker,
                "student_id": student_id,
                "text": text,
                "index": index,
                "total": total,
                "progress": progress,
            }

    yield {
        "status": "done",
        "total": total,
        "progress": 100.0,
        "diarization_seconds": diarization_seconds,
        "whisper_seconds": round(whisper_total_seconds, 2),
    }
