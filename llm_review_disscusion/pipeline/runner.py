"""
流水线异步执行器：在后台线程中顺序执行 转录→精修→标注→指标→评价，
每步完成后立即写库，支持断点续跑。用户关浏览器/退出登录不影响执行。
每步成功后将 output 同步到中间表（utterances / metrics / eval），便于查询与索引。

工作流程概览：
- 浅层流水线：用户上传音频并点击开始 → start_pipeline_thread(task_id) 启动后台线程
  → run_pipeline 顺序执行步骤 1～5，每步读取上一步 output，调用外部接口，结果写入
  PipelineStepRun.output 并同步到 PipelineStepRunUtterance / Metrics / Eval 等规范表。
- 深层流水线：用户在前端实时录音，转写/精修/标注通过 WebSocket + POST /live-refine-label
  在浏览器侧「边说边出」；run_pipeline 只跑步骤 1～3（转录可离线重放音频）。录音结束后
  前端调用接口传入 labeled_utterances → apply_deep_live_labels_and_run_metrics_eval 将
  标注结果写入步骤 3，再 start_metrics_eval_thread 仅跑步骤 4、5（指标与评价）。
"""
import json
import logging
import threading
from decimal import Decimal
from pathlib import Path

import requests
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from pipeline.models import (
    PipelineTask,
    PipelineStepRun,
    PipelineStepRunChunk,
    PipelineStepRunUtterance,
    PipelineStepRunMetricsSummary,
    PipelineStepRunMetricsParticipant,
    PipelineStepRunMetricsGroup,
    PipelineStepRunEvalGroup,
    PipelineStepRunEvalParticipant,
    PIPELINE_STEP_TRANSCRIBE,
    PIPELINE_STEP_REFINE,
    PIPELINE_STEP_LABEL,
    PIPELINE_STEP_METRICS,
    PIPELINE_STEP_EVALUATION,
)
from pipeline.serializers import get_step_run_output
from pipeline.deep_runner import run_live_transcribe
from school.models import Student, StudentVoiceProfile
from typing import BinaryIO, List, Dict, Any, Final, Optional, Tuple, Union, Set

def _parse_sse_line(line: Union[bytes, str]) -> Optional[Dict[str, Any]]:
    """解析 SSE（Server-Sent Events）单行：data: {...} → 返回 JSON 对象，否则 None。用于转录/精修/标注的流式响应。"""
    if not line:
        return None
    s: str = line.decode("utf-8").strip() if isinstance(line, bytes) else line.strip()
    if not s.startswith("data: "):
        return None
    try:
        return json.loads(s[6:].strip())
    except (json.JSONDecodeError, ValueError):
        return None


