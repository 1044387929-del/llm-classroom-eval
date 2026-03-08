"""从 data/embedding_audios 生成 speakers_embedding.json。在项目根运行: python scripts/gen_speakers_json.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.embedding import get_embedding

DIR = ROOT / "data" / "embedding_audios"
OUT = ROOT / "data" / "speakers_embedding.json"

speakers = []
for p in sorted(DIR.glob("*.wav")):
    name = p.stem
    emb = get_embedding(p)
    vec = emb.tolist() if hasattr(emb, "tolist") else list(emb)
    speakers.append({"student_id": name, "name": name, "embedding": vec})
    print(f"  {name}: dim={len(vec)}")
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(speakers, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"\n已保存: {OUT}")
