import uuid
from django.db import models
from django.conf import settings

from school.models import Class, Teacher, Student


class Discussion(models.Model):
    """讨论场次，表 discussions（与 hmxy_db 中 discussions 表结构一致）"""
    id = models.CharField(max_length=100, primary_key=True)
    timestamp = models.CharField(max_length=20)
    group_id = models.CharField(max_length=10)
    subject = models.CharField(max_length=100)
    source = models.CharField(max_length=100)
    total_utterances = models.IntegerField()
    participant_count = models.IntegerField()

    # 小组指标
    group_CDI = models.DecimalField(max_digits=10, decimal_places=4, null=True, blank=True)
    group_IDI = models.DecimalField(max_digits=10, decimal_places=4, null=True, blank=True)
    group_MDI = models.DecimalField(max_digits=10, decimal_places=4, null=True, blank=True)
    group_KCI = models.DecimalField(max_digits=10, decimal_places=4, null=True, blank=True)
    group_CCI = models.DecimalField(max_digits=10, decimal_places=4, null=True, blank=True)
    group_BE = models.DecimalField(max_digits=10, decimal_places=4, null=True, blank=True)
    group_entropy_H = models.DecimalField(max_digits=10, decimal_places=4, null=True, blank=True)
    group_Ts = models.IntegerField(null=True, blank=True)
    group_fR = models.IntegerField(null=True, blank=True)
    group_fCH = models.IntegerField(null=True, blank=True)
    group_fB = models.IntegerField(null=True, blank=True)
    group_fCA = models.IntegerField(null=True, blank=True)
    group_fIRE = models.IntegerField(null=True, blank=True)
    group_fIB = models.IntegerField(null=True, blank=True)
    group_fRD = models.IntegerField(null=True, blank=True)
    group_fC = models.IntegerField(null=True, blank=True)
    group_fE = models.IntegerField(null=True, blank=True)
    group_fG = models.IntegerField(null=True, blank=True)

    ai_group_evaluation = models.TextField(blank=True)
    teacher_group_evaluation = models.TextField(blank=True)

    school_class = models.ForeignKey(
        Class,
        on_delete=models.CASCADE,
        db_column='class_id'
    )
    teacher = models.ForeignKey(
        Teacher,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_column='teacher_id',
        to_field='teacher_id',
    )

    class Meta:
        db_table = 'discussions'
        verbose_name = "讨论场次"
        verbose_name_plural = "讨论场次"

    def __str__(self):
        return f"{self.subject} ({self.id})"


