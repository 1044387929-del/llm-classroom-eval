import re
import uuid
from django.db import models
from django.contrib.auth.models import AbstractUser


def avatar_upload_to(instance, filename):
    """头像保存路径：avatars/<学号或工号>.<扩展名>，扩展名仅保留常见图片格式。"""
    ext = filename.split('.')[-1].lower() if '.' in filename else 'png'
    if ext not in ('jpg', 'jpeg', 'png', 'gif', 'webp'):
        ext = 'png'
    # 学号/工号做安全文件名（只保留字母数字下划线横线）
    safe_username = re.sub(r'[^\w\-]', '_', (instance.username or 'user')[:50])
    return f'avatars/{safe_username}.{ext}'


class User(AbstractUser):
    """自定义用户，对应表 accounts。"""
    USER_TYPE_CHOICES = [
        ('teacher', '教师'),
        ('student', '学生'),
    ]
    user_type = models.CharField(max_length=10, choices=USER_TYPE_CHOICES, default='student')
    avatar = models.ImageField(upload_to=avatar_upload_to, null=True, blank=True, verbose_name='头像')

    class Meta:
        db_table = 'accounts'
        verbose_name = '用户'
        verbose_name_plural = '用户'


# ---------------------------------------------------------------------------
# 流水线任务：转录 → 精修 → 标注 → 指标 → 评价；每步结果写入 PipelineStepRun，五步全部成功后再写讨论表
# ---------------------------------------------------------------------------

def pipeline_audio_upload_to(instance, filename):
    """流水线音频保存路径：pipeline_audio/<task_id>.<扩展名>"""
    ext = (filename or "").split(".")[-1].lower() if "." in (filename or "") else "wav"
    if ext not in ("wav", "mp3", "ogg", "flac", "m4a", "webm"):
        ext = "wav"
    return f"pipeline_audio/{instance.id}.{ext}"


class PipelineTask(models.Model):
    """流水线任务：创建后为 draft，填好参数与文件后点击开始则异步执行五步，中间结果在 PipelineStepRun，全部成功后可写讨论表。"""
    STATUS_CHOICES = [
        ("draft", "草稿"),
        ("pending", "待执行"),
        ("running", "执行中"),
        ("paused", "已暂停"),
        ("completed", "已完成"),
        ("failed", "失败"),
    ]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, db_column="id")
    owner = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        db_column="owner_id",
        related_name="pipeline_tasks",
    )
    audio = models.FileField(
        upload_to=pipeline_audio_upload_to,
        null=True,
        blank=True,
        max_length=500,
        verbose_name="音频文件",
    )
    audio_filename = models.CharField(max_length=255, blank=True, db_column="audio_filename", verbose_name="原始文件名")
    student_ids = models.JSONField(default=list, db_column="student_ids", help_text="参与人学号列表")
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="draft",
        db_column="status",
    )
    is_streaming = models.BooleanField(
        default=False,
        db_column="is_streaming",
        help_text="是否流式执行；仅草稿时可设置，开始后不可更改，便于详情页实时查看每步结果",
    )
    current_step = models.PositiveSmallIntegerField(
        default=0,
        db_column="current_step",
        help_text="当前执行到第几步，1=转录 2=精修 3=标注 4=指标 5=评价，0=未开始",
    )
    error_message = models.TextField(blank=True, db_column="error_message")
    language = models.CharField(max_length=10, default="zh", db_column="language", help_text="转录语言")
    # 上下文字段：便于确定流水线、写讨论表与筛选
    subject = models.CharField(max_length=100, blank=True, db_column="subject", verbose_name="科目")
    discussion_timestamp = models.CharField(max_length=20, blank=True, db_column="discussion_timestamp", help_text="讨论时间，与 Discussion.timestamp 格式一致")
    teacher_id = models.CharField(max_length=20, blank=True, db_column="teacher_id", verbose_name="教师工号")
    school_class = models.ForeignKey(
        "school.Class",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_column="school_class_id",
        related_name="pipeline_tasks",
        verbose_name="班级",
    )
    group_id = models.CharField(max_length=10, blank=True, db_column="group_id", help_text="小组 ID")
    reserved_discussion_id = models.CharField(
        max_length=100,
        blank=True,
        db_column="reserved_discussion_id",
        help_text="界面生成的讨论 UUID，写入讨论表时使用；创建 Discussion 后改存 discussion FK",
    )
    discussion = models.ForeignKey(
        "discussions.Discussion",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_column="discussion_id",
        related_name="pipeline_tasks",
        help_text="五步全部完成后可关联到讨论表。Discussion.id 为 UUID 字符串形式，如 044dcd73-8a0d-40df-bc65-2c64a58ce128",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_column="created_at")
    updated_at = models.DateTimeField(auto_now=True, db_column="updated_at")

    class Meta:
        db_table = "pipeline_tasks"
        verbose_name = "流水线任务"
        verbose_name_plural = "流水线任务"
        ordering = ["-created_at"]


