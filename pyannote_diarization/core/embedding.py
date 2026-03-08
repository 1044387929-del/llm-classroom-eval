"""声纹 embedding 提取"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import torch
import torchaudio

from .config import EMBEDDING_MODEL_PATH


def get_embedding(
    audio_path: str | Path,
    model_path: str | Path | None = None,
    device: torch.device | None = None,
) -> np.ndarray:
    """对整段音频提取一条 speaker embedding 向量。"""
    if device is None:
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if model_path is None:
        model_path = EMBEDDING_MODEL_PATH

    from pyannote.audio.pipelines.speaker_verification import PretrainedSpeakerEmbedding

    fn = PretrainedSpeakerEmbedding({"checkpoint": str(model_path)}, device=device)
    waveform, sr = torchaudio.load(str(audio_path))
    if waveform.shape[0] > 1:
        waveform = waveform.mean(dim=0, keepdim=True)
    if sr != fn.sample_rate:
        waveform = torchaudio.functional.resample(waveform, sr, fn.sample_rate)
    waveform = waveform.unsqueeze(0)
    emb = fn(waveform)[0]
    out = emb.cpu().numpy() if hasattr(emb, "cpu") else np.asarray(emb)
    return out


def get_embedding_from_waveform(
    waveform: np.ndarray | torch.Tensor,
    sample_rate: int,
    model_path: str | Path | None = None,
    device: torch.device | None = None,
) -> np.ndarray:
    """从波形数组提取 embedding。waveform shape: (C, T)"""
    if device is None:
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if model_path is None:
        model_path = EMBEDDING_MODEL_PATH

    from pyannote.audio.pipelines.speaker_verification import PretrainedSpeakerEmbedding

    fn = PretrainedSpeakerEmbedding({"checkpoint": str(model_path)}, device=device)
    w = torch.as_tensor(waveform, dtype=torch.float32)
    if w.dim() == 1:
        w = w.unsqueeze(0)
    if w.shape[0] > 1:
        w = w.mean(dim=0, keepdim=True)
    if sample_rate != fn.sample_rate:
        w = torchaudio.functional.resample(w, sample_rate, fn.sample_rate)
    w = w.unsqueeze(0)
    emb = fn(w)[0]
    return emb.cpu().numpy() if hasattr(emb, "cpu") else np.asarray(emb)
