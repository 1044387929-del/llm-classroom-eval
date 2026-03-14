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

from accounts.models import (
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
from school.models import Student, StudentVoiceProfile


def _parse_sse_line(line):
    """解析 pyannote 流式响应的 SSE 行：每行为 'data: ' + JSON，与 scripts/test/pipeline 一致。"""
    if not line:
        return None
    s = line.decode("utf-8").strip() if isinstance(line, bytes) else line.strip()
    if not s.startswith("data: "):
        return None
    try:
        return json.loads(s[6:].strip())
    except (json.JSONDecodeError, ValueError):
        return None


def _merge_chunks_to_output(chunks):
    """将流式块列表合并为单次 output 结构（与 views._merge_step_run_output 一致）。"""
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

# 防止同一任务被重复启动
_running_tasks = {}
_running_tasks_lock = threading.Lock()


def _base_url():
    return (getattr(settings, "TRANSCRIPTION_SERVICE_URL", None) or "").rstrip("/")


def _ensure_step_runs(task):
    """确保任务有 5 条 PipelineStepRun，按 step_order 1..5。"""
    existing = {s.step_order: s for s in task.step_runs.all()}
    for order in (1, 2, 3, 4, 5):
        if order not in existing:
            PipelineStepRun.objects.create(task=task, step_order=order, status="pending")
    task.refresh_from_db()


def _get_speakers_for_task(task):
    """从 StudentVoiceProfile 取 task.student_ids 的 embedding，返回 pyannote 需要的列表。"""
    student_ids = list(task.student_ids) if task.student_ids else []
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
    """执行步骤 1：转录。流式时与 pyannote scripts/test/pipeline 一致：SSE 解析，逐条写 chunk。"""
    if not task.audio:
        raise ValueError("任务无音频文件")
    speakers = _get_speakers_for_task(task)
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
        if is_streaming:
            r = requests.post(
                url,
                data=data,
                files={"audio": (task.audio_filename or "audio.wav", audio_bytes, "audio/wav")},
                timeout=600,
                stream=True,
            )
        else:
            r = requests.post(
                url,
                data=data,
                files={"audio": (task.audio_filename or "audio.wav", audio_bytes, "audio/wav")},
                timeout=600,
            )
    r.raise_for_status()

    if is_streaming:
        out_utterances = []
        chunk_order = 0
        for line in r.iter_lines():
            obj = _parse_sse_line(line)
            if obj is None:
                continue
            if obj.get("status") == "done":
                continue
            if obj.get("type") == "raw":
                continue
            if obj.get("type") == "refined":
                u = {k: v for k, v in obj.items() if k != "type"}
                out_utterances.append(u)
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

    utterances = r.json().get("utterances", [])
    return {"utterances": utterances}


def _run_step_refine(task, step_run, prev_output, base_url):
    """步骤 2：精修。"""
    utterances = prev_output.get("utterances", []) if isinstance(prev_output, dict) else []
    if not utterances:
        raise ValueError("上一步无 utterances")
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


def _run_step_label(task, step_run, prev_output, base_url):
    """步骤 3：标注。流式时按行写 chunk，最后合并返回。"""
    utterances = prev_output.get("utterances", []) if isinstance(prev_output, dict) else []
    if not utterances:
        raise ValueError("上一步无 utterances")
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


def _run_step_metrics(task, step_run, prev_output, base_url):
    """步骤 4：指标。"""
    utterances = prev_output.get("utterances", []) if isinstance(prev_output, dict) else []
    if not utterances:
        raise ValueError("上一步无 utterances")
    url = f"{base_url}/metrics"
    r = requests.post(url, json={"utterances": utterances}, timeout=60)
    r.raise_for_status()
    return r.json()


def _run_step_evaluation(task, step_run, prev_output, base_url):
    """步骤 5：评价。输入为步骤 4 的 metrics 结果。"""
    metrics_data = prev_output if isinstance(prev_output, dict) else {}
    if not metrics_data:
        raise ValueError("上一步无 metrics 结果")
    url = f"{base_url}/evaluation"
    r = requests.post(url, json={"metrics": metrics_data}, timeout=120)
    r.raise_for_status()
    return r.json()


def _get_step_run_output_from_normalized_tables(step_run):
    """从中间表组装 output 字典（与 views 一致），用于断点续跑时取 prev_output。无数据时返回 None。"""
    step_order = step_run.step_order
    if step_order in (PIPELINE_STEP_TRANSCRIBE, PIPELINE_STEP_REFINE, PIPELINE_STEP_LABEL):
        uts = list(step_run.utterances.order_by("utterance_order"))
        if not uts:
            return None
        return {
            "utterances": [
                {
                    "start": float(u.start),
                    "end": float(u.end),
                    "speaker": u.speaker,
                    "student_id": u.student_id,
                    "text": u.text,
                    "label": u.label or None,
                    "reason": u.reason or None,
                }
                for u in uts
            ]
        }
    if step_order == PIPELINE_STEP_METRICS:
        try:
            summary = step_run.metrics_summary
        except Exception:
            return None
        participants = list(step_run.metrics_participants.order_by("participant_order"))
        try:
            group = step_run.metrics_group
        except Exception:
            group = None
        return {
            "summary": {
                "total_utterances": summary.total_utterances,
                "total_participants": summary.total_participants,
            },
            "participants": [
                {
                    "speaker": p.speaker,
                    "student_id": p.student_id,
                    "surface": {
                        "utterance_count": p.utterance_count,
                        "frequency_ratio": float(p.frequency_ratio),
                        "total_duration_sec": float(p.total_duration_sec),
                        "avg_duration_sec": float(p.avg_duration_sec),
                        "total_chars": p.total_chars,
                        "speech_rate_chars_per_sec": float(p.speech_rate_chars_per_sec),
                    },
                    "cognitive": {
                        "labeled_count": p.labeled_count,
                        "BE": float(p.BE),
                        "CDI": float(p.CDI),
                        "IDI": float(p.IDI),
                        "MDI": float(p.MDI),
                        "KCI": float(p.KCI),
                        "CCI": float(p.CCI),
                        "label_counts": p.label_counts or {},
                    },
                    "entropy": {
                        "H_raw": float(p.entropy_raw),
                        "H_normalized": float(p.entropy_normalized),
                    },
                }
                for p in participants
            ],
            "group": {
                "total_utterances": group.total_utterances if group else 0,
                "total_labeled": group.total_labeled if group else 0,
                "label_counts": (group.label_counts or {}) if group else {},
                "entropy_raw": float(group.entropy_raw) if group else 0.0,
                "entropy_normalized": float(group.entropy_normalized) if group else 0.0,
            },
        }
    if step_order == PIPELINE_STEP_EVALUATION:
        try:
            eval_group = step_run.eval_group
        except Exception:
            return None
        participants = list(step_run.eval_participants.order_by("participant_order"))
        return {
            "group_evaluation": eval_group.group_evaluation,
            "participants_evaluation": [
                {"speaker": p.speaker, "student_id": p.student_id, "evaluation": p.evaluation, "suggestion": p.suggestion}
                for p in participants
            ],
        }
    return None


def _sync_step_output_to_normalized_tables(step_run, output, step_order):
    """将本步 output 同步到中间表（utterances / metrics / eval），与现有业务等价。"""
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
    """重跑前清空该步的 chunks 与中间表，使该步处于「未跑」状态。在事务内执行。"""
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


def run_pipeline(task_id: str) -> None:
    """
    执行流水线：转录→精修→标注→指标→评价。
    每步成功后立即写库；任一步失败则标记任务失败并退出。
    若某步已为 success 则跳过（断点续跑）。重跑某步前清空该步残留；写结果用事务保证原子性。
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

    for step_order in (1, 2, 3, 4, 5):
        step_run = step_runs.get(step_order)
        if not step_run:
            continue
        if step_run.status == "success":
            prev_output = _get_step_run_output_from_normalized_tables(step_run) or step_run.output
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

    task.status = "completed"
    task.save(update_fields=["status", "updated_at"])
    logger.info("任务 %s 流水线全部完成", task_id)
    # TODO: 五步全部成功后写入讨论表（根据 task 上下文字段创建/关联 Discussion）


def start_pipeline_thread(task_id: str) -> bool:
    """
    在后台线程中启动流水线；若该任务已在运行则返回 False。
    使用 daemon=False 使线程在请求结束后仍继续执行。
    """
    with _running_tasks_lock:
        if task_id in _running_tasks and _running_tasks[task_id].is_alive():
            return False
        t = threading.Thread(target=run_pipeline, args=(task_id,), daemon=False)
        _running_tasks[task_id] = t
        t.start()
    return True
