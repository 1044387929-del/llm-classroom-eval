"""测试 /transcribe 接口，改下面三个变量即可"""
import json
from pathlib import Path

import requests

SPEAKERS_JSON = Path(__file__).parent / "data" / "json" / "speakers_embedding.json"
AUDIO_PATH = Path(__file__).parent / "data" / "audio" / "audio_all.wav"
URL = "http://127.0.0.1:8001/transcribe"

speakers = json.loads(SPEAKERS_JSON.read_text(encoding="utf-8"))
data = [("language", "zh")]
for s in speakers:
    data.append(("student_id", s["student_id"]))
    data.append(("name", s["name"]))
    data.append(("embedding", json.dumps(s["embedding"], ensure_ascii=False)))

with open(AUDIO_PATH, "rb") as f:
    r = requests.post(f"{URL}", data=data, files={"audio": (AUDIO_PATH.name, f, "audio/wav")}, timeout=300)
print(r.status_code)
print(json.dumps(r.json(), ensure_ascii=False, indent=2))
