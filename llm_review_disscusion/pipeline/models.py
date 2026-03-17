"""
流水线任务及步骤模型。表名与原 accounts 中一致，迁移时使用 SeparateDatabaseAndState 保持现有表。

PipelineTask
表示：一次完整的流水线任务。
和外部关系：属于一个用户（owner），可属于一个班级、可关联一个讨论。
PipelineStepRun

表示：这个任务下的「某一步」的执行记录（共 5 步，所以通常 5 条）。
和 Task：多对一，多条 StepRun 属于同一个 Task。
下面这些，都是「挂在某一条 StepRun 上」的（都通过外键指向 PipelineStepRun）：

Chunk：这一步的流式输出块（多对一）。
Utterance：这一步的发言列表，用于 1/2/3 步（多对一）。
MetricsSummary：这一步的整体指标汇总，用于第 4 步（一对一）。
MetricsParticipant：第 4 步每人指标（多对一）。
MetricsGroup：第 4 步小组指标（一对一）。
EvalGroup：第 5 步小组评价（一对一）。
EvalParticipant：第 5 步每人评价与建议（多对一）。
"""
import uuid
from django.db import models
from typing import Final, Dict, Literal, Optional, Any, Union, Set, List, Tuple, Iterable, Iterator, Generator, Callable, Coroutine, TypeVar, Generic, Optional, Any, Final, Dict, List, Tuple, Set, Union, Iterable, Iterator, Generator, Callable, Coroutine, TypeVar, Generic

def pipeline_audio_upload_to(instance, filename):
    """流水线音频保存路径：pipeline_audio/<task_id>.<扩展名>"""
    ext = (filename or "").split(".")[-1].lower() if "." in (filename or "") else "wav"
    if ext not in ("wav", "mp3", "ogg", "flac", "m4a", "webm"):
        ext = "wav"
    return f"pipeline_audio/{instance.id}.{ext}"


class PipelineTask(models.Model):
    """流水线任务：创建后为 draft，填好参数与文件后点击开始则异步执行五步，中间结果在 PipelineStepRun，全部成功后可写讨论表。"""
    # 状态选择
    STATUS_CHOICES: Final[List] = [
        ("draft", "草稿"),
        ("pending", "待执行"),
        ("running", "执行中"),
        ("paused", "已暂停"),
        ("completed", "已完成"),
        ("failed", "失败"),
    ]
    # 任务ID
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, db_column="id")
    # 用户，关联accounts.User表，也就是说一个用户可以创建多个任务
    # 如果删除了某个用户，则该用户创建的所有任务都会被删除
    owner = models.ForeignKey(
        "accounts.User",
        on_delete=models.CASCADE,
        db_column="owner_id",
        # 关联名称，用于反向查询
        related_name="pipeline_tasks",
    )
    # 音频文件，关联到media目录下的pipeline_audio目录
    audio = models.FileField(
        upload_to=pipeline_audio_upload_to,
        null=True,
        blank=True,
        # 最大长度指的是音频文件路径的最大长度，也就是500个字符
        max_length=500,
        verbose_name="音频文件",
    )
    # 音频文件名
    audio_filename = models.CharField(max_length=255, blank=True, db_column="audio_filename", verbose_name="原始文件名")
    # 参与人学号列表
    student_ids = models.JSONField(default=list, db_column="student_ids", help_text="参与人学号列表")
    # 状态
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="draft",
        db_column="status",
    )
    # 是否流式执行
    is_streaming = models.BooleanField(
        default=False,
        db_column="is_streaming",
        help_text="是否流式执行；仅草稿时可设置，开始后不可更改，便于详情页实时查看每步结果",
    )
    # 是否深层流水线
    is_deep_pipeline = models.BooleanField(
        default=False,
        db_column="is_deep_pipeline",
        help_text="是否深层流水线：仅执行转录(WebSocket 实时)→精修→标注，不做指标与评价",
    )
    # 当前执行到第几步
    current_step = models.PositiveSmallIntegerField(
        default=0,
        db_column="current_step",
        help_text="当前执行到第几步，1=转录 2=精修 3=标注 4=指标 5=评价，0=未开始",
    )
    # 错误信息
    error_message = models.TextField(blank=True, db_column="error_message")
    # 转录语言
    language = models.CharField(max_length=10, default="zh", db_column="language", help_text="转录语言")
    # 科目
    subject = models.CharField(max_length=100, blank=True, db_column="subject", verbose_name="科目")
    # 讨论时间
    discussion_timestamp = models.CharField(max_length=20, blank=True, db_column="discussion_timestamp", help_text="讨论时间")
    # 教师工号
    teacher_id = models.CharField(max_length=20, blank=True, db_column="teacher_id", verbose_name="教师工号")
    # 班级，是 school.Class 的外键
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
        help_text="界面生成的讨论 UUID，写入讨论表时使用",
    )
    discussion = models.ForeignKey(
        "discussions.Discussion",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_column="discussion_id",
        related_name="pipeline_tasks",
        help_text="五步全部完成后可关联到讨论表",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_column="created_at")
    updated_at = models.DateTimeField(auto_now=True, db_column="updated_at")

    class Meta:
        db_table = "pipeline_tasks"
        verbose_name = "流水线任务"
        verbose_name_plural = "流水线任务"
        ordering = ["-created_at"]

