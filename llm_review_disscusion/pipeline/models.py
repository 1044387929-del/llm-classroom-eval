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
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        db_column="id",
        verbose_name="任务ID",
        db_comment="任务ID",
    )
    owner = models.ForeignKey(
        "accounts.User",
        on_delete=models.CASCADE,
        db_column="owner_id",
        related_name="pipeline_tasks",
        db_comment="创建人，关联 accounts.User",
    )
    # 音频文件，关联到media目录下的pipeline_audio目录
    audio = models.FileField(
        upload_to=pipeline_audio_upload_to,
        null=True,
        blank=True,
        max_length=500,
        verbose_name="音频文件",
        db_comment="音频文件路径 pipeline_audio/<task_id>.<ext>",
    )
    audio_filename = models.CharField(
        max_length=255, blank=True, db_column="audio_filename", verbose_name="原始文件名",
        db_comment="原始音频文件名",
    )
    student_ids = models.JSONField(
        default=list, db_column="student_ids", help_text="参与人学号列表",
        db_comment="参与人学号列表 JSON",
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="draft",
        db_column="status",
        db_comment="draft/pending/running/paused/completed/failed",
    )
    # 是否流式执行
    is_streaming = models.BooleanField(
        default=False,
        db_column="is_streaming",
        help_text="是否流式执行；仅草稿时可设置，开始后不可更改，便于详情页实时查看每步结果",
        db_comment="是否流式执行",
    )
    is_deep_pipeline = models.BooleanField(
        default=False,
        db_column="is_deep_pipeline",
        help_text="是否深层流水线：仅执行转录(WebSocket 实时)→精修→标注，不做指标与评价",
        db_comment="是否深层流水线(仅转录精修标注)",
    )
    current_step = models.PositiveSmallIntegerField(
        default=0,
        db_column="current_step",
        help_text="当前执行到第几步，1=转录 2=精修 3=标注 4=指标 5=评价，0=未开始",
        db_comment="当前步骤 0~5",
    )
    error_message = models.TextField(
        blank=True, db_column="error_message",
        db_comment="失败时错误详情",
    )
    language = models.CharField(
        max_length=10, default="zh", db_column="language", help_text="转录语言",
        db_comment="转录语言",
    )
    subject = models.CharField(
        max_length=100, blank=True, db_column="subject", verbose_name="科目",
        db_comment="科目",
    )
    discussion_timestamp = models.CharField(
        max_length=20, blank=True, db_column="discussion_timestamp", help_text="讨论时间",
        db_comment="讨论时间",
    )
    teacher_id = models.CharField(
        max_length=20, blank=True, db_column="teacher_id", verbose_name="教师工号",
        db_comment="教师工号",
    )
    # 班级，是 school.Class 的外键
    school_class = models.ForeignKey(
        "school.Class",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_column="school_class_id",
        related_name="pipeline_tasks",
        verbose_name="班级",
        db_comment="班级",
    )
    group_id = models.CharField(
        max_length=10, blank=True, db_column="group_id", help_text="小组 ID",
        db_comment="小组ID",
    )
    reserved_discussion_id = models.CharField(
        max_length=100,
        blank=True,
        db_column="reserved_discussion_id",
        verbose_name="预占讨论ID",
        help_text="界面生成的讨论 UUID，写入讨论表时使用",
        db_comment="预占讨论UUID",
    )
    discussion = models.ForeignKey(
        "discussions.Discussion",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_column="discussion_id",
        related_name="pipeline_tasks",
        verbose_name="关联讨论",
        help_text="五步全部完成后可关联到讨论表",
        db_comment="五步完成后关联的讨论",
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        db_column="created_at",
        verbose_name="创建时间",
        db_comment="创建时间",
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        db_column="updated_at",
        verbose_name="更新时间",
        db_comment="更新时间",
    )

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
    task = models.ForeignKey(
        PipelineTask,
        on_delete=models.CASCADE,
        db_column="task_id",
        related_name="step_runs",
        verbose_name="所属任务",
        db_comment="所属任务",
    )
    step_order = models.PositiveSmallIntegerField(
        db_column="step_order",
        verbose_name="步骤序号",
        help_text="1=转录 2=精修 3=标注 4=指标 5=评价",
        db_comment="步骤序号 1~5",
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="pending",
        db_column="status",
        verbose_name="状态",
        db_comment="pending/running/success/failed/skipped",
    )
    input_snapshot = models.JSONField(
        null=True,
        blank=True,
        db_column="input_snapshot",
        verbose_name="输入快照",
        help_text="该步骤的输入 JSON 快照",
        db_comment="该步骤输入 JSON 快照",
    )
    output = models.JSONField(
        null=True,
        blank=True,
        db_column="output",
        verbose_name="输出",
        help_text="该步骤的完整输出 JSON",
        db_comment="该步骤完整输出 JSON",
    )
    error_message = models.TextField(
        blank=True,
        db_column="error_message",
        verbose_name="错误信息",
        db_comment="错误信息",
    )
    started_at = models.DateTimeField(
        null=True,
        blank=True,
        db_column="started_at",
        verbose_name="开始时间",
        db_comment="开始时间",
    )
    finished_at = models.DateTimeField(
        null=True,
        blank=True,
        db_column="finished_at",
        verbose_name="完成时间",
        db_comment="完成时间",
    )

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
        verbose_name="所属步骤",
        db_comment="所属步骤",
    )
    chunk_order = models.PositiveIntegerField(
        db_column="chunk_order",
        verbose_name="块序号",
        help_text="流式输出块的顺序",
        db_comment="流式块序号",
    )
    payload = models.JSONField(
        db_column="payload",
        verbose_name="块内容",
        help_text="本块的 JSON 内容",
        db_comment="本块 JSON 内容",
    )

    class Meta:
        db_table = "pipeline_step_run_chunks"
        verbose_name = "流水线步骤流式块"
        verbose_name_plural = "流水线步骤流式块"
        ordering = ["step_run", "chunk_order"]
        unique_together = [("step_run", "chunk_order")]


