"""
流水线完成后，用户点击「确认」再将结果写入正式讨论表。
浅层、深层共用：仅依赖步骤 3（标注）、4（指标）、5（评价）结果与任务上的讨论 ID、科目、参与人等；
必填项校验通过后，在事务内创建 Discussion、Participant、Utterance，并清理相关缓存。
"""
from decimal import Decimal

from django.core.cache import cache
from django.db import transaction

from pipeline.models import PipelineTask, PIPELINE_STEP_LABEL, PIPELINE_STEP_METRICS, PIPELINE_STEP_EVALUATION
from pipeline.serializers import get_step_run_output
from discussions.models import Discussion, Participant, Utterance
from school.models import Class, Teacher, Student
from utils.cache_helpers import invalidate_discussion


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
                if n_p > len(student_ids):
                    errors.append("指标参与者数量不能大于任务参与人数")
        elif step_order == PIPELINE_STEP_EVALUATION:
            evals = out.get("participants_evaluation") or []
            if len(evals) > len(student_ids):
                errors.append("评价参与者数量不能大于任务参与人数")
            for i, pe in enumerate(evals):
                if not (pe.get("evaluation") or "").strip():
                    errors.append(f"第{i+1}位参与者缺少评价内容")
                if not (pe.get("suggestion") or "").strip():
                    errors.append(f"第{i+1}位参与者缺少建议内容")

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
            speaker_to_sid = {}
            for pm in participants_metrics:
                spk, sid = pm.get("speaker"), pm.get("student_id")
                if spk and sid:
                    speaker_to_sid[spk] = sid
            speech_rates_map = {sid: [] for sid in student_ids}
            for u in utterances_data:
                sid = u.get("student_id") or speaker_to_sid.get(u.get("speaker"))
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
                pm = participants_metrics[i] if i < len(participants_metrics) else {}
                pe = participants_eval[i] if i < len(participants_eval) else {}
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
