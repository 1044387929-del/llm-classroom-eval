"""
深层流水线：WebSocket 实时转录逻辑（方案 A）。
将音频按块通过 /ws/transcriptions/live 发送，收集 utterances，供 runner 后续精修、标注。
参考：pyannote_diarization/scripts/test/pipeline/test_deep_pipeline.py
"""
import asyncio
import base64
import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

try:
    import websockets
except ImportError:
    websockets = None

try:
    import torchaudio
except ImportError:
    torchaudio = None


def split_audio_into_chunks(audio_path: Path, chunk_seconds: float) -> list[bytes]:
    """将 wav 按时间切分成块。无 torchaudio 时整段作为一块。"""
    if not torchaudio:
        data = audio_path.read_bytes()
        return [data] if len(data) > 100 else []
    waveform, sample_rate = torchaudio.load(str(audio_path))
    chunk_samples = int(sample_rate * chunk_seconds)
    total_samples = waveform.shape[1]
    chunks = []
    import tempfile
    for start in range(0, total_samples, chunk_samples):
        end = min(start + chunk_samples, total_samples)
        seg = waveform[:, start:end]
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=True) as f:
            torchaudio.save(f.name, seg, sample_rate)
            chunks.append(Path(f.name).read_bytes())
    return chunks


async def _live_transcribe_async(
    audio_path: Path,
    speakers: list[dict],
    language: str,
    base_url: str,
    chunk_seconds: float,
    refine_on_ws: bool,
) -> list[dict]:
    """通过 WebSocket /ws/transcriptions/live 发送音频块，收集所有 transcript 的 utterances。"""
    if not websockets:
        raise RuntimeError("深层流水线需要 websockets 库，请安装: pip install websockets")
    chunks = split_audio_into_chunks(audio_path, chunk_seconds)
    if not chunks:
        raise RuntimeError("无法切分音频或音频过短")
    for s in speakers:
        s.setdefault("embedding", [])
    ws_url = base_url.rstrip("/").replace("http://", "ws://").replace("https://", "wss://")
    ws_url = f"{ws_url}/ws/transcriptions/live"
    all_utterances: list[dict] = []
    chunk_offset = 0.0
    async with websockets.connect(ws_url) as ws:
        init_msg = {"type": "init", "language": language or "zh", "refine": refine_on_ws}
        if speakers:
            init_msg["speakers"] = speakers
        await ws.send(json.dumps(init_msg))
        resp = json.loads(await ws.recv())
        if resp.get("type") != "ready":
            raise RuntimeError(f"WebSocket init 失败: {resp}")
        for i, chunk in enumerate(chunks):
            data_b64 = base64.b64encode(chunk).decode()
            await ws.send(json.dumps({"type": "audio", "data": data_b64, "chunk_index": i + 1}))
            while True:
                msg = json.loads(await ws.recv())
                t = msg.get("type")
                if t == "error":
                    raise RuntimeError(msg.get("message", "未知错误"))
                if t == "transcript_raw":
                    continue
                if t == "transcript":
                    utts = msg.get("utterances") or []
                    for u in list(utts):
                        u = dict(u)
                        start = u.get("start", 0)
                        end = u.get("end", 0)
                        u["start"] = chunk_offset + start
                        u["end"] = chunk_offset + end
                        all_utterances.append(u)
                    chunk_offset += chunk_seconds
                    break
        await ws.send(json.dumps({"type": "end"}))
        await ws.recv()
    return all_utterances


def run_live_transcribe(
    audio_path: Path,
    speakers: list[dict],
    language: str,
    base_url: str,
    chunk_seconds: float = 10.0,
    refine_on_ws: bool = False,
) -> list[dict]:
    """
    同步封装：在后台线程中运行 WebSocket 实时转录，返回合并后的 utterances。
    """
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(
                _live_transcribe_async(
                    audio_path, speakers, language, base_url, chunk_seconds, refine_on_ws
                )
            )
        finally:
            loop.close()
    except Exception as e:
        logger.exception("深层流水线 WebSocket 转录失败: %s", e)
        raise