# 
# 转录步骤
PIPELINE_STEP_TRANSCRIBE: Final[int] = 1
# 精修步骤
PIPELINE_STEP_REFINE: Final[int] = 2
# 标注步骤
PIPELINE_STEP_LABEL: Final[int] = 3
# 指标步骤
PIPELINE_STEP_METRICS: Final[int] = 4
# 评价步骤
PIPELINE_STEP_EVALUATION: Final[int] = 5
# 步骤名称
PIPELINE_STEP_NAMES: Final[Dict[int, str]] = {
    # 转录步骤名称
    PIPELINE_STEP_TRANSCRIBE: "转录",
    # 精修步骤名称
    PIPELINE_STEP_REFINE: "精修",
    # 标注步骤名称
    PIPELINE_STEP_LABEL: "标注",
    # 指标步骤名称
    PIPELINE_STEP_METRICS: "指标",
    # 评价步骤名称
    PIPELINE_STEP_EVALUATION: "评价",
}


class PipelineStepRun(models.Model):
    """
    流水线单步执行记录。用于记录流水线每一步的执行情况。
    对于前端而言，可以实时查看每一步的执行情况，以及最终的执行结果。
    @param task: PipelineTask 任务对象
    @param step_order: 步骤序号
    @param status: 状态
    @param input_snapshot: 输入快照
    @param output: 输出
    @param error_message: 错误信息
    @param started_at: 开始时间
    @param finished_at: 完成时间
    """
    STATUS_CHOICES = [
        ("pending", "待执行"),
        ("running", "执行中"),
        ("success", "成功"),
        ("failed", "失败"),
        ("skipped", "已跳过"),
    ]
    # 任务，关联到PipelineTask表，也就是说一个任务可以有多个步骤运行
    task = models.ForeignKey(
        PipelineTask,
        on_delete=models.CASCADE,
        db_column="task_id",
        related_name="step_runs",
    )
    # 步骤序号，这个PositiveSmallIntegerField是一种整数类型，用于表示步骤的序号，范围是0到65535
    step_order = models.PositiveSmallIntegerField(db_column="step_order")
    # 状态，是一种字符串类型，用于表示步骤的运行状态，长度是20个字符
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending", db_column="status")
    # 输入快照，是一种JSON类型，用于表示步骤的输入快照，可以为空
    input_snapshot = models.JSONField(null=True, blank=True, db_column="input_snapshot")
    # 输出，是一种JSON类型，用于表示步骤的输出，可以为空
    output = models.JSONField(null=True, blank=True, db_column="output")
    # 错误信息，是一种文本类型，用于表示步骤的错误信息，可以为空
    error_message = models.TextField(blank=True, db_column="error_message")
    # 开始时间，是一种日期时间类型，用于表示步骤的开始时间，可以为空
    started_at = models.DateTimeField(null=True, blank=True, db_column="started_at")
    # 完成时间，是一种日期时间类型，用于表示步骤的完成时间，可以为空
    finished_at = models.DateTimeField(null=True, blank=True, db_column="finished_at")

    class Meta:
        db_table = "pipeline_step_runs"
        verbose_name = "流水线步骤"
        verbose_name_plural = "流水线步骤"
        ordering = ["task", "step_order"]
        unique_together = [("task", "step_order")]