def _merge_chunks_to_output(chunks: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    将流式步骤的多个 Chunk（PipelineStepRunChunk.payload）合并成一份 output。
    若有 utterances 列表则全部拼到 merged["utterances"]；其余 key 以最后一块为准。
    用于前端/API 查询某步「完整输出」时，从 chunks 还原为与非流式一致的 output 结构。
    """
    merged = {}
    utterances_acc = []
    for p in chunks:
        if not isinstance(p, dict):
            continue
        if "utterances" in p:
            u = p.get("utterances") or []
            if isinstance(u, list):
                utterances_acc.extend(u)
        else:
            merged = dict(p)
    if utterances_acc:
        merged["utterances"] = utterances_acc
    return merged

logger = logging.getLogger(__name__)

# 当前正在执行的任务：task_id -> Thread，用于避免同一任务被重复启动
_running_tasks = {}
_running_tasks_lock = threading.Lock()


def _base_url() -> str:
    """转录服务根 URL（无末尾斜杠），转录/精修/标注/指标/评价接口均在其下。"""
    return (getattr(settings, "TRANSCRIPTION_SERVICE_URL", None) or "").rstrip("/")


def _ensure_step_runs(task: PipelineTask) -> None:
    """
    确保该任务存在 5 条步骤运行记录（step_order=1～5），缺则创建、状态 pending。
    在 run_pipeline 开头调用，保证后续按 step_order 循环时每条步骤都有对应 StepRun。
    """
    existing = {s.step_order: s for s in task.step_runs.all()}
    for order in (1, 2, 3, 4, 5):
        if order not in existing:
            PipelineStepRun.objects.create(task=task, step_order=order, status="pending")
    task.refresh_from_db()


def _get_speakers_for_task(task: PipelineTask) -> List[Dict[str, Any]]:
    """
    根据 task.student_ids 查询声纹表，返回参与人列表（student_id、name、embedding）。
    用于转录步骤的说话人识别与精修步骤的 allowed_speakers；若某学号无声纹会由调用方校验并报错。
    """
    student_ids: list[str] = list(task.student_ids) if task.student_ids else []
    if not student_ids:
        return []
    profiles = list(
        StudentVoiceProfile.objects.filter(student_id__in=student_ids).select_related("student")
    )
    # 返回学生列表，每个学生包含ID、姓名和embedding
    return [
        {
            "student_id": p.student_id,
            "name": (p.student.student_name or p.student_id) if p.student else p.student_id,
            "embedding": p.embedding if isinstance(p.embedding, list) else (p.embedding or []),
        }
        for p in profiles
    ]

# -------------------------------------------------------------------------------------------------
# 转录步骤，浅层与深层
# -------------------------------------------------------------------------------------------------
def _run_step_transcribe(task: PipelineTask, step_run: PipelineStepRun, base_url: str) -> Dict[str, Any]:
    """
    浅层流水线转录步骤：对音频文件调用转录接口，返回 utterances。
    @param task: PipelineTask 任务对象
    @param step_run: PipelineStepRun 步骤运行对象
    @param base_url: 转录服务URL
    @return: 包含 utterances 的 dict
    """
    # 运行转录步骤
    if not task.audio:
        raise ValueError("任务无音频文件")
    # 获取学生列表和声纹
    speakers: List[Dict[str, Any]] = _get_speakers_for_task(task)
    # 检查学生列表和声纹是否匹配
    if len(speakers) != len(task.student_ids or []):
        missing: Set[str] = set(task.student_ids or []) - {s["student_id"] for s in speakers}
        raise ValueError(f"以下学号无声纹，请先上传声纹：{', '.join(sorted(missing))}")

    # 初始化请求数据，包括语言、学生ID、姓名、embedding
    data: List[Tuple[str, str]] = [("language", task.language or "zh")]
    # 遍历学生列表，添加学生ID、姓名、embedding
    for s in speakers:
        data.append(("student_id", s["student_id"]))
        data.append(("name", s["name"]))
        data.append(("embedding", json.dumps(s["embedding"], ensure_ascii=False)))
    # 是否流式执行
    is_streaming: bool = getattr(task, "is_streaming", False)
    
    # 如果流式执行，则添加流式标志
    if is_streaming:
        data.append(("stream", "true"))
    # 获取音频文件路径
    path: Optional[str] = task.audio.path if hasattr(task.audio, "path") else None
    # 如果音频文件路径存在，则读取音频文件
    if path and Path(path).exists():
        # 打开音频文件
        with open(path, "rb") as f:
            # 创建文件字典
            files: Dict[str, Tuple[str, BinaryIO, str]] = {"audio": (task.audio_filename or "audio.wav", f, "audio/wav")}
            # 构建URL
            url: str = f"{base_url}/transcriptions"
            # 根据流式标志决定是否流式执行,过期时间600秒
            if is_streaming:
                r: requests.Response = requests.post(url, data=data, files=files, timeout=600, stream=True)
            else:
                r: requests.Response = requests.post(url, data=data, files=files, timeout=600)
    
    # 如果音频文件路径不存在，则读取音频文件
    else:
        task.audio.open("rb")
        try:
            audio_bytes = task.audio.read()
        finally:
            task.audio.close()
        if not audio_bytes:
            raise ValueError("音频文件为空或无法读取")
        url: str = f"{base_url}/transcriptions"
        # 根据流式标志决定是否流式执行
        if is_streaming:
            r = requests.post(
                url,
                data=data,
                files={"audio": (task.audio_filename or "audio.wav", audio_bytes, "audio/wav")},
                timeout=600,
                stream=True,
            )
        # 非流式执行
        else:
            r = requests.post(
                url,
                data=data,
                files={"audio": (task.audio_filename or "audio.wav", audio_bytes, "audio/wav")},
                timeout=600,
            )
    # 检查请求是否成功
    # raise_for_status是requests库中的方法，用于检查请求是否成功
    r.raise_for_status()

    # 上面都是请求转录接口，下面是处理转录结果
    
    # 如果用户选了流式执行，则处理流式结果
    if is_streaming:
        # 流式执行结果放在out_utterances列表中
        out_utterances = []
        # 步骤运行块的序号,用于记录步骤运行块的序号
        chunk_order = 0
        # 解析SSE行
        for line in r.iter_lines():
            # 解析SSE行
            obj: Optional[Dict[str, Any]] = _parse_sse_line(line)
            # 如果obj为空，则跳过
            if obj is None:
                continue
            # 检查状态，如果任务完成，则跳过，具体逻辑见fastapi项目
            if obj.get("status") == "done":
                continue
            # 检查类型，如果类型为raw，则跳过，具体逻辑见fastapi项目
            if obj.get("type") == "raw":
                continue
            # 检查类型，如果类型为refined，则添加到输出列表
            if obj.get("type") == "refined":
                # 添加到输出列表
                u = {k: v for k, v in obj.items() if k != "type"}
                out_utterances.append(u)
                # 创建步骤运行块，相当于sql语句中的insert into pipeline_step_run_chunks (step_run_id, chunk_order, payload) values (step_run.id, chunk_order, payload)
                PipelineStepRunChunk.objects.create(
                    # 步骤运行对象
                    step_run=step_run, 
                    # 步骤运行块的序号
                    chunk_order=chunk_order, 
                    # 步骤运行块的payload，相当于sql语句中的payload字段
                    payload={"utterances": [u]}
                )
                # 步骤运行块的序号加1，也就是一个line对应一个步骤运行块
                chunk_order += 1
                continue

            # 如果obj的类型为utterance，则添加到输出列表
            out_utterances.append(obj)
            PipelineStepRunChunk.objects.create(
                step_run=step_run, 
                chunk_order=chunk_order, 
                payload={"utterances": [obj]}
            )
            chunk_order += 1
        # 流式模式下也会返回最终的转录结果
        return {"utterances": out_utterances}

    # 非流式执行，直接返回转录结果
    utterances = r.json().get("utterances", [])
    # 返回输出列表
    return {"utterances": utterances}


def _run_step_transcribe_deep(task: PipelineTask, step_run: PipelineStepRun, base_url: str) -> Dict[str, Any]:
    """
    深层流水线步骤 1：通过 deep_runner.run_live_transcribe 连接 WebSocket /ws/transcriptions/live，
    按块发送音频并收集转录结果，返回整段 utterances。通常在前端「实时录音」时转写已在别处完成，
    此处可用于「用已录好的音频再跑一遍」得到步骤 1 的产出并落库。
    """
    if not task.audio:
        raise ValueError("任务无音频文件")
    path: Optional[str] = task.audio.path if hasattr(task.audio, "path") else None
    temp_path = None
    # 如果音频文件路径不存在，则读取音频文件
    if not path or not Path(path).exists():
        # 打开音频文件
        task.audio.open("rb")
        try:
            # 读取音频文件
            audio_bytes: bytes = task.audio.read()
        finally:
            # 关闭音频文件
            task.audio.close()
        # 如果音频文件为空，则抛出异常
        if not audio_bytes:
            raise ValueError("音频文件为空或无法读取")
        import tempfile
        # 创建临时文件
        f = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        # 写入音频文件
        f.write(audio_bytes)
        f.close()
        # 设置临时文件路径
        temp_path = path = Path(f.name)
    # 如果音频文件路径存在，则设置音频文件路径
    else:
        path = Path(path)
    try:
        # 获取学生列表和声纹
        speakers = _get_speakers_for_task(task)
        # 如果学生列表和声纹不匹配，则抛出异常
        if len(speakers) != len(task.student_ids or []):
            # 获取缺少的学生ID
            missing: Set[str] = set(task.student_ids or []) - {s["student_id"] for s in speakers}
            # 抛出异常
            raise ValueError(f"以下学号无声纹，请先上传声纹：{', '.join(sorted(missing))}")
        # 获取分块秒数
        chunk_seconds = max(0.5, float(getattr(settings, "DEEP_PIPELINE_CHUNK_SECONDS", 10)))
        # 获取是否在WebSocket上精修
        refine_on_ws = bool(getattr(settings, "DEEP_PIPELINE_REFINE_ON_WS", False))
        
        # 运行实时转录
        utterances: List[Dict[str, Any]] = run_live_transcribe(
            path,
            speakers,
            task.language or "zh",
            base_url,
            chunk_seconds=chunk_seconds,
            refine_on_ws=refine_on_ws,
        )
        return {"utterances": utterances}
    finally:
        # 如果临时文件路径存在，则删除临时文件
        if temp_path and temp_path.exists():
            try:
                temp_path.unlink()
            except OSError:
                pass

# -------------------------------------------------------------------------------------------------
# 精修步骤，浅层与深层
# -------------------------------------------------------------------------------------------------

# 浅层精修：与深层共用「合并」逻辑（LLM 或句末标点），供精修前先合并再按窗口送
def _merge_for_refine(utterances: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    精修前的「碎片合并」入口：把按时间块切碎的转写合并成更完整的句子，再交给精修接口。
    @param utterances: List[Dict[str, Any]] 转写列表，其实是上一步的结果
    @return: List[Dict[str, Any]] 合并后的转写列表
    """
    # 如果转写列表为空，则返回空列表
    if not utterances:
        return []
    try:
        # 使用LLM合并转写
        from pipeline.sentence_merge_llm import merge_fragments_with_llm
        # 调用LLM合并转写
        merged: List[Dict[str, Any]] = merge_fragments_with_llm(utterances)
        # 如果合并成功，则返回合并后的转写列表
        if merged:
            return merged
    except Exception:
        pass
    # 如果合并失败，则回退到按句末标点合并
    return _merge_utterances_to_sentences(utterances)

# 浅层精修步骤
def _run_step_refine(task: PipelineTask, step_run: PipelineStepRun, prev_output: Dict[str, Any], base_url: str) -> Dict[str, Any]:
    """
    浅层流水线精修步骤：对「上一步转写」做合并后，按窗口调用精修接口（非实时、整段转写已就绪）。

    与 refine_and_label_chunk 的差异：这里是「整段转写一次性到位」后的批处理，用滑动窗口
    切分 merged 再逐窗请求精修，避免单次请求过长；深度流水线则是「边说边出」，每次传入
    当前已累积的整段，由前端整体替换展示。两者都共用 _merge_for_refine 做精修前合并。
    """
    # 获取上一步的转写
    utterances = prev_output.get("utterances", []) if isinstance(prev_output, dict) else []
    if not utterances:
        return {"utterances": []}

    # 精修前合并：与深度流水线一致
    merged = _merge_for_refine(utterances)
    if not merged:
        return {"utterances": []}

    # 构建精修URL
    url = f"{base_url}/refinements"
    # getattr是Python中的方法，用于获取对象的属性
    is_streaming: bool = getattr(task, "is_streaming", False)
    # 获取学生列表和声纹
    speakers: List[Dict[str, Any]] = _get_speakers_for_task(task)
    # 获取窗口大小，默认20条，这个属性在django的settings.py文件中定义
    window_size: int = max(1, int(getattr(settings, "PIPELINE_REFINE_WINDOW_SIZE", None) or 20))
    # 获取窗口重叠大小，默认0条
    window_overlap: int = max(0, int(getattr(settings, "PIPELINE_REFINE_WINDOW_OVERLAP", None) or 0))
    
    # 按窗口切分 merged，避免单次请求过长；overlap 使相邻窗有重叠，下一窗结果拼接时跳过前 overlap 条以减少重复
    windows = []
    # 初始化窗口起始位置
    start = 0
    # 当窗口起始位置小于合并后的转写列表长度时，继续切分窗口
    while start < len(merged):
        # 计算窗口结束位置
        end = min(start + window_size, len(merged))
        # 将窗口起始位置、窗口结束位置和窗口内的转写列表添加到窗口列表中
        windows.append((start, end, merged[start:end]))
        start = end - window_overlap if window_overlap > 0 and end < len(merged) else end

    # 初始化精修结果列表
    all_refined = []
    # 如果流式执行且窗口数量为1，则使用流式执行
    # 如果窗口长度不为1，则使用非流式执行，因为流式执行只能处理一个窗口
    # 使用窗口本质上是为了综合上下文，便于LLM做精修
    use_streaming: bool = is_streaming and len(windows) == 1
    
    # 遍历窗口列表
    for idx, (w_start, w_end, window_utts) in enumerate(windows):
        # 构建精修请求体
        body = {
            "utterances": window_utts,
            "infer_speakers": True,
            "merge": True,
            "correct_text": True,
            "context_size": 5,
            "stream": use_streaming,
        }
        if speakers:
            body["allowed_speakers"] = [
                {"speaker": s["name"] or s["student_id"], "student_id": s["student_id"]}
                for s in speakers
            ]
        if use_streaming:
            r = requests.post(url, json=body, timeout=600, stream=True)
            r.raise_for_status()
            out_utterances = []
            chunk_order = len(all_refined)
            for line in r.iter_lines():
                obj = _parse_sse_line(line)
                if obj is None:
                    continue
                if obj.get("stage") == "error":
                    raise RuntimeError(obj.get("detail", "refine error"))
                if obj.get("stage") == "utterance":
                    u = obj.get("utterance")
                    if u is not None:
                        out_utterances.append(u)
                        PipelineStepRunChunk.objects.create(
                            step_run=step_run, chunk_order=chunk_order, payload={"utterances": [u]}
                        )
                        chunk_order += 1
                if obj.get("stage") == "done" and "utterances" in obj:
                    out_utterances = obj["utterances"]
                    break
            all_refined.extend(out_utterances)
        else:
            r = requests.post(url, json=body, timeout=600)
            r.raise_for_status()
            out = r.json().get("utterances", [])
            if window_overlap > 0 and idx > 0 and len(out) > window_overlap:
                out = out[window_overlap:]
            all_refined.extend(out)
    # 可选：联网搜索 + 大模型对突兀表述猜测与纠正（深层、浅层统一）
    if getattr(settings, "REFINE_WEB_SEARCH_ENABLED", False):
        try:
            # 导入联网搜索 + 大模型对突兀表述猜测与纠正
            from pipeline.refine_with_web import correct_abrupt_with_web
            # 调用联网搜索 + 大模型对突兀表述猜测与纠正
            all_refined = correct_abrupt_with_web(all_refined)
        except Exception:
            pass
    return {"utterances": all_refined}

# 用于判断一句话是否在语义上结束的标点（中英文常见句末符）
_SENTENCE_END_CHARS = ("。", "？", "！", "?", "!", "；", ";", ".", "…")
# 合并时若两条之间时间间隔超过该阈值（秒），不再合并，避免把中间空语音强行合成一条时间戳
_MERGE_GAP_THRESHOLD_SEC = 1.5


def _merge_utterances_to_sentences(utterances: list) -> list:
    """
    按「句末标点」规则合并碎片，作为 _merge_for_refine 的 LLM 失败时的回退方案。

    规则：从左到右扫描；若当前条 text 不以句末符结尾，就与下一条合并（text 拼接、end 取最后一条），
    直到遇到句末符、列表结束、或与下一条之间存在超过 _MERGE_GAP_THRESHOLD_SEC 的空档（空语音），
    再输出一条。保证输出每条都至少以句末符结尾（或已是最后一条），且不跨大间隔合并。
    """
    if not utterances:
        return []
    merged = []
    i = 0
    while i < len(utterances):
        u = dict(utterances[i]) if isinstance(utterances[i], dict) else {}
        text = (u.get("text") or "").strip()
        start = u.get("start")
        end = u.get("end")
        speaker = u.get("speaker") or ""
        j = i + 1
        # 当前句未以句末符结尾：持续吞并后续条目，直到出现句末符、列表结束、或时间空档过大
        while j < len(utterances) and text and text[-1] not in _SENTENCE_END_CHARS:
            next_u = utterances[j] if isinstance(utterances[j], dict) else {}
            next_start = _float_or_zero(next_u.get("start"))
            end_f = _float_or_zero(end)
            if next_start - end_f > _MERGE_GAP_THRESHOLD_SEC:
                # 中间空语音过长，不合并，避免强行合成一条时间戳
                break
            next_text = (next_u.get("text") or "").strip()
            if next_text:
                text = (text + next_text).strip()
            end = next_u.get("end", end)
            j += 1
        if text:
            merged.append({
                "speaker": speaker,
                "text": text,
                "start": start,
                "end": end,
            })
        i = j
    return merged


def _float_or_zero(x) -> float:
    try:
        return float(x) if x is not None else 0.0
    except (TypeError, ValueError):
        return 0.0


def _durations_to_real_times(durations: list[float], segments: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """
    将按「仅语音时长」分配的 duration 列表映射到真实时间轴。
    segments 为 (start, end) 列表，中间可能有空档；按顺序用 durations 填满各 segment，
    返回每段 duration 对应的 (real_start, real_end)，不占用空档。
    """
    if not durations or not segments:
        return []
    # 过滤掉无效片段
    segs = [(float(s), float(e)) for s, e in segments if (e or 0) > (s or 0)]
    if not segs:
        s0, e0 = _float_or_zero(segments[0][0]), _float_or_zero(segments[0][1])
        return [(s0, e0)] * len(durations)
    out = []
    seg_idx = 0
    pos = segs[0][0]  # 当前在真实时间轴上的位置
    for d in durations:
        if d <= 0:
            out.append((pos, pos))
            continue
        start_t = pos
        remaining = d
        while remaining > 0 and seg_idx < len(segs):
            seg_start, seg_end = segs[seg_idx]
            seg_len = seg_end - seg_start
            if seg_len <= 0:
                seg_idx += 1
                if seg_idx < len(segs):
                    pos = segs[seg_idx][0]
                continue
            # 当前片段内可用长度：从 pos 到 seg_end
            available = seg_end - pos
            use = min(available, remaining)
            pos = pos + use
            remaining -= use
            if pos >= seg_end:
                seg_idx += 1
                if seg_idx < len(segs):
                    pos = segs[seg_idx][0]
        out.append((start_t, pos))
    return out


def _assign_time_to_refined(refined: list, merged: list) -> list:
    """
    为精修结果补全时间戳（start/end）。精修接口通常只返回 text/speaker，不返回时间；
    而前端需要时间用于展示与后续步骤，故用「合并后列表」的时间信息做分配。

    规则：
    - merged：送入精修时的列表，每条带 start/end（合并阶段已避免跨大空档合并）。
    - refined：精修返回的列表，条数可能与 merged 不同（模型可能合并或拆句）。
    - 若 len(refined) == len(merged)：按下标 1:1 沿用 merged 的 start/end。
    - 若条数不等：按每条 refined 的 text 字符数占比分配「仅语音时长」，再在 merged 各段上
      顺序填充得到真实 start/end，不把中间空语音强行合成进时间戳。
    """
    if not refined or not merged:
        return refined
    t0 = _float_or_zero(merged[0].get("start"))
    t1 = _float_or_zero(merged[-1].get("end"))
    out = []
    if len(refined) == len(merged):
        # 条数一致：直接沿用对应合并句的时间
        for i, r in enumerate(refined):
            if not isinstance(r, dict):
                out.append(r)
                continue
            copy = dict(r)
            copy["start"] = merged[i].get("start", t0)
            copy["end"] = merged[i].get("end", t1)
            out.append(copy)
        return out
    total_chars = sum(len(str(r.get("text") or "")) for r in refined)
    if total_chars <= 0:
        for r in refined:
            if isinstance(r, dict):
                copy = dict(r)
                copy["start"] = copy.get("start", t0)
                copy["end"] = copy.get("end", t1)
                out.append(copy)
            else:
                out.append(r)
        return out
    # 用 merged 每条作为一段，总时长仅语音（中间空档不参与分配）
    segments = [
        (_float_or_zero(m.get("start")), _float_or_zero(m.get("end")))
        for m in merged
    ]
    total_duration = sum(max(0, e - s) for s, e in segments)
    if total_duration <= 0:
        for r in refined:
            if isinstance(r, dict):
                copy = dict(r)
                copy["start"] = t0
                copy["end"] = t1
                out.append(copy)
            else:
                out.append(r)
        return out
    durations = [
        total_duration * (len(str(r.get("text") or "")) / total_chars)
        for r in refined
    ]
    real_times = _durations_to_real_times(durations, segments)
    for r, (s, e) in zip(refined, real_times):
        if not isinstance(r, dict):
            out.append(r)
            continue
        copy = dict(r)
        copy["start"] = round(s, 2)
        copy["end"] = round(e, 2)
        out.append(copy)
    return out


def refine_and_label_chunk(utterances: list, speakers: list[dict], base_url: str) -> dict:
    """
    实时深度流水线用：对「当前这一段」转写做精修 + 标注，不落库，直接返回给前端展示。

    调用方（前端）每次传入的是「当前已累积的整段转写」；这里先合并碎片，再精修、分配时间戳、
    可选联网纠错、再标注。返回的 refined/labeled 每条都带 start/end，前端应整体替换展示，
    不要追加，否则会出现同一段话被多次精修导致语义重叠。

    流程概览：合并碎片 → 请求精修接口 → 为精修结果分配时间戳 → 可选联网纠错 → 请求标注接口 → 返回。
    """
    if not utterances:
        return {"refined": [], "labeled": []}
    # 1. 精修前合并：LLM 或句末标点，得到语义更完整的句子列表（仍带 start/end）
    utterances = _merge_for_refine(utterances)
    if not utterances:
        return {"refined": [], "labeled": []}
    url_refine = f"{base_url}/refinements"
    body = {
        "utterances": utterances,
        "infer_speakers": True,
        "merge": True,
        "correct_text": True,
        "context_size": 5,
        "stream": False,
    }
    if speakers:
        body["allowed_speakers"] = [
            {"speaker": s.get("name") or s.get("student_id", ""), "student_id": s.get("student_id", "")}
            for s in speakers
        ]
    r = requests.post(url_refine, json=body, timeout=120)
    r.raise_for_status()
    refined = r.json().get("utterances", [])
    if not refined:
        return {"refined": [], "labeled": []}
    # 2. 精修接口一般不返回时间；用合并列表的时间按比例分配给精修结果，供前端展示
    refined = _assign_time_to_refined(refined, utterances)
    # 3. 可选：联网搜索 + 大模型纠正明显错误（correct_abrupt_with_web 会保留 start/end）
    if getattr(settings, "REFINE_WEB_SEARCH_ENABLED", False):
        try:
            from pipeline.refine_with_web import correct_abrupt_with_web
            refined = correct_abrupt_with_web(refined)
        except Exception:
            pass
    # 4. 标注：对精修后的每条做认知层级等标注，结果与 refined 逐条对应
    url_label = f"{base_url}/labels"
    payload = [{"text": u.get("text", ""), "speaker": u.get("speaker", "")} for u in refined]
    r2 = requests.post(
        url_label,
        json={"utterances": payload, "context_window": 3, "stream": False},
        timeout=120,
    )
    r2.raise_for_status()
    labels_list = r2.json().get("utterances", [])
    labeled = []
    for i, u in enumerate(refined):
        m = dict(u)
        if i < len(labels_list):
            m["label"] = labels_list[i].get("label")
            m["reason"] = labels_list[i].get("reason")
        labeled.append(m)
    return {"refined": refined, "labeled": labeled}


# -------------------------------------------------------------------------------------------------
# 标注步骤（步骤 3）：对上一步精修/转写结果做认知层级等标注
# -------------------------------------------------------------------------------------------------
def _run_step_label(task, step_run, prev_output, base_url):
    """
    浅层流水线标注步骤：输入为步骤 2 精修后的 utterances，调用 /labels 接口为每句打 label/reason，
    流式时逐条写 Chunk 并最后合并；非流式直接返回带 label/reason 的 utterances。
    """
    utterances = prev_output.get("utterances", []) if isinstance(prev_output, dict) else []
    if not utterances:
        return {"utterances": []}
    url = f"{base_url}/labels"
    payload = [{"text": u.get("text", ""), "speaker": u.get("speaker", "")} for u in utterances]
    is_streaming = getattr(task, "is_streaming", False)
    if is_streaming:
        r = requests.post(
            url,
            json={"utterances": payload, "context_window": 3, "stream": True},
            timeout=300,
            stream=True,
        )
        r.raise_for_status()
        result_list = []
        chunk_order = 0
        for line in r.iter_lines():
            obj = _parse_sse_line(line)
            if obj is None:
                continue
            if obj.get("done"):
                break
            if "error" in obj:
                raise RuntimeError(obj.get("error", "label error"))
            if "utterance" in obj:
                u = obj["utterance"]
                result_list.append(u)
                PipelineStepRunChunk.objects.create(
                    step_run=step_run, chunk_order=chunk_order, payload={"utterances": [u]}
                )
                chunk_order += 1
        result = []
        for i, u in enumerate(utterances):
            m = dict(u)
            if i < len(result_list) and isinstance(result_list[i], dict):
                m["label"] = result_list[i].get("label")
                m["reason"] = result_list[i].get("reason")
            result.append(m)
        return {"utterances": result}
    r = requests.post(
        url,
        json={"utterances": payload, "context_window": 3, "stream": False},
        timeout=300,
    )
    r.raise_for_status()
    labels_list = r.json().get("utterances", [])
    merged = []
    for i, u in enumerate(utterances):
        m = dict(u)
        if i < len(labels_list):
            m["label"] = labels_list[i].get("label")
            m["reason"] = labels_list[i].get("reason")
        merged.append(m)
    return {"utterances": merged}


# -------------------------------------------------------------------------------------------------
# 指标步骤（步骤 4）：基于标注后的 utterances 算讨论与参与者的各项指标
# -------------------------------------------------------------------------------------------------
def _run_step_metrics(task: PipelineTask, step_run: PipelineStepRun, prev_output: dict, base_url: str) -> dict:
    """
    步骤 4 指标：将步骤 3 的 utterances（含 label）发给 /metrics，返回 summary（整体）、
    participants（每人 surface/cognitive/entropy）、group（小组层面）。供 _sync_step_output_to_normalized_tables 写入 MetricsSummary / MetricsParticipant / MetricsGroup。
    """
    utterances = prev_output.get("utterances", []) if isinstance(prev_output, dict) else []
    if not utterances:
        return {
            "summary": {"total_utterances": 0, "total_participants": 0},
            "participants": [],
            "group": {"total_utterances": 0, "total_labeled": 0, "entropy_raw": 0, "entropy_normalized": 0, "label_counts": {}},
        }
    url = f"{base_url}/metrics"
    r = requests.post(url, json={"utterances": utterances}, timeout=60)
    r.raise_for_status()
    return r.json()


# -------------------------------------------------------------------------------------------------
# 评价步骤（步骤 5）：基于步骤 4 的指标数据生成小组评价与每人评价/建议
# -------------------------------------------------------------------------------------------------
def _run_step_evaluation(task, step_run, prev_output, base_url):
    """
    步骤 5 评价：将步骤 4 的 metrics 发给 /evaluation，返回 group_evaluation 与
    participants_evaluation（每人 evaluation、suggestion）。无发言时直接返回占位文案。
    """
    metrics_data = prev_output if isinstance(prev_output, dict) else {}
    total = (metrics_data.get("summary") or {}).get("total_utterances", 0)
    if not metrics_data or total == 0:
        return {"group_evaluation": "无发言内容，未生成评价。"}
    url = f"{base_url}/evaluation"
    r = requests.post(url, json={"metrics": metrics_data}, timeout=120)
    r.raise_for_status()
    return r.json()


# -------------------------------------------------------------------------------------------------
# 步骤输出同步与清理：将每步的 output 写入规范表，便于查询与展示
# -------------------------------------------------------------------------------------------------
def _sync_step_output_to_normalized_tables(step_run, output, step_order):
    """
    将本步 output 同步到「规范表」：步骤 1/2/3 写 PipelineStepRunUtterance（先删后插）；
    步骤 4 写 MetricsSummary / MetricsParticipant / MetricsGroup；步骤 5 写 EvalGroup / EvalParticipant。
    这样前端和 API 既可读 step_run.output，也可直接查规范表做列表/筛选。
    """
    if not output or not isinstance(output, dict):
        return
    if step_order in (PIPELINE_STEP_TRANSCRIBE, PIPELINE_STEP_REFINE, PIPELINE_STEP_LABEL):
        utterances = output.get("utterances") or []
        if not isinstance(utterances, list):
            return
        step_run.utterances.all().delete()
        for i, u in enumerate(utterances):
            if not isinstance(u, dict):
                continue
            step_run.utterances.create(
                utterance_order=i,
                start=Decimal(str(u.get("start") or 0)),
                end=Decimal(str(u.get("end") or 0)),
                speaker=str(u.get("speaker") or "")[:128],
                student_id=str(u.get("student_id") or "")[:64],
                text=str(u.get("text") or ""),
                label=str(u.get("label") or "")[:16],
                reason=str(u.get("reason") or ""),
            )
        return
    if step_order == PIPELINE_STEP_METRICS:
        summary = output.get("summary") or {}
        participants = output.get("participants") or []
        group = output.get("group") or {}
        PipelineStepRunMetricsSummary.objects.filter(step_run=step_run).delete()
        PipelineStepRunMetricsParticipant.objects.filter(step_run=step_run).delete()
        PipelineStepRunMetricsGroup.objects.filter(step_run=step_run).delete()
        PipelineStepRunMetricsSummary.objects.create(
            step_run=step_run,
            total_utterances=int(summary.get("total_utterances") or 0),
            total_participants=int(summary.get("total_participants") or 0),
        )
        for i, p in enumerate(participants):
            if not isinstance(p, dict):
                continue
            surf = p.get("surface") or {}
            cog = p.get("cognitive") or {}
            ent = p.get("entropy") or {}
            PipelineStepRunMetricsParticipant.objects.create(
                step_run=step_run,
                participant_order=i,
                speaker=str(p.get("speaker") or "")[:128],
                student_id=str(p.get("student_id") or "")[:64],
                utterance_count=int(surf.get("utterance_count") or 0),
                frequency_ratio=Decimal(str(surf.get("frequency_ratio") or 0)),
                total_duration_sec=Decimal(str(surf.get("total_duration_sec") or 0)),
                avg_duration_sec=Decimal(str(surf.get("avg_duration_sec") or 0)),
                total_chars=int(surf.get("total_chars") or 0),
                speech_rate_chars_per_sec=Decimal(str(surf.get("speech_rate_chars_per_sec") or 0)),
                labeled_count=int(cog.get("labeled_count") or 0),
                BE=Decimal(str(cog.get("BE") or 0)),
                CDI=Decimal(str(cog.get("CDI") or 0)),
                IDI=Decimal(str(cog.get("IDI") or 0)),
                MDI=Decimal(str(cog.get("MDI") or 0)),
                KCI=Decimal(str(cog.get("KCI") or 0)),
                CCI=Decimal(str(cog.get("CCI") or 0)),
                entropy_raw=Decimal(str(ent.get("H_raw") or 0)),
                entropy_normalized=Decimal(str(ent.get("H_normalized") or 0)),
                label_counts=dict(cog.get("label_counts")) if isinstance(cog.get("label_counts"), dict) else {},
            )
        PipelineStepRunMetricsGroup.objects.create(
            step_run=step_run,
            total_utterances=int(group.get("total_utterances") or 0),
            total_labeled=int(group.get("total_labeled") or 0),
            entropy_raw=Decimal(str(group.get("entropy_raw") or 0)),
            entropy_normalized=Decimal(str(group.get("entropy_normalized") or 0)),
            label_counts=dict(group.get("label_counts")) if isinstance(group.get("label_counts"), dict) else {},
        )
        return
    if step_order == PIPELINE_STEP_EVALUATION:
        PipelineStepRunEvalGroup.objects.filter(step_run=step_run).delete()
        PipelineStepRunEvalParticipant.objects.filter(step_run=step_run).delete()
        PipelineStepRunEvalGroup.objects.create(
            step_run=step_run,
            group_evaluation=str(output.get("group_evaluation") or ""),
        )
        for i, pe in enumerate(output.get("participants_evaluation") or []):
            if not isinstance(pe, dict):
                continue
            PipelineStepRunEvalParticipant.objects.create(
                step_run=step_run,
                participant_order=i,
                speaker=str(pe.get("speaker") or "")[:128],
                student_id=str(pe.get("student_id") or "")[:64],
                evaluation=str(pe.get("evaluation") or ""),
                suggestion=str(pe.get("suggestion") or ""),
            )


def _clear_step_run_partial_data(step_run, step_order):
    """
    重跑本步前先清理本步产生的「部分数据」：chunks 必删；若为 1/2/3 步则删 utterances，
    4 步删 Metrics*，5 步删 Eval*。不删 step_run 本身，也不动 output（由后续写入覆盖）。
    """
    step_run.chunks.all().delete()
    if step_order in (PIPELINE_STEP_TRANSCRIBE, PIPELINE_STEP_REFINE, PIPELINE_STEP_LABEL):
        step_run.utterances.all().delete()
    elif step_order == PIPELINE_STEP_METRICS:
        PipelineStepRunMetricsSummary.objects.filter(step_run=step_run).delete()
        PipelineStepRunMetricsParticipant.objects.filter(step_run=step_run).delete()
        PipelineStepRunMetricsGroup.objects.filter(step_run=step_run).delete()
    elif step_order == PIPELINE_STEP_EVALUATION:
        PipelineStepRunEvalGroup.objects.filter(step_run=step_run).delete()
        PipelineStepRunEvalParticipant.objects.filter(step_run=step_run).delete()


def apply_deep_live_labels_and_run_metrics_eval(task_id: str, labeled_utterances: list) -> None:
    """
    深层流水线「录音结束」后的收尾：前端在实时阶段已拿到精修+标注结果，这里把 labeled_utterances
    写入步骤 3 的规范表，并把步骤 1/2/3 状态置为 success（不实际再跑转写/精修/标注），
    然后启动后台线程仅执行步骤 4（指标）与步骤 5（评价）。由 start_deep_live_finish_thread 在后台调用。
    """
    try:
        task = PipelineTask.objects.get(id=task_id)
    except PipelineTask.DoesNotExist:
        logger.warning("流水线任务不存在: %s", task_id)
        return
    if not getattr(task, "is_deep_pipeline", False):
        logger.warning("任务 %s 非深层流水线，不适用 apply_deep_live_labels", task_id)
        return
    if not labeled_utterances or not isinstance(labeled_utterances, list):
        logger.warning("任务 %s 无有效 labeled_utterances，跳过", task_id)
        return

    _ensure_step_runs(task)
    step_runs = {s.step_order: s for s in task.step_runs.all().order_by("step_order")}
    now = timezone.now()
    for step_order in (PIPELINE_STEP_TRANSCRIBE, PIPELINE_STEP_REFINE, PIPELINE_STEP_LABEL):
        step_run = step_runs.get(step_order)
        if not step_run:
            continue
        with transaction.atomic():
            _clear_step_run_partial_data(step_run, step_order)
            step_run.status = "success"
            step_run.started_at = step_run.started_at or now
            step_run.finished_at = now
            step_run.error_message = ""
            step_run.save(update_fields=["status", "started_at", "finished_at", "error_message"])
        if step_order == PIPELINE_STEP_LABEL:
            normalized = []
            for u in labeled_utterances:
                if not isinstance(u, dict):
                    continue
                normalized.append({
                    "start": u.get("start", 0),
                    "end": u.get("end", 0),
                    "speaker": str(u.get("speaker") or ""),
                    "student_id": str(u.get("student_id") or u.get("speaker") or "")[:64],
                    "text": str(u.get("text") or ""),
                    "label": str(u.get("label") or "")[:16],
                    "reason": str(u.get("reason") or ""),
                })
            if normalized:
                _sync_step_output_to_normalized_tables(step_run, {"utterances": normalized}, step_order)
    task.status = "running"
    task.current_step = PIPELINE_STEP_LABEL
    task.save(update_fields=["status", "current_step", "updated_at"])
    logger.info("任务 %s 已写入实时标注结果，仅执行指标与评价", task_id)
    start_metrics_eval_thread(task_id)


def start_deep_live_finish_thread(task_id: str, labeled_utterances: list) -> bool:
    """
    在后台线程中执行 apply_deep_live_labels_and_run_metrics_eval（写步骤 3 + 仅跑 4、5）。
    返回 True 表示已启动线程。注意：本线程不写入 _running_tasks[task_id]，以便内部的
    start_metrics_eval_thread 能正常把「仅跑指标与评价」的线程登记到 _running_tasks，避免重复启动检测误判。
    """
    with _running_tasks_lock:
        if task_id in _running_tasks and _running_tasks[task_id].is_alive():
            return False
        def _run():
            apply_deep_live_labels_and_run_metrics_eval(task_id, labeled_utterances)
        t = threading.Thread(target=_run, daemon=False)
        t.start()
    return True


def run_pipeline(task_id: str) -> None:
    """
    流水线主循环：在后台线程中执行。确保 5 条 StepRun 存在后，按 step_order 顺序执行；
    每步使用上一步的 output（prev_output），成功后同步到规范表并更新 task.current_step。
    浅层跑 1～5；深层只跑 1～3（转录可离线重放），步骤 4、5 由录音结束后 start_deep_live_finish_thread 触发。
    """
    base_url = _base_url()
    if not base_url:
        logger.error("TRANSCRIPTION_SERVICE_URL 未配置，流水线无法执行")
        return

    try:
        task = PipelineTask.objects.get(id=task_id)
    except PipelineTask.DoesNotExist:
        logger.warning("流水线任务不存在: %s", task_id)
        return

    if task.status not in ("pending", "running", "failed"):
        logger.info("任务 %s 状态为 %s，跳过执行", task_id, task.status)
        return

    _ensure_step_runs(task)
    task.status = "running"
    task.error_message = ""
    task.save(update_fields=["status", "error_message", "updated_at"])

    step_runs = {s.step_order: s for s in task.step_runs.all().order_by("step_order")}
    prev_output = None
    is_deep = getattr(task, "is_deep_pipeline", False)
    # 深层：只执行 1～3；步骤 4、5 在用户终止录音后由 apply_deep_live_labels_and_run_metrics_eval 触发
    steps_to_run = (1, 2, 3) if is_deep else (1, 2, 3, 4, 5)

    for step_order in steps_to_run:
        step_run = step_runs.get(step_order)
        if not step_run:
            continue
        # 该步已成功：只更新 prev_output 与 current_step，供下一步使用，不重跑
        if step_run.status == "success":
            prev_output = get_step_run_output(step_run) or step_run.output
            task.current_step = step_order
            task.save(update_fields=["current_step", "updated_at"])
            logger.info("任务 %s 步骤 %s 已成功，跳过", task_id, step_order)
            continue

        # 本步待执行或曾失败：清空本步 chunks/utterances/metrics/eval，标记为 running，再执行
        with transaction.atomic():
            _clear_step_run_partial_data(step_run, step_order)
            step_run.status = "running"
            step_run.started_at = timezone.now()
            step_run.error_message = ""
            step_run.save(update_fields=["status", "started_at", "error_message"])

        try:
            if step_order == PIPELINE_STEP_TRANSCRIBE:
                if is_deep:
                    output = _run_step_transcribe_deep(task, step_run, base_url)
                else:
                    output = _run_step_transcribe(task, step_run, base_url)
            elif step_order == PIPELINE_STEP_REFINE:
                output = _run_step_refine(task, step_run, prev_output, base_url)
            elif step_order == PIPELINE_STEP_LABEL:
                output = _run_step_label(task, step_run, prev_output, base_url)
            elif step_order == PIPELINE_STEP_METRICS:
                output = _run_step_metrics(task, step_run, prev_output, base_url)
            elif step_order == PIPELINE_STEP_EVALUATION:
                output = _run_step_evaluation(task, step_run, prev_output, base_url)
            else:
                raise ValueError(f"未知步骤: {step_order}")

            # 本步成功：同步 output 到规范表，更新 step_run 状态与 finished_at，并更新 prev_output 供下一步使用
            with transaction.atomic():
                _sync_step_output_to_normalized_tables(step_run, output, step_order)
                step_run.status = "success"
                step_run.output = None
                step_run.finished_at = timezone.now()
                step_run.save(update_fields=["status", "output", "finished_at"])
            prev_output = output
            task.current_step = step_order
            task.save(update_fields=["current_step", "updated_at"])
            logger.info("任务 %s 步骤 %s 完成", task_id, step_order)

        except Exception as e:
            err_msg = str(e)
            logger.exception("任务 %s 步骤 %s 失败: %s", task_id, step_order, err_msg)
            step_run.status = "failed"
            step_run.error_message = err_msg
            step_run.finished_at = timezone.now()
            step_run.save(update_fields=["status", "error_message", "finished_at"])
            task.status = "failed"
            task.error_message = err_msg
            task.save(update_fields=["status", "error_message", "updated_at"])
            return

    # 深层流水线：此处只跑完了 1～3，步骤 4、5 标记为 skipped，等用户终止录音后由 start_deep_live_finish_thread 补跑
    if is_deep:
        for step_order in (PIPELINE_STEP_METRICS, PIPELINE_STEP_EVALUATION):
            sr = step_runs.get(step_order)
            if sr and sr.status == "pending":
                with transaction.atomic():
                    sr.status = "skipped"
                    sr.save(update_fields=["status"])
        logger.info("任务 %s 深层流水线完成（步骤 4、5 已跳过，可录制结束后单独跑指标与评价）", task_id)
    else:
        logger.info("任务 %s 流水线全部完成", task_id)
    task.status = "completed"
    task.save(update_fields=["status", "updated_at"])


def start_pipeline_thread(task_id: str) -> bool:
    """在后台线程中执行 run_pipeline(task_id)。同一 task_id 若已在跑则不再启动。返回是否成功启动。"""
    with _running_tasks_lock:
        if task_id in _running_tasks and _running_tasks[task_id].is_alive():
            return False
        t = threading.Thread(target=run_pipeline, args=(task_id,), daemon=False)
        _running_tasks[task_id] = t
        t.start()
    return True


def run_pipeline_metrics_eval_only(task_id: str) -> None:
    """
    仅运行步骤 4（指标）与步骤 5（评价）。用于深层流水线：录音结束后已将标注结果写入步骤 3，
    此处读取步骤 3 的 output 作为 prev_output，顺序执行 4、5 并同步到规范表。由 start_metrics_eval_thread 在后台调用。
    """
    base_url = _base_url()
    if not base_url:
        logger.error("TRANSCRIPTION_SERVICE_URL 未配置")
        return
    try:
        task = PipelineTask.objects.get(id=task_id)
    except PipelineTask.DoesNotExist:
        logger.warning("流水线任务不存在: %s", task_id)
        return
    step_runs = {s.step_order: s for s in task.step_runs.all().order_by("step_order")}
    step3 = step_runs.get(PIPELINE_STEP_LABEL)
    step4 = step_runs.get(PIPELINE_STEP_METRICS)
    step5 = step_runs.get(PIPELINE_STEP_EVALUATION)
    if not step3 or step3.status != "success":
        raise ValueError("请先完成标注步骤（步骤 3）")
    prev_output = get_step_run_output(step3)
    if not prev_output or not (prev_output.get("utterances")):
        raise ValueError("标注步骤无有效输出")
    task.status = "running"
    task.save(update_fields=["status", "updated_at"])
    # 顺序执行步骤 4、5，每步用上一步输出；与 run_pipeline 中 1～5 的循环逻辑一致
    for step_order in (PIPELINE_STEP_METRICS, PIPELINE_STEP_EVALUATION):
        step_run = step_runs.get(step_order)
        if not step_run:
            continue
        with transaction.atomic():
            _clear_step_run_partial_data(step_run, step_order)
            step_run.status = "running"
            step_run.started_at = timezone.now()
            step_run.error_message = ""
            step_run.save(update_fields=["status", "started_at", "error_message"])
        try:
            if step_order == PIPELINE_STEP_METRICS:
                output = _run_step_metrics(task, step_run, prev_output, base_url)
            else:
                output = _run_step_evaluation(task, step_run, prev_output, base_url)
            with transaction.atomic():
                _sync_step_output_to_normalized_tables(step_run, output, step_order)
                step_run.status = "success"
                step_run.output = None
                step_run.finished_at = timezone.now()
                step_run.save(update_fields=["status", "output", "finished_at"])
            prev_output = output
            task.current_step = step_order
            task.save(update_fields=["current_step", "updated_at"])
            logger.info("任务 %s 步骤 %s 完成", task_id, step_order)
        except Exception as e:
            err_msg = str(e)
            logger.exception("任务 %s 步骤 %s 失败: %s", task_id, step_order, err_msg)
            step_run.status = "failed"
            step_run.error_message = err_msg
            step_run.finished_at = timezone.now()
            step_run.save(update_fields=["status", "error_message", "finished_at"])
            task.status = "failed"
            task.error_message = err_msg
            task.save(update_fields=["status", "error_message", "updated_at"])
            return
    task.status = "completed"
    task.save(update_fields=["status", "updated_at"])
    logger.info("任务 %s 指标与评价已完成", task_id)


def start_metrics_eval_thread(task_id: str) -> bool:
    """在后台线程中执行 run_pipeline_metrics_eval_only(task_id)。同一 task_id 若已有线程在跑则不再启动。返回是否成功启动。"""
    with _running_tasks_lock:
        if task_id in _running_tasks and _running_tasks[task_id].is_alive():
            return False
        t = threading.Thread(target=run_pipeline_metrics_eval_only, args=(task_id,), daemon=False)
        _running_tasks[task_id] = t
        t.start()
    return True