# 步骤序号与名称（与 pyannote 接口顺序一致）
PIPELINE_STEP_TRANSCRIBE = 1
PIPELINE_STEP_REFINE = 2
PIPELINE_STEP_LABEL = 3
PIPELINE_STEP_METRICS = 4
PIPELINE_STEP_EVALUATION = 5
PIPELINE_STEP_NAMES = {
    PIPELINE_STEP_TRANSCRIBE: "转录",
    PIPELINE_STEP_REFINE: "精修",
    PIPELINE_STEP_LABEL: "标注",
    PIPELINE_STEP_METRICS: "指标",
    PIPELINE_STEP_EVALUATION: "评价",
}


class PipelineStepRun(models.Model):
    """流水线单步执行记录：每步完成后立即写入，便于断点续跑与查看中间结果。"""
    STATUS_CHOICES = [
        ("pending", "待执行"),
        ("running", "执行中"),
        ("success", "成功"),
        ("failed", "失败"),
        ("skipped", "已跳过"),
    ]
    task = models.ForeignKey(
        PipelineTask,
        on_delete=models.CASCADE,
        db_column="task_id",
        related_name="step_runs",
    )
    step_order = models.PositiveSmallIntegerField(
        db_column="step_order",
        help_text="步骤序号 1=转录 2=精修 3=标注 4=指标 5=评价",
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="pending",
        db_column="status",
    )
    input_snapshot = models.JSONField(
        null=True,
        blank=True,
        db_column="input_snapshot",
        help_text="本步输入摘要（可选，调试/审计用）",
    )
    output = models.JSONField(
        null=True,
        blank=True,
        db_column="output",
        help_text="本步完整输出：转录/精修/标注为 utterances，指标/评价为对应 JSON",
    )
    error_message = models.TextField(blank=True, db_column="error_message")
    started_at = models.DateTimeField(null=True, blank=True, db_column="started_at")
    finished_at = models.DateTimeField(null=True, blank=True, db_column="finished_at")

    class Meta:
        db_table = "pipeline_step_runs"
        verbose_name = "流水线步骤"
        verbose_name_plural = "流水线步骤"
        ordering = ["task", "step_order"]
        unique_together = [("task", "step_order")]


class PipelineStepRunChunk(models.Model):
    """流式步骤的增量输出：按 chunk_order 追加存储，便于边收边写、详情页实时拉取，无需整块 JSON 读改写。"""
    step_run = models.ForeignKey(
        PipelineStepRun,
        on_delete=models.CASCADE,
        db_column="step_run_id",
        related_name="chunks",
    )
    chunk_order = models.PositiveIntegerField(db_column="chunk_order", help_text="块序号，从 0 递增")
    payload = models.JSONField(
        db_column="payload",
        help_text="本块数据，如 {\"utterances\": [单条或若干条]} 或指标/评价片段",
    )

    class Meta:
        db_table = "pipeline_step_run_chunks"
        verbose_name = "流水线步骤流式块"
        verbose_name_plural = "流水线步骤流式块"
        ordering = ["step_run", "chunk_order"]
        unique_together = [("step_run", "chunk_order")]


# ---------------------------------------------------------------------------
# 中间表：将 step_run 的 JSON 破开为行存，便于查询与索引（与 pyannote pipeline 结构一致）
# ---------------------------------------------------------------------------

class PipelineStepRunUtterance(models.Model):
    """步骤 1/2/3 的发言列表：每步 run 的每条 utterance 一行，替代 output.utterances 大 JSON。"""
    step_run = models.ForeignKey(
        PipelineStepRun,
        on_delete=models.CASCADE,
        db_column="step_run_id",
        related_name="utterances",
    )
    utterance_order = models.PositiveIntegerField(db_column="utterance_order", help_text="顺序，从 0 起")
    start = models.DecimalField(
        max_digits=10, decimal_places=3, default=0, db_column="start", help_text="开始时间（秒）"
    )
    end = models.DecimalField(
        max_digits=10, decimal_places=3, default=0, db_column="end", help_text="结束时间（秒）"
    )
    speaker = models.CharField(max_length=128, blank=True, db_column="speaker")
    student_id = models.CharField(max_length=64, blank=True, db_column="student_id")
    text = models.TextField(blank=True, db_column="text")
    label = models.CharField(max_length=16, blank=True, db_column="label", help_text="T-SEDA 编码，标注步才有")
    reason = models.TextField(blank=True, db_column="reason", help_text="标注理由")

    class Meta:
        db_table = "pipeline_step_run_utterances"
        verbose_name = "步骤发言"
        verbose_name_plural = "步骤发言"
        ordering = ["step_run", "utterance_order"]
        unique_together = [("step_run", "utterance_order")]


class PipelineStepRunMetricsSummary(models.Model):
    """步骤 4 指标：讨论整体汇总，一条/step_run。"""
    step_run = models.OneToOneField(
        PipelineStepRun,
        on_delete=models.CASCADE,
        db_column="step_run_id",
        related_name="metrics_summary",
    )
    total_utterances = models.PositiveIntegerField(default=0, db_column="total_utterances")
    total_participants = models.PositiveIntegerField(default=0, db_column="total_participants")

    class Meta:
        db_table = "pipeline_step_run_metrics_summary"
        verbose_name = "步骤指标汇总"
        verbose_name_plural = "步骤指标汇总"


