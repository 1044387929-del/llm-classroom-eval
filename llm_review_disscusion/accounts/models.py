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