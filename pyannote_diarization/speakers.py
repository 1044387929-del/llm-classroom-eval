"""声纹加载与说话人匹配"""
from __future__ import annotations

import json
import pickle
from pathlib import Path

import numpy as np

from core.embedding import get_embedding
from core.config import EMBEDDING_MODEL_PATH


def load_speaker_embeddings(embeddings_dir: str | Path) -> dict[str, np.ndarray]:
    """从目录加载所有 .pkl 说话人 embedding，文件名为姓名。"""
    d = Path(embeddings_dir)
    if not d.exists():
        return {}
    out = {}
    for p in d.glob("*.pkl"):
        with open(p, "rb") as f:
            out[p.stem] = pickle.load(f)
    return out


def load_speakers_from_wav(
    wav_dir: str | Path,
    model_path: str | Path | None = None,
) -> dict[str, np.ndarray]:
    """从 .wav 目录加载说话人 embedding（现场计算），文件名为姓名。"""
    d = Path(wav_dir)
    if not d.exists():
        return {}
    out = {}
    for p in d.glob("*.wav"):
        emb = get_embedding(p, model_path=model_path)
        out[p.stem] = emb if isinstance(emb, np.ndarray) else np.asarray(emb)
    return out


def load_speakers_from_mapping(
    mapping: dict[str, str] | dict[str, Path],
    model_path: str | Path | None = None,
) -> dict[str, np.ndarray]:
    """从「姓名 -> 音频路径」键值对加载声纹。"""
    out: dict[str, np.ndarray] = {}
    for name, audio_path in mapping.items():
        p = Path(audio_path)
        if not p.exists():
            continue
        emb = get_embedding(p, model_path=model_path)
        out[name] = emb if isinstance(emb, np.ndarray) else np.asarray(emb)
    return out


def load_speakers_from_json(
    json_path: str | Path,
    model_path: str | Path | None = None,
    base_dir: str | Path | None = None,
) -> dict[str, np.ndarray]:
    """从 JSON 加载声纹。格式 {"姓名": "音频路径", ...}"""
    p = Path(json_path)
    base = Path(base_dir) if base_dir else p.parent
    with open(p, "r", encoding="utf-8") as f:
        mapping = json.load(f)
    if not isinstance(mapping, dict):
        return {}
    resolved = {name: str(base / Path(path)) if not Path(path).is_absolute() else str(path)
                for name, path in mapping.items()}
    return load_speakers_from_mapping(resolved, model_path=model_path)


def load_speakers(speakers_dir: str | Path, prefer_pkl: bool = True) -> dict[str, np.ndarray]:
    """从目录加载声纹：优先 .pkl，若无则从 .wav 现场计算。"""
    d = Path(speakers_dir)
    if not d.exists():
        return {}
    if prefer_pkl and list(d.glob("*.pkl")):
        return load_speaker_embeddings(d)
    if list(d.glob("*.wav")):
        return load_speakers_from_wav(d)
    return load_speaker_embeddings(d)


def match_speaker(
    seg_emb: np.ndarray,
    name_to_emb: dict[str, np.ndarray],
    threshold: float = 0.5,
) -> str:
    """余弦相似度匹配最近说话人。"""
    if not name_to_emb:
        return "unknown"
    best_name, best_sim = "unknown", threshold
    n = np.linalg.norm(seg_emb)
    if n < 1e-8:
        return "unknown"
    for name, emb in name_to_emb.items():
        sim = np.dot(seg_emb, emb) / (n * np.linalg.norm(emb) + 1e-8)
        if sim > best_sim:
            best_sim, best_name = sim, name
    return best_name
