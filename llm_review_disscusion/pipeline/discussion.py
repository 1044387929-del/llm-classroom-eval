"""
该脚本用于将流水线结果写入正式讨论表。
提供两个函数：
- validate_task_for_discussion：校验任务是否满足写入讨论表的所有必填项。
- write_pipeline_to_discussion：将流水线结果写入正式讨论表。
写入成功后：事务内仅做 DB 清理；磁盘上的音频在事务提交后通过 on_commit 删除，避免回滚时文件已删的不一致。
"""
import logging
from pathlib import Path
from decimal import Decimal

from django.conf import settings
from django.core.cache import cache
from django.db import transaction

from pipeline.models import (
    PipelineTask,
    PipelineStepRun,
    PipelineStepRunChunk,
    PIPELINE_STEP_LABEL,
    PIPELINE_STEP_METRICS,
    PIPELINE_STEP_EVALUATION,
)
from pipeline.serializers import get_step_run_output
from discussions.models import Discussion, Participant, Utterance
from school.models import Class, Teacher, Student
from utils.cache_helpers import invalidate_discussion
# from utils.common imoprt sec_to_hmsm

logger = logging.getLogger(__name__)


def _cleanup_task_artifacts_db_only(task: PipelineTask) -> tuple[str | None, str]:
    """
    仅在事务内做 DB 清理：清空 task.audio 字段、删除 chunks、清空 step_run.output。
    返回 (audio_path_or_none, task_id_str) 供 on_commit 删盘用；事务回滚时不会执行删文件。
    """
    if not task:
        return None, ""
    task_id_str = str(task.id)
    audio_path = None
    if getattr(task, "audio", None):
        try:
            audio_path = task.audio.path
        except Exception:
            pass
        task.audio = None
        task.audio_filename = ""
        task.save(update_fields=["audio", "audio_filename", "updated_at"])
    PipelineStepRunChunk.objects.filter(step_run__task_id=task.id).delete()
    PipelineStepRun.objects.filter(task_id=task.id).update(output=None)
    return audio_path, task_id_str


def _delete_task_audio_files_after_commit(audio_path: str | None, task_id_str: str) -> None:
    """
    事务提交后执行：删除磁盘上的任务音频。仅在 on_commit 中调用，保证只有写入讨论成功后才删文件。
    """
    if audio_path:
        try:
            p = Path(audio_path)
            if p.is_file():
                p.unlink()
        except Exception as e:
            logger.warning("on_commit 删除任务音频文件失败 task_id=%s path=%s: %s", task_id_str, audio_path, e)
    media_root = getattr(settings, "MEDIA_ROOT", None)
    if not media_root:
        return
    pipeline_audio_dir = Path(media_root) / "pipeline_audio"
    if not pipeline_audio_dir.is_dir():
        return
    for f in pipeline_audio_dir.iterdir():
        if f.is_file() and f.stem == task_id_str:
            try:
                f.unlink()
            except Exception as e:
                logger.warning("on_commit 删除 media/pipeline_audio 下任务音频失败 path=%s: %s", f, e)