class PipelineStepRunChunk(models.Model):
    """
    流式步骤的增量输出。用于记录流水线每一步的增量输出。
    @param step_run: PipelineStepRun 步骤运行对象
    @param chunk_order: 块序号
    @param payload: 块内容
    """
    step_run = models.ForeignKey(
        PipelineStepRun,
        on_delete=models.CASCADE,
        db_column="step_run_id",
        related_name="chunks",
    )
    chunk_order = models.PositiveIntegerField(db_column="chunk_order")
    payload = models.JSONField(db_column="payload")

    class Meta:
        db_table = "pipeline_step_run_chunks"
        verbose_name = "流水线步骤流式块"
        verbose_name_plural = "流水线步骤流式块"
        ordering = ["step_run", "chunk_order"]
        unique_together = [("step_run", "chunk_order")]


class PipelineStepRunUtterance(models.Model):
    """步骤 1/2/3 的发言列表。"""
    # 步骤运行对象，关联到PipelineStepRun表，也就是说一个步骤运行对象可以有多个发言
    step_run = models.ForeignKey(
        PipelineStepRun,
        on_delete=models.CASCADE,
        db_column="step_run_id",
        related_name="utterances",
    )
    # 发言序号，这是一种整数类型，用于表示发言的序号，范围是0到65535
    utterance_order = models.PositiveIntegerField(db_column="utterance_order")
    # 开始时间，这是一种小数类型，用于表示发言的开始时间，范围是0到10位小数
    start = models.DecimalField(max_digits=10, decimal_places=3, default=0, db_column="start")
    # 结束时间，这是一种小数类型，用于表示发言的结束时间，范围是0到10位小数
    end = models.DecimalField(max_digits=10, decimal_places=3, default=0, db_column="end")
    # 说话人，这是一种字符串类型，用于表示发言的说话人，长度是128个字符
    speaker = models.CharField(max_length=128, blank=True, db_column="speaker")
    # 学生学号，这是一种字符串类型，用于表示发言的学生学号，长度是64个字符
    student_id = models.CharField(max_length=64, blank=True, db_column="student_id")
    # 发言文本，这是一种文本类型，用于表示发言的文本，可以为空
    text = models.TextField(blank=True, db_column="text")
    # 标注，这是一种字符串类型，用于表示发言的标注，长度是16个字符
    label = models.CharField(max_length=16, blank=True, db_column="label")
    # 标注原因，这是一种文本类型，用于表示发言的标注原因，可以为空
    reason = models.TextField(blank=True, db_column="reason")

    class Meta:
        db_table = "pipeline_step_run_utterances"
        verbose_name = "步骤发言"
        verbose_name_plural = "步骤发言"
        ordering = ["step_run", "utterance_order"]
        unique_together = [("step_run", "utterance_order")]


class PipelineStepRunMetricsSummary(models.Model):
    """步骤 4 指标：讨论整体汇总。"""
    # 这里所谓一对一，就是说一个步骤运行对象只能有一个指标汇总
    step_run = models.OneToOneField(
        PipelineStepRun,
        on_delete=models.CASCADE,
        db_column="step_run_id",
        related_name="metrics_summary",
    )
    # 发言总数，这是一种整数类型，用于表示发言的总数，范围是0到65535
    total_utterances = models.PositiveIntegerField(default=0, db_column="total_utterances")
    # 参与者总数，这是一种整数类型，用于表示参与者的总数，范围是0到65535
    total_participants = models.PositiveIntegerField(default=0, db_column="total_participants")

    class Meta:
        db_table = "pipeline_step_run_metrics_summary"
        verbose_name = "步骤指标汇总"
        verbose_name_plural = "步骤指标汇总"


