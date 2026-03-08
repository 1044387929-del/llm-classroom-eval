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
  curl -X POST http://127.0.0.1:8001/transcribe \\
    -F "student_id=2021001" -F "student_id=2021002" \\
    -F "name=张三" -F "name=李四" \\
    -F "embedding=[-0.13,0.12,...]" -F "embedding=[0.2,-0.1,...]" \\
    -F "audio=@data/audio/audio_all.wav" -F "language=zh"

  # 4. POST /transcribe/stream - 流式转录，SSE 实时推送每句结果
  curl -N -X POST http://127.0.0.1:8001/transcribe/stream \\
    -F "student_id=2021001" -F "student_id=2021002" \\
    -F "name=张三" -F "name=李四" \\
    -F "embedding=[-0.13,0.12,...]" -F "embedding=[0.2,-0.1,...]" \\
    -F "audio=@data/audio/audio_all.wav" -F "language=zh"
"""
import asyncio
import json
import tempfile
from pathlib import Path
from typing import List


def _secs_to_hms(secs: float) -> str:
    """秒数转为 小时:分钟:秒.毫秒"""
    h = int(secs // 3600)
    m = int((secs % 3600) // 60)
    s = int(secs % 60)
    ms = int((secs % 1) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse

from core.embedding import get_embedding
from core.pipeline import transcribe_with_speakers, transcribe_with_speakers_stream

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

    # 将 student_id、name、embedding 转换为列表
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
        print(f"[服务端] /transcribe 转录开始 | 说话人数: {n} | 音频: {audio.filename}")
        loop = asyncio.get_event_loop()
        utterances = await loop.run_in_executor(
            None, lambda: transcribe_with_speakers(tmp_path, speakers_list, language=lang)
        )
        print(f"[服务端] /transcribe 转录完成 | 共 {len(utterances)} 句")
        return {"utterances": utterances}
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"转录失败: {e}")
    finally:
        Path(tmp_path).unlink(missing_ok=True)


async def _stream_transcribe_events(tmp_path: str, speakers_list: list, lang: str | None):
    """SSE 流式生成：每完成一句转写就 yield 一个 data 事件。"""
    queue: asyncio.Queue = asyncio.Queue()
    loop = asyncio.get_running_loop()

    def run():
        try:
            for utt in transcribe_with_speakers_stream(tmp_path, speakers_list, language=lang):
                loop.call_soon_threadsafe(queue.put_nowait, utt)
        except Exception as e:
            loop.call_soon_threadsafe(queue.put_nowait, e)
        finally:
            loop.call_soon_threadsafe(queue.put_nowait, None)

    loop.run_in_executor(None, run)

    count = 0
    try:
        while True:
            item = await queue.get()
            if item is None:
                break
            if isinstance(item, Exception):
                raise item
            if item.get("status") == "done":
                d = item.get("diarization_seconds", 0)
                w = item.get("whisper_seconds", 0)
                print(f"[服务端] 流式转录完成 | pyannote: {d}s, Whisper: {w}s")
            else:
                count += 1
                t0, t1 = item.get("start", 0), item.get("end", 0)
                speaker = item.get("speaker", "?")
                text = (item.get("text") or "").strip()
                preview = (text[:30] + "..") if len(text) > 30 else text
                ts = f"{_secs_to_hms(t0)} - {_secs_to_hms(t1)}"
                print(f"[服务端] 进度 第 {count} 句 | {ts} | {speaker}: {preview}")
            yield f"data: {json.dumps(item, ensure_ascii=False)}\n\n"
    finally:
        Path(tmp_path).unlink(missing_ok=True)
        print(f"[服务端] 流式转录结束 | 共 {count} 句")


@app.post("/transcribe/stream")
async def transcribe_audio_stream(
    student_id: List[str] = Form(..., description="学号，可多个，按顺序与 name、embedding 对应"),
    name: List[str] = Form(..., description="姓名，可多个"),
    embedding: List[str] = Form(..., description="256 维向量 JSON 字符串，如 [0.1,-0.2,...]"),
    audio: UploadFile = File(..., description="待转写音频"),
    language: str = Form("", description="Whisper 语言，如 zh、en，空则自动检测"),
):
    """
    流式转录：参数与 /transcribe 相同，每完成一句即通过 SSE 推送，无需等待全部完成。

    curl 示例（SSE 流式接收）:
      curl -N -X POST http://127.0.0.1:8001/transcribe/stream \\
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

    print(f"[服务端] 流式转录请求开始 | 说话人数: {n} | 音频: {audio.filename}")
    lang = language.strip() or None
    return StreamingResponse(
        _stream_transcribe_events(tmp_path, speakers_list, lang),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )

async def health():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001, reload=True)
