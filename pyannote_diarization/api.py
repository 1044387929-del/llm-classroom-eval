"""
FastAPI 接口：声纹 embedding、转录

HTTP 测试示例（先启动: uvicorn api:app --host 0.0.0.0 --port 8001）:

  # 1. 健康检查
  curl http://127.0.0.1:8001/health

  # 2. POST /embedding - 上传学号+音频，返回 embedding
  curl -X POST http://127.0.0.1:8001/embedding \\
    -F "student_id=2021001" \\
    -F "name=张三" \\
    -F "audio=@data/embedding_audios/peppa.wav"

  # 3. POST /transcribe - 提交若干个（学号、姓名、向量）三元组 + 音频
  # 每个三元组用重复的 form 字段，按顺序对应
  curl -X POST http://127.0.0.1:8001/transcribe \\
    -F "student_id=2021001" -F "student_id=2021002" \\
    -F "name=张三" -F "name=李四" \\
    -F "embedding=[-0.13,0.12,...]" -F "embedding=[0.2,-0.1,...]" \\
    -F "audio=@data/audio/audio_all.wav" \\
    -F "language=zh"
"""
import asyncio
import json
import tempfile
from pathlib import Path

from typing import List

from fastapi import FastAPI, File, Form, HTTPException, UploadFile

from core.embedding import get_embedding
from core.pipeline import transcribe_with_speakers

app = FastAPI(title="声纹 API", description="embedding 提取、转录（学号+姓名+向量 -> 转写结果）")


# 常见音频后缀
ALLOWED_EXT = {".wav", ".mp3", ".ogg", ".flac", ".m4a", ".webm"}


@app.post("/embedding")
async def upload_audio_embedding(
    student_id: str = Form(..., description="学号"),
    name: str = Form("", description="姓名（可选）"),
    audio: UploadFile = File(..., description="音频文件"),
):
    """
    上传学号 + 音频，返回 256 维 embedding 向量。

    curl 示例:
      curl -X POST http://127.0.0.1:8001/embedding \\
        -F "student_id=2021001" -F "name=张三" -F "audio=@peppa.wav"
    """
    suf = Path(audio.filename or "").suffix.lower()
    if suf and suf not in ALLOWED_EXT:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的音频格式 {suf}，支持: {', '.join(ALLOWED_EXT)}",
        )

    content = await audio.read()
    if not content:
        raise HTTPException(status_code=400, detail="音频文件为空")

    suffix = suf or ".wav"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as f:
        f.write(content)
        tmp_path = f.name

    try:
        emb = get_embedding(tmp_path)
        emb_list = emb.cpu().numpy().tolist() if hasattr(emb, "cpu") else emb.tolist()
        dim = len(emb_list)
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"音频提取 embedding 失败: {e}")
    finally:
        Path(tmp_path).unlink(missing_ok=True)

    return {
        "student_id": student_id,
        "name": name or student_id,
        "embedding": emb_list,
        "embedding_dim": dim,
    }


@app.post("/transcribe")
async def transcribe_audio(
    student_id: List[str] = Form(..., description="学号，可多个，按顺序与 name、embedding 对应"),
    name: List[str] = Form(..., description="姓名，可多个"),
    embedding: List[str] = Form(..., description="256 维向量 JSON 字符串，如 [0.1,-0.2,...]"),
    audio: UploadFile = File(..., description="待转写音频"),
    language: str = Form("", description="Whisper 语言，如 zh、en，空则自动检测"),
):
    """
    提交若干个（学号、姓名、向量）三元组 + 待测音频，返回转录 JSON。
    三元组用重复的 form 字段传递，三列按索引一一对应。

    curl 示例（2 个说话人）:
      curl -X POST http://127.0.0.1:8001/transcribe \\
        -F "student_id=2021001" -F "student_id=2021002" \\
        -F "name=张三" -F "name=李四" \\
        -F "embedding=[-0.13,0.12,...]" -F "embedding=[0.2,-0.1,...]" \\
        -F "audio=@audio.wav" -F "language=zh"
    """
    suf = Path(audio.filename or "").suffix.lower()
    if suf and suf not in ALLOWED_EXT:
        raise HTTPException(status_code=400, detail=f"不支持的音频格式，支持: {', '.join(ALLOWED_EXT)}")

    n = len(student_id)
    if n != len(name) or n != len(embedding) or n == 0:
        raise HTTPException(
            status_code=400,
            detail=f"student_id、name、embedding 数量须相同且非空，当前 {len(student_id)}/{len(name)}/{len(embedding)}",
        )

    speakers_list = []
    for i in range(n):
        try:
            emb = json.loads(embedding[i])
        except json.JSONDecodeError as e:
            raise HTTPException(status_code=400, detail=f"第 {i+1} 个 embedding 格式错误: {e}")
        if not isinstance(emb, list):
            raise HTTPException(status_code=400, detail=f"第 {i+1} 个 embedding 须为数组")
        speakers_list.append({"student_id": student_id[i], "name": name[i], "embedding": emb})

    content = await audio.read()
    if not content:
        raise HTTPException(status_code=400, detail="音频文件为空")

    suffix = suf or ".wav"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as f:
        f.write(content)
        tmp_path = f.name

    try:
        lang = language.strip() or None
        loop = asyncio.get_event_loop()
        utterances = await loop.run_in_executor(
            None, lambda: transcribe_with_speakers(tmp_path, speakers_list, language=lang)
        )
        return {"utterances": utterances}
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"转录失败: {e}")
    finally:
        Path(tmp_path).unlink(missing_ok=True)


@app.get("/health")
async def health():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