def validate_task_for_discussion(task):
    """校验任务是否满足写入讨论表的所有必填项。返回错误列表，空表示通过。"""
    errors = []
    if task.status != "completed":
        errors.append("仅流水线已完成的任务可确认写入讨论")
        return errors

    if not (getattr(task, "reserved_discussion_id", None) or "").strip():
        errors.append("缺少讨论 ID（请生成讨论 ID 与时间）")
    if not (getattr(task, "discussion_timestamp", None) or "").strip():
        errors.append("缺少讨论时间")
    if not (task.subject or "").strip():
        errors.append("缺少科目")
    if not (task.group_id or "").strip():
        errors.append("缺少小组 ID")
    if not task.school_class_id:
        errors.append("缺少班级")
    student_ids = list(task.student_ids) if task.student_ids else []
    if not student_ids:
        errors.append("缺少参与人（学号）")

    if task.school_class_id:
        try:
            Class.objects.get(pk=task.school_class_id)
        except Class.DoesNotExist:
            errors.append("所选班级不存在")
    if (task.teacher_id or "").strip():
        try:
            Teacher.objects.get(teacher_id=task.teacher_id)
        except Teacher.DoesNotExist:
            errors.append("所选教师工号不存在")
    for sid in student_ids:
        if not Student.objects.filter(student_id=sid).exists():
            errors.append(f"参与人学号不存在：{sid}")
            break

    step_runs = {s.step_order: s for s in task.step_runs.all()}
    for step_order, name in [(PIPELINE_STEP_LABEL, "标注"), (PIPELINE_STEP_METRICS, "指标"), (PIPELINE_STEP_EVALUATION, "评价")]:
        sr = step_runs.get(step_order)
        if not sr or sr.status != "success":
            errors.append(f"缺少{name}步骤结果")
            continue
        out = get_step_run_output(sr)
        if not out:
            errors.append(f"缺少{name}步骤数据")
            continue
        if step_order == PIPELINE_STEP_LABEL:
            uts = out.get("utterances") or []
            if not uts:
                errors.append("标注结果无发言数据")
        elif step_order == PIPELINE_STEP_METRICS:
            if not out.get("summary") or not isinstance(out.get("participants"), list) or not out.get("group"):
                errors.append("指标结果不完整（需含 summary、participants、group）")
            else:
                n_p = len(out.get("participants") or [])
                if n_p < len(student_ids):
                    errors.append("指标参与者数量不能少于任务参与人数")
        elif step_order == PIPELINE_STEP_EVALUATION:
            evals = out.get("participants_evaluation") or []
            if len(evals) < len(student_ids):
                errors.append("评价参与者数量不能少于任务参与人数")
            else:
                # 至少要有 N 条同时含评价与建议（允许多出的条如 aside 为空）
                valid_count = sum(
                    1 for pe in evals
                    if (pe.get("evaluation") or "").strip() and (pe.get("suggestion") or "").strip()
                )
                if valid_count < len(student_ids):
                    errors.append("评价中至少有{}条需同时包含评价内容与建议内容".format(len(student_ids)))

    did = (getattr(task, "reserved_discussion_id", None) or "").strip()
    if did and Discussion.objects.filter(id=did).exists():
        errors.append("该讨论 ID 已存在，请重新生成")

    return errors