class PipelineStepRunUtterance(models.Model):
    """步骤 1/2/3 的发言列表。"""
    step_run = models.ForeignKey(
        PipelineStepRun,
        on_delete=models.CASCADE,
        db_column="step_run_id",
        related_name="utterances",
        verbose_name="所属步骤",
        db_comment="所属步骤",
    )
    utterance_order = models.PositiveIntegerField(
        db_column="utterance_order",
        verbose_name="发言序号",
        db_comment="发言序号",
    )
    start = models.DecimalField(
        max_digits=10, decimal_places=3, default=0, db_column="start",
        verbose_name="开始时间(秒)",
        db_comment="开始时间(秒)",
    )
    end = models.DecimalField(
        max_digits=10, decimal_places=3, default=0, db_column="end",
        verbose_name="结束时间(秒)",
        db_comment="结束时间(秒)",
    )
    speaker = models.CharField(
        max_length=128, blank=True, db_column="speaker",
        verbose_name="说话人",
        db_comment="说话人",
    )
    student_id = models.CharField(
        max_length=64, blank=True, db_column="student_id",
        verbose_name="学生学号",
        db_comment="学生学号",
    )
    text = models.TextField(
        blank=True, db_column="text",
        verbose_name="发言文本",
        db_comment="发言文本",
    )
    label = models.CharField(
        max_length=16, blank=True, db_column="label",
        verbose_name="标注编码",
        db_comment="标注编码",
    )
    reason = models.TextField(
        blank=True, db_column="reason",
        verbose_name="标注原因",
        db_comment="标注原因",
    )

    class Meta:
        db_table = "pipeline_step_run_utterances"
        verbose_name = "步骤发言"
        verbose_name_plural = "步骤发言"
        ordering = ["step_run", "utterance_order"]
        unique_together = [("step_run", "utterance_order")]


