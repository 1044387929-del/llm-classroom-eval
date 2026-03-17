"""
流水线任务与步骤的序列化器。负责 model → dict 的转换，替代 views 中手写 _serialize_* 逻辑。
"""
from rest_framework import serializers

from pipeline.models import (
    PipelineTask,
    PipelineStepRun,
    PipelineStepRunChunk,
    PipelineStepRunUtterance,
    PipelineStepRunMetricsParticipant,
    PipelineStepRunEvalParticipant,
    PIPELINE_STEP_TRANSCRIBE,
    PIPELINE_STEP_REFINE,
    PIPELINE_STEP_LABEL,
    PIPELINE_STEP_METRICS,
    PIPELINE_STEP_EVALUATION,
)
from django.db.models import Prefetch

from utils.media_helpers import build_media_absolute_url

# Prefetch 配置，用于任务详情时批量加载 step_runs 及其子表
STEP_RUNS_PREFETCH = [
    Prefetch("chunks", queryset=PipelineStepRunChunk.objects.order_by("chunk_order")),
    Prefetch("utterances", queryset=PipelineStepRunUtterance.objects.order_by("utterance_order")),
    Prefetch(
        "metrics_participants",
        queryset=PipelineStepRunMetricsParticipant.objects.order_by("participant_order"),
    ),
    Prefetch(
        "eval_participants",
        queryset=PipelineStepRunEvalParticipant.objects.order_by("participant_order"),
    ),
    "metrics_summary",
    "metrics_group",
    "eval_group",
]


def _output_from_normalized_tables(step_run):
    """从中间表组装 step_run 的 output，与 pipeline.discussion 中逻辑一致。"""
    step_order = step_run.step_order
    if step_order in (PIPELINE_STEP_TRANSCRIBE, PIPELINE_STEP_REFINE, PIPELINE_STEP_LABEL):
        uts = list(step_run.utterances.all())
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
        participants = list(step_run.metrics_participants.all())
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
        participants = list(step_run.eval_participants.all())
        return {
            "group_evaluation": eval_group.group_evaluation,
            "participants_evaluation": [
                {
                    "speaker": p.speaker,
                    "student_id": p.student_id,
                    "evaluation": p.evaluation,
                    "suggestion": p.suggestion,
                }
                for p in participants
            ],
        }
    return None


def get_step_run_output(step_run):
    """获取 step_run 的 output：优先从中间表组装，否则从 chunks 合并或 output 字段。供 discussion、runner 等复用。"""
    if not step_run:
        return None
    output = _output_from_normalized_tables(step_run)
    if output is None:
        output = _merge_step_run_output(step_run)
    return output


def _merge_step_run_output(step_run):
    """流式步骤：从 chunks 按序合并为 output；否则直接返回 step_run.output。"""
    try:
        chunk_list = list(step_run.chunks.all())
    except Exception:
        chunk_list = []
    if not chunk_list:
        return step_run.output
    chunks = [c.payload for c in sorted(chunk_list, key=lambda c: c.chunk_order)]
    if not chunks:
        return step_run.output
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
    return merged if merged else step_run.output


class PipelineStepRunSerializer(serializers.Serializer):
    """序列化 PipelineStepRun，output 优先从中间表组装，否则从 chunks 合并或 output 字段。"""

    step_order = serializers.IntegerField(read_only=True)
    status = serializers.CharField(read_only=True)
    output = serializers.SerializerMethodField(read_only=True)
    error_message = serializers.SerializerMethodField(read_only=True)
    started_at = serializers.DateTimeField(read_only=True)
    finished_at = serializers.DateTimeField(read_only=True)

    def get_output(self, obj):
        return get_step_run_output(obj)

    def get_error_message(self, obj):
        return obj.error_message or ""


class PipelineTaskSerializer(serializers.Serializer):
    """序列化 PipelineTask，用于 GET 响应。含 audio_url（需 request 传入 context）。"""

    id = serializers.UUIDField(read_only=True)
    owner = serializers.SerializerMethodField(read_only=True)
    status = serializers.CharField(read_only=True)
    current_step = serializers.IntegerField(read_only=True)
    audio_filename = serializers.CharField(read_only=True)
    audio_url = serializers.SerializerMethodField(read_only=True)
    student_ids = serializers.ListField(child=serializers.CharField(), read_only=True)
    subject = serializers.CharField(read_only=True)
    discussion_timestamp = serializers.CharField(read_only=True)
    teacher_id = serializers.CharField(read_only=True)
    group_id = serializers.CharField(read_only=True)
    language = serializers.CharField(read_only=True)
    error_message = serializers.CharField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)
    discussion_id = serializers.SerializerMethodField(read_only=True)
    reserved_discussion_id = serializers.SerializerMethodField(read_only=True)
    school_class_id = serializers.SerializerMethodField(read_only=True)
    is_streaming = serializers.BooleanField(read_only=True)
    is_deep_pipeline = serializers.BooleanField(read_only=True)

    def get_owner(self, obj):
        return str(obj.owner_id) if obj.owner_id else None

    def get_audio_url(self, obj):
        return build_media_absolute_url(self.context.get("request"), obj.audio)

    def get_discussion_id(self, obj):
        return str(obj.discussion_id) if obj.discussion_id else None

    def get_reserved_discussion_id(self, obj):
        return getattr(obj, "reserved_discussion_id", None) or None

    def get_school_class_id(self, obj):
        return getattr(obj, "school_class_id", None)

    def to_representation(self, instance):
        data = super().to_representation(instance)
        # 兼容前端期望的空字符串
        for key in ("audio_filename", "subject", "discussion_timestamp", "teacher_id", "group_id", "error_message"):
            if data.get(key) is None:
                data[key] = ""
        if data.get("student_ids") is None:
            data["student_ids"] = []
        if data.get("reserved_discussion_id") is None:
            data["reserved_discussion_id"] = None
        return data


def serialize_task_with_steps(task, request=None):
    """任务详情（含 step_runs）的序列化，供 views 调用。"""
    serializer = PipelineTaskSerializer(task, context={"request": request})
    data = serializer.data
    step_runs = task.step_runs.prefetch_related(*STEP_RUNS_PREFETCH).order_by("step_order")
    data["step_runs"] = PipelineStepRunSerializer(step_runs, many=True).data
    return data
