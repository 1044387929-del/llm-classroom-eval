"""
流水线完成后，用户点击「确认」再将结果写入正式讨论表。
必填项校验通过后，在事务内创建 Discussion、Participant、Utterance。
"""
from decimal import Decimal

from django.db import transaction

from accounts.models import (
    PipelineTask,
    PIPELINE_STEP_LABEL,
    PIPELINE_STEP_METRICS,
    PIPELINE_STEP_EVALUATION,
)
from accounts.views import _output_from_normalized_tables
from discussions.models import Discussion, Participant, Utterance
from school.models import Class, Teacher, Student


def validate_task_for_discussion(task):
    """
    校验任务是否满足写入讨论表的所有必填项。
    返回错误列表，空表示通过。
    """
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

    # 班级、教师、学生存在性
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

    # 步骤 3/4/5 必须有结果
    step_runs = {s.step_order: s for s in task.step_runs.all()}
    for step_order, name in [(PIPELINE_STEP_LABEL, "标注"), (PIPELINE_STEP_METRICS, "指标"), (PIPELINE_STEP_EVALUATION, "评价")]:
        sr = step_runs.get(step_order)
        if not sr or sr.status != "success":
            errors.append(f"缺少{name}步骤结果")
            continue
        out = _output_from_normalized_tables(sr)
        if not out:
            errors.append(f"缺少{name}步骤数据")
            continue
        if step_order == PIPELINE_STEP_LABEL:
            uts = out.get("utterances") or []
            if not uts:
                errors.append("标注结果无发言数据")
        elif step_order == PIPELINE_STEP_METRICS:
            if not out.get("summary") or not out.get("participants") or not out.get("group"):
                errors.append("指标结果不完整（需含 summary、participants、group）")
            elif len(out.get("participants") or []) != len(student_ids):
                errors.append("指标参与者数量与任务参与人不一致")
        elif step_order == PIPELINE_STEP_EVALUATION:
            evals = out.get("participants_evaluation") or []
            if len(evals) != len(student_ids):
                errors.append("评价参与者数量与任务参与人不一致")
            for i, pe in enumerate(evals):
                if not (pe.get("evaluation") or "").strip():
                    errors.append(f"第{i+1}位参与者缺少评价内容")
                if not (pe.get("suggestion") or "").strip():
                    errors.append(f"第{i+1}位参与者缺少建议内容")

    # 讨论 ID 不能与已有讨论重复
    did = (getattr(task, "reserved_discussion_id", None) or "").strip()
    if did and Discussion.objects.filter(id=did).exists():
        errors.append("该讨论 ID 已存在，请重新生成")

    return errors


def write_pipeline_to_discussion(task):
    """
    在事务内将流水线结果写入 Discussion、Participant、Utterance。
    调用前需已通过 validate_task_for_discussion。
    返回 (discussion, None) 或 (None, error_message)。
    """
    errs = validate_task_for_discussion(task)
    if errs:
        return None, "; ".join(errs)

    step_runs = {s.step_order: s for s in task.step_runs.select_related().prefetch_related(
        "utterances", "metrics_summary", "metrics_participants", "metrics_group",
        "eval_group", "eval_participants",
    )}
    step3 = step_runs.get(PIPELINE_STEP_LABEL)
    step4 = step_runs.get(PIPELINE_STEP_METRICS)
    step5 = step_runs.get(PIPELINE_STEP_EVALUATION)
    out3 = _output_from_normalized_tables(step3) if step3 else None
    out4 = _output_from_normalized_tables(step4) if step4 else None
    out5 = _output_from_normalized_tables(step5) if step5 else None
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
                Participant.objects.create(
                    discussion=disc,
                    student=student,
                    speaker_name=(pm.get("speaker") or student.student_name or sid)[:50],
                    group_inner_id=i + 1 if i + 1 else None,
                    Ts=int(surf.get("utterance_count") or 0),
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
                    speech_frequency_ratio=_dec(surf.get("frequency_ratio")),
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
                    time_start=str(u.get("start") or "")[:30],
                    time_end=str(u.get("end") or "")[:30],
                    tag_code=(u.get("label") or "")[:20] or None,
                    annotation_reason=(u.get("reason") or "")[:65535] or None,
                )

            task.discussion_id = disc.id
            task.reserved_discussion_id = ""
            task.save(update_fields=["discussion_id", "reserved_discussion_id", "updated_at"])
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