class PipelineStepRunMetricsSummary(models.Model):
    """步骤 4 指标：讨论整体汇总。"""
    step_run = models.OneToOneField(
        PipelineStepRun,
        on_delete=models.CASCADE,
        db_column="step_run_id",
        related_name="metrics_summary",
        verbose_name="所属步骤",
        db_comment="所属步骤",
    )
    total_utterances = models.PositiveIntegerField(
        default=0,
        db_column="total_utterances",
        verbose_name="发言总数",
        db_comment="发言总数",
    )
    total_participants = models.PositiveIntegerField(
        default=0,
        db_column="total_participants",
        verbose_name="参与者总数",
        db_comment="参与者总数",
    )

    class Meta:
        db_table = "pipeline_step_run_metrics_summary"
        verbose_name = "步骤指标汇总"
        verbose_name_plural = "步骤指标汇总"


class PipelineStepRunMetricsParticipant(models.Model):
    """步骤 4 指标：每位参与者的 surface/cognitive/entropy。"""
    step_run = models.ForeignKey(
        PipelineStepRun,
        on_delete=models.CASCADE,
        db_column="step_run_id",
        related_name="metrics_participants",
        verbose_name="所属步骤",
        db_comment="所属步骤",
    )
    participant_order = models.PositiveIntegerField(
        db_column="participant_order",
        verbose_name="参与者序号",
        db_comment="参与者序号",
    )
    speaker = models.CharField(
        max_length=128, blank=True, db_column="speaker",
        verbose_name="说话人",
        db_comment="说话人",
    )
    student_id = models.CharField(
        max_length=64, blank=True, db_column="student_id",
        verbose_name="学生学号",
        db_comment="学生学号",
    )
    utterance_count = models.PositiveIntegerField(
        default=0, db_column="utterance_count",
        verbose_name="发言次数",
        db_comment="发言次数",
    )
    frequency_ratio = models.DecimalField(
        max_digits=8, decimal_places=4, default=0, db_column="frequency_ratio",
        verbose_name="发言频率比例",
        db_comment="发言频率比例",
    )
    total_duration_sec = models.DecimalField(
        max_digits=10, decimal_places=2, default=0, db_column="total_duration_sec",
        verbose_name="发言总时长(秒)",
        db_comment="发言总时长(秒)",
    )
    avg_duration_sec = models.DecimalField(
        max_digits=10, decimal_places=2, default=0, db_column="avg_duration_sec",
        verbose_name="平均发言时长(秒)",
        db_comment="平均发言时长(秒)",
    )
    total_chars = models.PositiveIntegerField(
        default=0, db_column="total_chars",
        verbose_name="发言总字数",
        db_comment="发言总字数",
    )
    speech_rate_chars_per_sec = models.DecimalField(
        max_digits=8, decimal_places=2, default=0, db_column="speech_rate_chars_per_sec",
        verbose_name="语速(字/秒)",
        db_comment="语速(字/秒)",
    )
    labeled_count = models.PositiveIntegerField(
        default=0, db_column="labeled_count",
        verbose_name="被标注次数",
        db_comment="被标注次数",
    )
    BE = models.DecimalField(
        max_digits=8, decimal_places=4, default=0, db_column="BE",
        verbose_name="基础表达比例",
        help_text="BE",
        db_comment="基础表达比例 BE",
    )
    CDI = models.DecimalField(
        max_digits=8, decimal_places=4, default=0, db_column="CDI",
        verbose_name="认知深度指数",
        help_text="CDI",
        db_comment="认知深度指数 CDI",
    )
    IDI = models.DecimalField(
        max_digits=8, decimal_places=4, default=0, db_column="IDI",
        verbose_name="探究驱动指数",
        help_text="IDI",
        db_comment="探究驱动指数 IDI",
    )
    MDI = models.DecimalField(
        max_digits=8, decimal_places=4, default=0, db_column="MDI",
        verbose_name="元认知指数",
        help_text="MDI",
        db_comment="元认知指数 MDI",
    )
    KCI = models.DecimalField(
        max_digits=8, decimal_places=4, default=0, db_column="KCI",
        verbose_name="知识联系指数",
        help_text="KCI",
        db_comment="知识联系指数 KCI",
    )
    CCI = models.DecimalField(
        max_digits=8, decimal_places=4, default=0, db_column="CCI",
        verbose_name="协作建构指数",
        help_text="CCI",
        db_comment="协作建构指数 CCI",
    )
    entropy_raw = models.DecimalField(
        max_digits=10, decimal_places=4, default=0, db_column="entropy_raw",
        verbose_name="信息熵(原始)",
        db_comment="信息熵(原始)",
    )
    entropy_normalized = models.DecimalField(
        max_digits=8, decimal_places=4, default=0, db_column="entropy_normalized",
        verbose_name="归一化信息熵",
        db_comment="归一化信息熵",
    )
    label_counts = models.JSONField(
        default=dict, blank=True, db_column="label_counts",
        verbose_name="各类编码条数",
        help_text="各标签编码的计数 dict",
        db_comment="各标签编码计数 dict",
    )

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
        verbose_name="所属步骤",
        db_comment="所属步骤",
    )
    total_utterances = models.PositiveIntegerField(
        default=0, db_column="total_utterances",
        verbose_name="发言总数",
        db_comment="发言总数",
    )
    total_labeled = models.PositiveIntegerField(
        default=0, db_column="total_labeled",
        verbose_name="被标注总数",
        db_comment="被标注总数",
    )
    entropy_raw = models.DecimalField(
        max_digits=10, decimal_places=4, default=0, db_column="entropy_raw",
        verbose_name="信息熵(原始)",
        db_comment="信息熵(原始)",
    )
    entropy_normalized = models.DecimalField(
        max_digits=8, decimal_places=4, default=0, db_column="entropy_normalized",
        verbose_name="归一化信息熵",
        db_comment="归一化信息熵",
    )
    label_counts = models.JSONField(
        default=dict, blank=True, db_column="label_counts",
        verbose_name="各类编码条数",
        help_text="各标签编码的计数 dict",
        db_comment="各标签编码计数 dict",
    )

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
        verbose_name="所属步骤",
        db_comment="所属步骤",
    )
    group_evaluation = models.TextField(
        blank=True,
        db_column="group_evaluation",
        verbose_name="小组整体评价",
        db_comment="小组整体评价",
    )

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
        verbose_name="所属步骤",
        db_comment="所属步骤",
    )
    participant_order = models.PositiveIntegerField(
        db_column="participant_order",
        verbose_name="参与者序号",
        db_comment="参与者序号",
    )
    speaker = models.CharField(
        max_length=128, blank=True, db_column="speaker",
        verbose_name="说话人",
        db_comment="说话人",
    )
    student_id = models.CharField(
        max_length=64, blank=True, db_column="student_id",
        verbose_name="学生学号",
        db_comment="学生学号",
    )
    evaluation = models.TextField(
        blank=True, db_column="evaluation",
        verbose_name="评价",
        db_comment="评价",
    )
    suggestion = models.TextField(
        blank=True, db_column="suggestion",
        verbose_name="建议",
        db_comment="建议",
    )

    class Meta:
        db_table = "pipeline_step_run_eval_participants"
        verbose_name = "步骤评价参与者"
        verbose_name_plural = "步骤评价参与者"
        # 按照步骤运行对象和参与者序号排序
        ordering = ["step_run", "participant_order"]
        # 唯一约束，也就是说一个步骤运行对象只能有一个参与者评价
        unique_together = [("step_run", "participant_order")]