class Participant(models.Model):
    """某次讨论中的参与者指标与评语，表 discussions_participant"""
    discussion = models.ForeignKey(
        Discussion,
        on_delete=models.CASCADE,
        db_column='discussion_id'
    )
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        db_column='student_id',
        to_field='student_id'
    )
    speaker_name = models.CharField(max_length=50)
    group_inner_id = models.IntegerField(null=True, blank=True)

    Ts = models.IntegerField(null=True, blank=True)
    CDI = models.DecimalField(max_digits=10, decimal_places=4, null=True, blank=True)
    IDI = models.DecimalField(max_digits=10, decimal_places=4, null=True, blank=True)
    MDI = models.DecimalField(max_digits=10, decimal_places=4, null=True, blank=True)
    KCI = models.DecimalField(max_digits=10, decimal_places=4, null=True, blank=True)
    CCI = models.DecimalField(max_digits=10, decimal_places=4, null=True, blank=True)
    BE = models.DecimalField(max_digits=10, decimal_places=4, null=True, blank=True)
    # 总发言时长（秒）
    total_duration_sec = models.DecimalField(max_digits=12, decimal_places=4, null=True, blank=True)
    # 平均每次发言时长（秒）
    avg_duration_sec = models.DecimalField(max_digits=10, decimal_places=4, null=True, blank=True)
    # 发言总字数
    total_chars = models.IntegerField(null=True, blank=True)
    # 平均语速（字/秒）
    avg_speech_rate = models.DecimalField(max_digits=8, decimal_places=4, null=True, blank=True)
    # 发言频率比（该人 Ts / 小组总 Ts）
    speech_frequency_ratio = models.DecimalField(max_digits=6, decimal_places=6, null=True, blank=True)
    # 语速时序（可选，用于图表）
    speech_rates = models.JSONField(null=True, blank=True, help_text='[[timestamp, rate], ...]')
    entropy_H = models.DecimalField(max_digits=10, decimal_places=4, null=True, blank=True)
    fR = models.IntegerField(null=True, blank=True)
    fCH = models.IntegerField(null=True, blank=True)
    fB = models.IntegerField(null=True, blank=True)
    fCA = models.IntegerField(null=True, blank=True)
    fIRE = models.IntegerField(null=True, blank=True)
    fIB = models.IntegerField(null=True, blank=True)
    fRD = models.IntegerField(null=True, blank=True)
    fC = models.IntegerField(null=True, blank=True)
    fE = models.IntegerField(null=True, blank=True)
    fG = models.IntegerField(null=True, blank=True)

    ai_evaluation = models.TextField()
    ai_suggestion = models.TextField()
    teacher_evaluation = models.TextField(blank=True)
    teacher_suggestion = models.TextField(blank=True)

    # # 参与度曲线相关（与备份中 3 个小数 + 一段 JSON 对应）
    # participation_mean = models.DecimalField(
    #     max_digits=10, decimal_places=4, null=True, blank=True
    # )
    # participation_std = models.DecimalField(
    #     max_digits=10, decimal_places=4, null=True, blank=True
    # )
    # participation_slope = models.DecimalField(
    #     max_digits=10, decimal_places=6, null=True, blank=True
    # )
    # engagement_curve = models.TextField(blank=True)  # 存 [[t, v], ...] 的 JSON 字符串

    class Meta:
        db_table = 'discussions_participant'
        verbose_name = "参与者"
        verbose_name_plural = "参与者"

    def __str__(self):
        return f"{self.speaker_name} @ {self.discussion_id}"


class Utterance(models.Model):
    """单条发言，表 discussions_utterance"""
    discussion = models.ForeignKey(
        Discussion,
        on_delete=models.CASCADE,
        db_column='discussion_id'
    )
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        db_column='student_id',
        to_field='student_id',
    )
    sequence = models.IntegerField()
    speaker_name = models.CharField(max_length=50)
    group_inner_id = models.IntegerField(null=True, blank=True)
    text = models.TextField()
    time_start = models.CharField(max_length=30)
    time_end = models.CharField(max_length=30)
    tag_code = models.CharField(max_length=20, null=True, blank=True)
    annotation_reason = models.TextField(null=True, blank=True)

    class Meta:
        db_table = 'discussions_utterance'
        ordering = ['discussion', 'sequence']
        verbose_name = "发言"
        verbose_name_plural = "发言"

    def __str__(self):
        return f"#{self.sequence} {self.speaker_name}: {self.text[:30]}..."


class BrowseHistory(models.Model):
    """浏览记录：用户在某时间浏览了某讨论"""
    USER_TYPE_CHOICES = [
        ('teacher', '教师'),
        ('student', '学生'),
    ]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, db_column='browse_history_id')
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        db_column='user_id',
    )
    username = models.CharField(max_length=150, db_column='username', blank=True)
    user_type = models.CharField(max_length=10, choices=USER_TYPE_CHOICES, default='student', db_column='user_type')
    discussion = models.ForeignKey(
        Discussion,
        on_delete=models.CASCADE,
        db_column='discussion_id',
    )
    browsed_at = models.DateTimeField(auto_now_add=True, db_column='browsed_at')

    class Meta:
        db_table = 'discussions_browse_history'
        verbose_name = "浏览记录"
        verbose_name_plural = "浏览记录"
        ordering = ['-browsed_at']
        indexes = [
            models.Index(fields=['user', '-browsed_at']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'discussion'],
                name='unique_user_discussion_browse',
            ),
        ]

    def __str__(self):
        return f"{self.user.username} @ {self.discussion_id} ({self.browsed_at})"