"""
流水线异步执行器：在后台线程中顺序执行 转录→精修→标注→指标→评价，
每步完成后立即写库，支持断点续跑。用户关浏览器/退出登录不影响执行。
每步成功后将 output 同步到中间表（utterances / metrics / eval），便于查询与索引。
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


def _parse_sse_line(line: bytes | str) -> dict | None:
    # 解析SSE行，返回JSON对象或None
    if not line:
        return None
    s: str = line.decode("utf-8").strip() if isinstance(line, bytes) else line.strip()
    if not s.startswith("data: "):
        return None
    try:
        return json.loads(s[6:].strip())
    except (json.JSONDecodeError, ValueError):
        return None


def _merge_chunks_to_output(chunks):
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

_running_tasks = {}
_running_tasks_lock = threading.Lock()


def _base_url():
    # 获取转录服务URL，去掉末尾的斜杠
    return (getattr(settings, "TRANSCRIPTION_SERVICE_URL", None) or "").rstrip("/")


def _ensure_step_runs(task: PipelineTask) -> None:
    # 确保任务有5个步骤的运行记录
    existing = {s.step_order: s for s in task.step_runs.all()}
    for order in (1, 2, 3, 4, 5):
        if order not in existing:
            PipelineStepRun.objects.create(task=task, step_order=order, status="pending")  # 创建步骤运行记录
    task.refresh_from_db()  # 刷新任务对象，确保获取最新的状态


def _get_speakers_for_task(task) -> list[dict]:
    # 获取任务的学生列表，返回学生ID、姓名和embedding
    student_ids: list[str] = list(task.student_ids) if task.student_ids else []
    if not student_ids:
        return []
    profiles = list(
        StudentVoiceProfile.objects.filter(student_id__in=student_ids).select_related("student")
    )
    return [
        {
            "student_id": p.student_id,
            "name": (p.student.student_name or p.student_id) if p.student else p.student_id,
            "embedding": p.embedding if isinstance(p.embedding, list) else (p.embedding or []),
        }
        for p in profiles
    ]


def _run_step_transcribe(task, step_run, base_url):
    # 运行转录步骤
    if not task.audio:
        raise ValueError("任务无音频文件")
    speakers = _get_speakers_for_task(task)
    # 检查学生列表和声纹是否匹配
    if len(speakers) != len(task.student_ids or []):
        missing = set(task.student_ids or []) - {s["student_id"] for s in speakers}
        raise ValueError(f"以下学号无声纹，请先上传声纹：{', '.join(sorted(missing))}")

    data = [("language", task.language or "zh")]
    for s in speakers:
        data.append(("student_id", s["student_id"]))
        data.append(("name", s["name"]))
        data.append(("embedding", json.dumps(s["embedding"], ensure_ascii=False)))
    is_streaming = getattr(task, "is_streaming", False)
    if is_streaming:
        data.append(("stream", "true"))

    path = task.audio.path if hasattr(task.audio, "path") else None
    if path and Path(path).exists():
        with open(path, "rb") as f:
            files = {"audio": (task.audio_filename or "audio.wav", f, "audio/wav")}
            url = f"{base_url}/transcriptions"
            if is_streaming:
                r = requests.post(url, data=data, files=files, timeout=600, stream=True)
            else:
                r = requests.post(url, data=data, files=files, timeout=600)
    else:
        task.audio.open("rb")
        try:
            audio_bytes = task.audio.read()
        finally:
            task.audio.close()
        if not audio_bytes:
            raise ValueError("音频文件为空或无法读取")
        url = f"{base_url}/transcriptions"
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

    if is_streaming:
        # 流式执行
        out_utterances = []
        chunk_order = 0
        # 解析SSE行
        for line in r.iter_lines():
            # 解析SSE行
            obj = _parse_sse_line(line)
            if obj is None:
                continue
            # 检查状态，如果任务完成，则跳过
            if obj.get("status") == "done":
                continue
            # 检查类型，如果类型为raw，则跳过
            if obj.get("type") == "raw":
                continue
            # 检查类型，如果类型为refined，则添加到输出列表
            if obj.get("type") == "refined":
                # 添加到输出列表
                u = {k: v for k, v in obj.items() if k != "type"}
                out_utterances.append(u)
                # 创建步骤运行块
                PipelineStepRunChunk.objects.create(
                    step_run=step_run, chunk_order=chunk_order, payload={"utterances": [u]}
                )
                chunk_order += 1
                continue
            out_utterances.append(obj)
            PipelineStepRunChunk.objects.create(
                step_run=step_run, chunk_order=chunk_order, payload={"utterances": [obj]}
            )
            chunk_order += 1
        return {"utterances": out_utterances}

    # 非流式执行
    utterances = r.json().get("utterances", [])
    # 返回输出列表
    return {"utterances": utterances}


def _run_step_transcribe_deep(task: PipelineTask, step_run: PipelineStepRun, base_url: str) -> dict:
    """深层流水线：通过 WebSocket /ws/transcriptions/live 实时转录，返回 utterances。"""
    if not task.audio:
        raise ValueError("任务无音频文件")
    path = task.audio.path if hasattr(task.audio, "path") else None
    temp_path = None
    if not path or not Path(path).exists():
        task.audio.open("rb")
        try:
            audio_bytes = task.audio.read()
        finally:
            task.audio.close()
        if not audio_bytes:
            raise ValueError("音频文件为空或无法读取")
        import tempfile
        f = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        f.write(audio_bytes)
        f.close()
        temp_path = path = Path(f.name)
    else:
        path = Path(path)
    try:
        speakers = _get_speakers_for_task(task)
        if len(speakers) != len(task.student_ids or []):
            missing = set(task.student_ids or []) - {s["student_id"] for s in speakers}
            raise ValueError(f"以下学号无声纹，请先上传声纹：{', '.join(sorted(missing))}")
        chunk_seconds = max(0.5, float(getattr(settings, "DEEP_PIPELINE_CHUNK_SECONDS", 10)))
        refine_on_ws = bool(getattr(settings, "DEEP_PIPELINE_REFINE_ON_WS", False))
        utterances = run_live_transcribe(
            path,
            speakers,
            task.language or "zh",
            base_url,
            chunk_seconds=chunk_seconds,
            refine_on_ws=refine_on_ws,
        )
        return {"utterances": utterances}
    finally:
        if temp_path and temp_path.exists():
            try:
                temp_path.unlink()
            except OSError:
                pass


# 运行精修步骤
def _run_step_refine(task, step_run, prev_output, base_url):
    # 获取上一步的输出
    utterances = prev_output.get("utterances", []) if isinstance(prev_output, dict) else []
    # 检查上一步是否有输出
    if not utterances:
        raise ValueError("上一步无 utterances")
    # 获取精修服务URL
    url = f"{base_url}/refinements"
    is_streaming = getattr(task, "is_streaming", False)
    body = {
        "utterances": utterances,
        "infer_speakers": True,
        "merge": True,
        "correct_text": True,
        "context_size": 5,
        "stream": is_streaming,
    }
    speakers = _get_speakers_for_task(task)
    if speakers:
        body["allowed_speakers"] = [
            {"speaker": s["name"] or s["student_id"], "student_id": s["student_id"]}
            for s in speakers
        ]
    if is_streaming:
        r = requests.post(url, json=body, timeout=600, stream=True)
        r.raise_for_status()
        out_utterances = []
        chunk_order = 0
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
        return {"utterances": out_utterances}
    r = requests.post(url, json=body, timeout=600)
    r.raise_for_status()
    out = r.json().get("utterances", [])
    return {"utterances": out}

def refine_and_label_chunk(utterances: list, speakers: list[dict], base_url: str) -> dict:
    """
    对一段 utterances 调用精修+标注（不写库），用于实时深层流水线「边说边出」。
    返回 {"refined": [...], "labeled": [...]}，labeled 为精修结果并带 label/reason。
    """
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


# 运行标注步骤
def _run_step_label(task, step_run, prev_output, base_url):
    # 获取上一步的输出
    utterances = prev_output.get("utterances", []) if isinstance(prev_output, dict) else []
    # 检查上一步是否有输出
    if not utterances:
        raise ValueError("上一步无 utterances")
    url = f"{base_url}/labels"
    # 构建payload
    payload = [{"text": u.get("text", ""), "speaker": u.get("speaker", "")} for u in utterances]
    is_streaming = getattr(task, "is_streaming", False)
    if is_streaming:
        # 流式执行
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

# 运行指标步骤
def _run_step_metrics(task: PipelineTask, step_run: PipelineStepRun, prev_output: dict, base_url: str) -> dict:
    # 获取上一步的输出
    utterances = prev_output.get("utterances", []) if isinstance(prev_output, dict) else []
    # 检查上一步是否有输出
    if not utterances:
        raise ValueError("上一步无 utterances")
    # 获取指标服务URL
    url = f"{base_url}/metrics"
    # 发送请求，过期时间为60秒
    r = requests.post(url, json={"utterances": utterances}, timeout=60)
    r.raise_for_status()
    return r.json()

# 运行评价步骤
def _run_step_evaluation(task, step_run, prev_output, base_url):
    # 获取上一步的输出
    metrics_data = prev_output if isinstance(prev_output, dict) else {}
    # 检查上一步是否有输出
    if not metrics_data:
        raise ValueError("上一步无 metrics 结果")
    url = f"{base_url}/evaluation"
    # 发送请求，过期时间为120秒
    r = requests.post(url, json={"metrics": metrics_data}, timeout=120)
    r.raise_for_status()
    return r.json()

# 同步步骤输出到规范化表
def _sync_step_output_to_normalized_tables(step_run, output, step_order):
    # 检查输出是否为空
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

# 清除步骤运行部分数据
def _clear_step_run_partial_data(step_run, step_order):
    # 删除步骤运行块
    step_run.chunks.all().delete()
    # 删除步骤运行utterances
    if step_order in (PIPELINE_STEP_TRANSCRIBE, PIPELINE_STEP_REFINE, PIPELINE_STEP_LABEL):
        step_run.utterances.all().delete()
    elif step_order == PIPELINE_STEP_METRICS:
        PipelineStepRunMetricsSummary.objects.filter(step_run=step_run).delete()
        PipelineStepRunMetricsParticipant.objects.filter(step_run=step_run).delete()
        PipelineStepRunMetricsGroup.objects.filter(step_run=step_run).delete()
    elif step_order == PIPELINE_STEP_EVALUATION:
        PipelineStepRunEvalGroup.objects.filter(step_run=step_run).delete()
        PipelineStepRunEvalParticipant.objects.filter(step_run=step_run).delete()


def run_pipeline(task_id: str) -> None:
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
    steps_to_run = (1, 2, 3) if is_deep else (1, 2, 3, 4, 5)

    for step_order in steps_to_run:
        step_run = step_runs.get(step_order)
        if not step_run:
            continue
        if step_run.status == "success":
            prev_output = get_step_run_output(step_run) or step_run.output
            task.current_step = step_order
            task.save(update_fields=["current_step", "updated_at"])
            logger.info("任务 %s 步骤 %s 已成功，跳过", task_id, step_order)
            continue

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
    with _running_tasks_lock:
        if task_id in _running_tasks and _running_tasks[task_id].is_alive():
            return False
        t = threading.Thread(target=run_pipeline, args=(task_id,), daemon=False)
        _running_tasks[task_id] = t
        t.start()
    return True


def run_pipeline_metrics_eval_only(task_id: str) -> None:
    """仅运行步骤 4（指标）与步骤 5（评价），用于深层流水线完成后补跑。"""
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
    """后台仅跑指标与评价。"""
    with _running_tasks_lock:
        if task_id in _running_tasks and _running_tasks[task_id].is_alive():
            return False
        t = threading.Thread(target=run_pipeline_metrics_eval_only, args=(task_id,), daemon=False)
        _running_tasks[task_id] = t
        t.start()
    return True