class PipelineStepRunMetricsParticipant(models.Model):
    """步骤 4 指标：每位参与者的 surface/cognitive/entropy，展平为列。"""
    step_run = models.ForeignKey(
        PipelineStepRun,
        on_delete=models.CASCADE,
        db_column="step_run_id",
        related_name="metrics_participants",
    )
    participant_order = models.PositiveIntegerField(db_column="participant_order")
    speaker = models.CharField(max_length=128, blank=True, db_column="speaker")
    student_id = models.CharField(max_length=64, blank=True, db_column="student_id")
    utterance_count = models.PositiveIntegerField(default=0, db_column="utterance_count")
    frequency_ratio = models.DecimalField(
        max_digits=8, decimal_places=4, default=0, db_column="frequency_ratio"
    )
    total_duration_sec = models.DecimalField(
        max_digits=10, decimal_places=2, default=0, db_column="total_duration_sec"
    )
    avg_duration_sec = models.DecimalField(
        max_digits=10, decimal_places=2, default=0, db_column="avg_duration_sec"
    )
    total_chars = models.PositiveIntegerField(default=0, db_column="total_chars")
    speech_rate_chars_per_sec = models.DecimalField(
        max_digits=8, decimal_places=2, default=0, db_column="speech_rate_chars_per_sec"
    )
    labeled_count = models.PositiveIntegerField(default=0, db_column="labeled_count")
    BE = models.DecimalField(max_digits=8, decimal_places=4, default=0, db_column="BE")
    CDI = models.DecimalField(max_digits=8, decimal_places=4, default=0, db_column="CDI")
    IDI = models.DecimalField(max_digits=8, decimal_places=4, default=0, db_column="IDI")
    MDI = models.DecimalField(max_digits=8, decimal_places=4, default=0, db_column="MDI")
    KCI = models.DecimalField(max_digits=8, decimal_places=4, default=0, db_column="KCI")
    CCI = models.DecimalField(max_digits=8, decimal_places=4, default=0, db_column="CCI")
    entropy_raw = models.DecimalField(
        max_digits=10, decimal_places=4, default=0, db_column="entropy_raw"
    )
    entropy_normalized = models.DecimalField(
        max_digits=8, decimal_places=4, default=0, db_column="entropy_normalized"
    )
    label_counts = models.JSONField(default=dict, blank=True, db_column="label_counts")

    class Meta:
        db_table = "pipeline_step_run_metrics_participants"
        verbose_name = "步骤指标参与者"
        verbose_name_plural = "步骤指标参与者"
        ordering = ["step_run", "participant_order"]
        unique_together = [("step_run", "participant_order")]


class PipelineStepRunMetricsGroup(models.Model):
    """步骤 4 指标：小组层面，一条/step_run。"""
    step_run = models.OneToOneField(
        PipelineStepRun,
        on_delete=models.CASCADE,
        db_column="step_run_id",
        related_name="metrics_group",
    )
    total_utterances = models.PositiveIntegerField(default=0, db_column="total_utterances")
    total_labeled = models.PositiveIntegerField(default=0, db_column="total_labeled")
    entropy_raw = models.DecimalField(
        max_digits=10, decimal_places=4, default=0, db_column="entropy_raw"
    )
    entropy_normalized = models.DecimalField(
        max_digits=8, decimal_places=4, default=0, db_column="entropy_normalized"
    )
    label_counts = models.JSONField(default=dict, blank=True, db_column="label_counts")

    class Meta:
        db_table = "pipeline_step_run_metrics_group"
        verbose_name = "步骤指标小组"
        verbose_name_plural = "步骤指标小组"


class PipelineStepRunEvalGroup(models.Model):
    """步骤 5 评价：小组整体评价，一条/step_run。"""
    step_run = models.OneToOneField(
        PipelineStepRun,
        on_delete=models.CASCADE,
        db_column="step_run_id",
        related_name="eval_group",
    )
    group_evaluation = models.TextField(blank=True, db_column="group_evaluation")

    class Meta:
        db_table = "pipeline_step_run_eval_group"
        verbose_name = "步骤评价小组"
        verbose_name_plural = "步骤评价小组"


class PipelineStepRunEvalParticipant(models.Model):
    """步骤 5 评价：每位参与者的评价与建议。"""
    step_run = models.ForeignKey(
        PipelineStepRun,
        on_delete=models.CASCADE,
        db_column="step_run_id",
        related_name="eval_participants",
    )
    participant_order = models.PositiveIntegerField(db_column="participant_order")
    speaker = models.CharField(max_length=128, blank=True, db_column="speaker")
    student_id = models.CharField(max_length=64, blank=True, db_column="student_id")
    evaluation = models.TextField(blank=True, db_column="evaluation")
    suggestion = models.TextField(blank=True, db_column="suggestion")

    class Meta:
        db_table = "pipeline_step_run_eval_participants"
        verbose_name = "步骤评价参与者"
        verbose_name_plural = "步骤评价参与者"
        ordering = ["step_run", "participant_order"]
        unique_together = [("step_run", "participant_order")]