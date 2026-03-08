"""Whisper 转写"""
import tempfile
from pathlib import Path

import torch
from faster_whisper import WhisperModel

from .config import WHISPER_MODEL_PATH

_whisper_model: WhisperModel | None = None


def _get_whisper_model() -> WhisperModel:
    """获取缓存的 Whisper 模型（用于 live 转写）。"""
    global _whisper_model
    if _whisper_model is None:
        device = "cuda" if torch.cuda.is_available() else "cpu"
        compute_type = "float16" if device == "cuda" else "int8"
        _whisper_model = WhisperModel(str(WHISPER_MODEL_PATH), device=device, compute_type=compute_type)
    return _whisper_model


def transcribe_chunk(audio_bytes: bytes, language: str | None = None) -> str:
    """对单块音频（wav 格式）做 Whisper 转写，用于 live 模式。"""
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        f.write(audio_bytes)
        tmp_path = f.name
    try:
        model = _get_whisper_model()
        segments, _ = model.transcribe(tmp_path, language=language, vad_filter=True)
        return "".join(s.text for s in segments).strip()
    finally:
        Path(tmp_path).unlink(missing_ok=True)


def transcribe_audio(
    audio_path: str,
    model_path: str | None = None,
    device: str = "cuda",
    compute_type: str = "float16",
):
    """使用 Faster Whisper 转写音频。"""
    model_path = model_path or WHISPER_MODEL_PATH
    model = WhisperModel(model_path, device=device, compute_type=compute_type)
    segments, info = model.transcribe(audio_path)
    for seg in segments:
        print(f"[{seg.start:.1f}s - {seg.end:.1f}s] {seg.text}")


def transcribe_to_text(audio_path: str, model_path: str | None = None, language: str | None = None) -> str:
    """转写音频并返回全文。"""
    import torch
    model_path = model_path or WHISPER_MODEL_PATH
    device = "cuda" if torch.cuda.is_available() else "cpu"
    compute_type = "float16" if device == "cuda" else "int8"
    model = WhisperModel(model_path, device=device, compute_type=compute_type)
    segments, _ = model.transcribe(audio_path, language=language)
    return "".join(s.text for s in segments).strip()