class PipelineStepRunMetricsParticipant(models.Model):
    """步骤 4 指标：每位参与者的 surface/cognitive/entropy。"""
    # 步骤运行对象，关联到PipelineStepRun表，也就是说一个步骤运行对象可以有多个参与者
    step_run = models.ForeignKey(
        PipelineStepRun,
        on_delete=models.CASCADE,
        db_column="step_run_id",
        related_name="metrics_participants",
    )
    # 参与者序号
    participant_order = models.PositiveIntegerField(db_column="participant_order")
    # 说话人
    speaker = models.CharField(max_length=128, blank=True, db_column="speaker")
    # 学生学号
    student_id = models.CharField(max_length=64, blank=True, db_column="student_id")
    # 发言次数
    utterance_count = models.PositiveIntegerField(default=0, db_column="utterance_count")
    # 发言频率比例
    frequency_ratio = models.DecimalField(max_digits=8, decimal_places=4, default=0, db_column="frequency_ratio")
    # 发言总时长
    total_duration_sec = models.DecimalField(max_digits=10, decimal_places=2, default=0, db_column="total_duration_sec")
    # 平均发言时长
    avg_duration_sec = models.DecimalField(max_digits=10, decimal_places=2, default=0, db_column="avg_duration_sec")
    # 发言总字数
    total_chars = models.PositiveIntegerField(default=0, db_column="total_chars")
    # 语速
    speech_rate_chars_per_sec = models.DecimalField(
        max_digits=8, decimal_places=2, default=0, db_column="speech_rate_chars_per_sec"
    )
    # 被标注次数
    labeled_count = models.PositiveIntegerField(default=0, db_column="labeled_count")
    # 基础表达比例
    BE = models.DecimalField(max_digits=8, decimal_places=4, default=0, db_column="BE")
    # 认知深度指数
    CDI = models.DecimalField(max_digits=8, decimal_places=4, default=0, db_column="CDI")
    # 探究驱动指数
    IDI = models.DecimalField(max_digits=8, decimal_places=4, default=0, db_column="IDI")
    # 元认知指数
    MDI = models.DecimalField(max_digits=8, decimal_places=4, default=0, db_column="MDI")
    # 知识联系指数
    KCI = models.DecimalField(max_digits=8, decimal_places=4, default=0, db_column="KCI")
    # 协作建构指数
    CCI = models.DecimalField(max_digits=8, decimal_places=4, default=0, db_column="CCI")
    # 信息熵
    entropy_raw = models.DecimalField(max_digits=10, decimal_places=4, default=0, db_column="entropy_raw")
    # 归一化信息熵
    entropy_normalized = models.DecimalField(max_digits=8, decimal_places=4, default=0, db_column="entropy_normalized")
    # 各类编码条数
    label_counts = models.JSONField(default=dict, blank=True, db_column="label_counts")

    class Meta:
        db_table = "pipeline_step_run_metrics_participants"
        verbose_name = "步骤指标参与者"
        verbose_name_plural = "步骤指标参与者"
        ordering = ["step_run", "participant_order"]
        unique_together = [("step_run", "participant_order")]


class PipelineStepRunMetricsGroup(models.Model):
    """步骤 4 指标：小组层面。"""
    step_run = models.OneToOneField(
        PipelineStepRun,
        on_delete=models.CASCADE,
        db_column="step_run_id",
        related_name="metrics_group",
    )
    # 发言总数
    total_utterances = models.PositiveIntegerField(default=0, db_column="total_utterances")
    # 被标注总数
    total_labeled = models.PositiveIntegerField(default=0, db_column="total_labeled")
    # 信息熵
    entropy_raw = models.DecimalField(max_digits=10, decimal_places=4, default=0, db_column="entropy_raw")
    # 归一化信息熵
    entropy_normalized = models.DecimalField(max_digits=8, decimal_places=4, default=0, db_column="entropy_normalized")
    # 各类编码条数
    label_counts = models.JSONField(default=dict, blank=True, db_column="label_counts")

    class Meta:
        db_table = "pipeline_step_run_metrics_group"
        verbose_name = "步骤指标小组"
        verbose_name_plural = "步骤指标小组"


class PipelineStepRunEvalGroup(models.Model):
    """步骤 5 评价：小组整体评价。"""
    step_run: models.OneToOneField[PipelineStepRun, Any] = models.OneToOneField(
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
    # 挂在某一条 StepRun 上，多对一
    step_run = models.ForeignKey(
        PipelineStepRun,
        on_delete=models.CASCADE,
        db_column="step_run_id",
        related_name="eval_participants",
    )
    # 参与者序号
    participant_order = models.PositiveIntegerField(db_column="participant_order")
    # 说话人
    speaker = models.CharField(max_length=128, blank=True, db_column="speaker")
    # 学生学号
    student_id = models.CharField(max_length=64, blank=True, db_column="student_id")
    # 评价，这是一种文本类型，用于表示参与者的评价，可以为空
    evaluation = models.TextField(blank=True, db_column="evaluation")
    # 建议，这是一种文本类型，用于表示参与者的建议，可以为空
    suggestion = models.TextField(blank=True, db_column="suggestion")

    class Meta:
        db_table = "pipeline_step_run_eval_participants"
        verbose_name = "步骤评价参与者"
        verbose_name_plural = "步骤评价参与者"
        # 按照步骤运行对象和参与者序号排序
        ordering = ["step_run", "participant_order"]
        # 唯一约束，也就是说一个步骤运行对象只能有一个参与者评价
        unique_together = [("step_run", "participant_order")]
