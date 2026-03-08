# 兼容：重定向到 core + speakers
from core.embedding import get_embedding, get_embedding_from_waveform
from core.config import EMBEDDING_MODEL_PATH
from speakers import (
    load_speaker_embeddings,
    load_speakers_from_wav,
    load_speakers_from_mapping,
    load_speakers_from_json,
    load_speakers,
    match_speaker,
)
import json
from pathlib import Path


def wav_to_json(student_id: str, name: str, wav_path: str | Path) -> str:
    """传入学号、姓名、wav 路径，返回完整 JSON 字符串。"""
    emb = get_embedding(wav_path)
    emb_list = emb.tolist() if hasattr(emb, "tolist") else list(emb)
    return json.dumps({
        "student_id": student_id,
        "name": name,
        "embedding": emb_list,
        "embedding_dim": len(emb_list),
    }, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    from core.config import BASE_DIR
    p = BASE_DIR / "data" / "embedding_audios" / "peppa.wav"
    print(wav_to_json("1234567890", "peppa", p))