def write_pipeline_to_discussion(task):
    """在事务内将流水线结果写入 Discussion、Participant、Utterance。返回 (discussion, None) 或 (None, error_message)。"""
    errs = validate_task_for_discussion(task)
    if errs:
        return None, "; ".join(errs)

    step_runs = {s.step_order: s for s in task.step_runs.all()}
    step3 = step_runs.get(PIPELINE_STEP_LABEL)
    step4 = step_runs.get(PIPELINE_STEP_METRICS)
    step5 = step_runs.get(PIPELINE_STEP_EVALUATION)
    out3 = get_step_run_output(step3) if step3 else None
    out4 = get_step_run_output(step4) if step4 else None
    out5 = get_step_run_output(step5) if step5 else None
    utterances_data = (out3 or {}).get("utterances") or []
    summary = (out4 or {}).get("summary") or {}
    participants_metrics = (out4 or {}).get("participants") or []
    group_metrics = (out4 or {}).get("group") or {}
    group_eval = (out5 or {}).get("group_evaluation") or ""
    participants_eval = (out5 or {}).get("participants_evaluation") or []

    discussion_id = (getattr(task, "reserved_discussion_id", None) or "").strip()
    timestamp = (getattr(task, "discussion_timestamp", None) or "").strip()
    group_id = (task.group_id or "").strip()
    subject = (task.subject or "").strip()
    school_class = Class.objects.get(pk=task.school_class_id)
    teacher = None
    if (task.teacher_id or "").strip():
        try:
            teacher = Teacher.objects.get(teacher_id=task.teacher_id)
        except Teacher.DoesNotExist:
            pass

    label_counts = group_metrics.get("label_counts") or {}

    # 小组整体 CDI/IDI/MDI/KCI/CCI/BE：若 step4 的 group 未返回则用参与者指标取平均补算
    group_cognitive_keys = ("CDI", "IDI", "MDI", "KCI", "CCI", "BE")
    for key in group_cognitive_keys:
        if group_metrics.get(key) is not None:
            continue
        vals = []
        for pm in participants_metrics:
            v = (pm.get("cognitive") or {}).get(key)
            if v is not None:
                try:
                    vals.append(float(v))
                except (TypeError, ValueError):
                    pass
        if vals:
            group_metrics = dict(group_metrics)
            group_metrics[key] = sum(vals) / len(vals)

    group_Ts = int(group_metrics.get("total_utterances") or group_metrics.get("total_labeled") or 0)
    if not group_Ts and summary.get("total_utterances"):
        group_Ts = int(summary.get("total_utterances") or 0)

    try:
        with transaction.atomic():
            disc = Discussion.objects.create(
                id=discussion_id,
                timestamp=timestamp,
                group_id=group_id,
                subject=subject,
                source="pipeline",
                total_utterances=int(summary.get("total_utterances") or 0),
                participant_count=int(summary.get("total_participants") or 0),
                school_class=school_class,
                teacher=teacher,
                group_CDI=_dec(group_metrics.get("CDI")),
                group_IDI=_dec(group_metrics.get("IDI")),
                group_MDI=_dec(group_metrics.get("MDI")),
                group_KCI=_dec(group_metrics.get("KCI")),
                group_CCI=_dec(group_metrics.get("CCI")),
                group_BE=_dec(group_metrics.get("BE")),
                group_entropy_H=_dec(group_metrics.get("entropy_raw") or group_metrics.get("entropy_normalized")),
                group_Ts=int(group_metrics.get("total_utterances") or group_metrics.get("total_labeled") or 0),
                group_fR=int(label_counts.get("R") or 0),
                group_fCH=int(label_counts.get("CH") or 0),
                group_fB=int(label_counts.get("B") or 0),
                group_fCA=int(label_counts.get("CA") or 0),
                group_fIRE=int(label_counts.get("IRE") or 0),
                group_fIB=int(label_counts.get("IB") or 0),
                group_fRD=int(label_counts.get("RD") or 0),
                group_fC=int(label_counts.get("C") or 0),
                group_fE=int(label_counts.get("E") or 0),
                group_fG=int(label_counts.get("G") or 0),
                ai_group_evaluation=group_eval[:65535] if group_eval else "",
            )

            student_ids = list(task.student_ids) if task.student_ids else []
            students = {s.student_id: s for s in Student.objects.filter(student_id__in=student_ids)}
            # 当 step4 参与者多于任务人数（如含 aside、重复说话人）时，按 student_id 优先匹配任务学生
            ordered_metrics = []
            ordered_eval = []
            used_idx = set()
            _SKIP_SPEAKER_IDS = frozenset({"aside", "unknown", "other"})  # 旁白/未识别说话人不参与匹配
            for i, sid in enumerate(student_ids):
                pm = None
                pe = None
                idx = None
                for j, p in enumerate(participants_metrics):
                    if j in used_idx:
                        continue
                    if (p.get("student_id") or "").strip() == (sid or "").strip():
                        pm = p
                        idx = j
                        break
                if pm is None:
                    # 无匹配时按顺序取未使用的参与者，跳过 aside/unknown 等
                    for j in range(len(participants_metrics)):
                        if j in used_idx:
                            continue
                        p = participants_metrics[j]
                        pid = (p.get("student_id") or p.get("speaker") or "").strip().lower()
                        if pid in _SKIP_SPEAKER_IDS:
                            continue
                        pm = p
                        idx = j
                        break
                if pm is None and i < len(participants_metrics):
                    idx = i
                    pm = participants_metrics[i]
                if idx is not None:
                    used_idx.add(idx)
                if pm is None:
                    pm = {}
                if idx is not None and idx < len(participants_eval):
                    pe = participants_eval[idx]
                if pe is None and i < len(participants_eval):
                    pe = participants_eval[i]
                if pe is None:
                    pe = {}
                ordered_metrics.append(pm)
                ordered_eval.append(pe)
            speaker_to_sid = {}
            for i, pm in enumerate(participants_metrics):
                spk = pm.get("speaker")
                sid = pm.get("student_id")
                if spk and i < len(student_ids):
                    real_sid = student_ids[i]
                    speaker_to_sid[spk] = real_sid
                elif spk and sid:
                    speaker_to_sid[spk] = sid
            for i, pm in enumerate(ordered_metrics):
                spk = pm.get("speaker")
                sid = student_ids[i] if i < len(student_ids) else None
                if spk and sid:
                    speaker_to_sid[spk] = sid
            speech_rates_map = {sid: [] for sid in student_ids}
            for u in utterances_data:
                sid = u.get("student_id") or speaker_to_sid.get(u.get("speaker"))
                if not sid:
                    continue
                if sid not in speech_rates_map:
                    sid = speaker_to_sid.get(sid) or sid
                if not sid or sid not in speech_rates_map:
                    continue
                start_sec = float(u.get("start") or 0)
                end_sec = float(u.get("end") or 0)
                text = u.get("text") or ""
                dur = max(0.01, end_sec - start_sec)
                rate = len(text) / dur
                speech_rates_map[sid].append([start_sec, round(rate, 4)])
            for sid in speech_rates_map:
                speech_rates_map[sid].sort(key=lambda x: x[0])
            for i, sid in enumerate(student_ids):
                student = students.get(sid)
                if not student:
                    raise ValueError(f"参与人学号不存在: {sid}")
                pm = ordered_metrics[i] if i < len(ordered_metrics) else {}
                pe = ordered_eval[i] if i < len(ordered_eval) else {}
                surf = pm.get("surface") or {}
                cog = pm.get("cognitive") or {}
                ent = pm.get("entropy") or {}
                lc = cog.get("label_counts") or {}
                sr_list = speech_rates_map.get(sid) or []
                part_Ts = int(surf.get("utterance_count") or 0)
                freq_ratio = surf.get("frequency_ratio")
                if (freq_ratio is None or (isinstance(freq_ratio, (int, float)) and freq_ratio <= 0)) and group_Ts > 0 and part_Ts >= 0:
                    freq_ratio = part_Ts / group_Ts
                Participant.objects.create(
                    discussion=disc,
                    student=student,
                    speaker_name=(pm.get("speaker") or student.student_name or sid)[:50],
                    group_inner_id=i + 1 if i + 1 else None,
                    Ts=part_Ts,
                    speech_rates=sr_list if sr_list else None,
                    CDI=_dec(cog.get("CDI")),
                    IDI=_dec(cog.get("IDI")),
                    MDI=_dec(cog.get("MDI")),
                    KCI=_dec(cog.get("KCI")),
                    CCI=_dec(cog.get("CCI")),
                    BE=_dec(cog.get("BE")),
                    total_duration_sec=_dec(surf.get("total_duration_sec")),
                    avg_duration_sec=_dec(surf.get("avg_duration_sec")),
                    total_chars=int(surf.get("total_chars") or 0),
                    avg_speech_rate=_dec(surf.get("speech_rate_chars_per_sec")),
                    speech_frequency_ratio=_dec_ratio(freq_ratio),
                    entropy_H=_dec(ent.get("H_raw") or ent.get("H_normalized")),
                    fR=int(lc.get("R") or 0),
                    fCH=int(lc.get("CH") or 0),
                    fB=int(lc.get("B") or 0),
                    fCA=int(lc.get("CA") or 0),
                    fIRE=int(lc.get("IRE") or 0),
                    fIB=int(lc.get("IB") or 0),
                    fRD=int(lc.get("RD") or 0),
                    fC=int(lc.get("C") or 0),
                    fE=int(lc.get("E") or 0),
                    fG=int(lc.get("G") or 0),
                    ai_evaluation=(pe.get("evaluation") or "")[:65535],
                    ai_suggestion=(pe.get("suggestion") or "")[:65535],
                )

            for seq, u in enumerate(utterances_data, start=1):
                student = None
                if u.get("student_id"):
                    student = students.get(u["student_id"])
                Utterance.objects.create(
                    discussion=disc,
                    student=student,
                    sequence=seq,
                    speaker_name=(u.get("speaker") or "")[:50],
                    text=(u.get("text") or "")[:65535],
                    time_start=_sec_to_hmsm(u.get("start")),
                    time_end=_sec_to_hmsm(u.get("end")),
                    tag_code=(u.get("label") or "")[:20] or None,
                    annotation_reason=(u.get("reason") or "")[:65535] or None,
                )

            task.discussion_id = disc.id
            task.reserved_discussion_id = ""
            task.save(update_fields=["discussion_id", "reserved_discussion_id", "updated_at"])
            audio_path, task_id_str = _cleanup_task_artifacts_db_only(task)
            transaction.on_commit(lambda: _delete_task_audio_files_after_commit(audio_path, task_id_str))
        try:
            invalidate_discussion(cache, disc.id)
        except Exception:
            pass
        return disc, None
    except Exception as e:
        return None, str(e)


def _dec(v):
    if v is None:
        return None
    try:
        return Decimal(str(v))
    except Exception:
        return None


def _dec_ratio(v):
    """将发言频率比转为 Decimal 并限制在 [0, 0.999999]，避免 DB 列 max_digits=6, decimal_places=6 越界。"""
    d = _dec(v)
    if d is None:
        return None
    try:
        if d.is_nan() or d.is_infinite():
            return None
        if d < 0:
            return Decimal("0")
        if d > Decimal("0.999999"):
            return Decimal("0.999999")
        return d
    except Exception:
        return None


def _sec_to_hmsm(sec):
    """将秒数（float）转为 HH:MM:SS:mmm 格式，供前端 parseTimeToSec 解析。"""
    try:
        s = float(sec)
    except (TypeError, ValueError):
        return "00:00:00:000"
    h = int(s // 3600)
    m = int((s % 3600) // 60)
    sec_part = int(s % 60)
    ms = int(round((s % 1) * 1000))
    if ms >= 1000:
        ms = 0
        sec_part += 1
    return f"{h:02d}:{m:02d}:{sec_part:02d}:{ms:03d}"[:30]
