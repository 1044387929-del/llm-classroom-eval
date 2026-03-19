import uuid
from django.db import models
from django.conf import settings

from school.models import Class, Teacher, Student


class Discussion(models.Model):
    """讨论场次，表 discussions（与 hmxy_db 中 discussions 表结构一致）"""
    id = models.CharField(
        max_length=100,
        primary_key=True,
        verbose_name='讨论ID',
        help_text='讨论场次唯一标识，如 UUID',
        db_comment='讨论场次唯一标识，如 UUID',
    )
    timestamp = models.CharField(
        max_length=20,
        verbose_name='时间戳',
        help_text='讨论发生时间标识',
        db_comment='讨论发生时间标识',
    )
    group_id = models.CharField(
        max_length=10,
        verbose_name='小组ID',
        db_comment='小组ID',
    )
    subject = models.CharField(
        max_length=100,
        verbose_name='科目',
        db_comment='科目',
    )
    source = models.CharField(
        max_length=100,
        verbose_name='来源',
        help_text='数据来源标识',
        db_comment='数据来源标识',
    )
    total_utterances = models.IntegerField(
        verbose_name='发言总数',
        db_comment='发言总数',
    )
    participant_count = models.IntegerField(
        verbose_name='参与者人数',
        db_comment='参与者人数',
    )

    # 小组指标（小组层面汇总）
    group_CDI = models.DecimalField(
        max_digits=10, decimal_places=4, null=True, blank=True,
        verbose_name='小组认知深度指数',
        help_text='CDI = 小组层面认知深度指数',
        db_comment='小组认知深度指数 CDI',
    )
    group_IDI = models.DecimalField(
        max_digits=10, decimal_places=4, null=True, blank=True,
        verbose_name='小组探究驱动指数',
        help_text='IDI = 小组层面探究驱动指数',
        db_comment='小组探究驱动指数 IDI',
    )
    group_MDI = models.DecimalField(
        max_digits=10, decimal_places=4, null=True, blank=True,
        verbose_name='小组元认知指数',
        help_text='MDI = 小组层面元认知指数',
        db_comment='小组元认知指数 MDI',
    )
    group_KCI = models.DecimalField(
        max_digits=10, decimal_places=4, null=True, blank=True,
        verbose_name='小组知识联系指数',
        help_text='KCI = 小组层面知识联系指数',
        db_comment='小组知识联系指数 KCI',
    )
    group_CCI = models.DecimalField(
        max_digits=10, decimal_places=4, null=True, blank=True,
        verbose_name='小组协作建构指数',
        help_text='CCI = 小组层面协作建构指数',
        db_comment='小组协作建构指数 CCI',
    )
    group_BE = models.DecimalField(
        max_digits=10, decimal_places=4, null=True, blank=True,
        verbose_name='小组基础表达比例',
        help_text='BE = 小组层面基础表达占比',
        db_comment='小组基础表达比例 BE',
    )
    group_entropy_H = models.DecimalField(
        max_digits=10, decimal_places=4, null=True, blank=True,
        verbose_name='小组信息熵',
        help_text='小组层面发言分布信息熵',
        db_comment='小组层面发言分布信息熵',
    )
    group_Ts = models.IntegerField(
        null=True, blank=True,
        verbose_name='小组发言总次数',
        help_text='Ts = 小组内发言总次数',
        db_comment='小组内发言总次数 Ts',
    )
    group_fR = models.IntegerField(null=True, blank=True, verbose_name='小组编码fR条数', help_text='小组层面某类编码计数', db_comment='小组编码fR条数')
    group_fCH = models.IntegerField(null=True, blank=True, verbose_name='小组编码fCH条数', help_text='小组层面某类编码计数', db_comment='小组编码fCH条数')
    group_fB = models.IntegerField(null=True, blank=True, verbose_name='小组编码fB条数', help_text='小组层面某类编码计数', db_comment='小组编码fB条数')
    group_fCA = models.IntegerField(null=True, blank=True, verbose_name='小组编码fCA条数', help_text='小组层面某类编码计数', db_comment='小组编码fCA条数')
    group_fIRE = models.IntegerField(null=True, blank=True, verbose_name='小组编码fIRE条数', help_text='小组层面某类编码计数', db_comment='小组编码fIRE条数')
    group_fIB = models.IntegerField(null=True, blank=True, verbose_name='小组编码fIB条数', help_text='小组层面某类编码计数', db_comment='小组编码fIB条数')
    group_fRD = models.IntegerField(null=True, blank=True, verbose_name='小组编码fRD条数', help_text='小组层面某类编码计数', db_comment='小组编码fRD条数')
    group_fC = models.IntegerField(null=True, blank=True, verbose_name='小组编码fC条数', help_text='小组层面某类编码计数', db_comment='小组编码fC条数')
    group_fE = models.IntegerField(null=True, blank=True, verbose_name='小组编码fE条数', help_text='小组层面某类编码计数', db_comment='小组编码fE条数')
    group_fG = models.IntegerField(null=True, blank=True, verbose_name='小组编码fG条数', help_text='小组层面某类编码计数', db_comment='小组编码fG条数')

    ai_group_evaluation = models.TextField(
        blank=True,
        verbose_name='AI小组评价',
        db_comment='AI小组评价',
    )
    teacher_group_evaluation = models.TextField(
        blank=True,
        verbose_name='教师小组评价',
        db_comment='教师小组评价',
    )

    school_class = models.ForeignKey(
        Class,
        on_delete=models.CASCADE,
        db_column='class_id',
        verbose_name='所属班级',
        db_comment='所属班级',
    )
    teacher = models.ForeignKey(
        Teacher,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_column='teacher_id',
        to_field='teacher_id',
        verbose_name='负责教师',
        db_comment='负责教师',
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
        db_column='discussion_id',
        verbose_name='讨论场次',
        db_comment='讨论场次',
    )
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        db_column='student_id',
        to_field='student_id',
        verbose_name='学生',
        db_comment='学生',
    )
    speaker_name = models.CharField(
        max_length=50,
        verbose_name='发言人姓名',
        db_comment='发言人姓名',
    )
    group_inner_id = models.IntegerField(
        null=True,
        blank=True,
        verbose_name='组内序号',
        db_comment='组内序号',
    )

    Ts = models.IntegerField(
        null=True, blank=True,
        verbose_name='发言次数',
        help_text='该参与者在本场讨论中的发言次数',
        db_comment='本场讨论发言次数',
    )
    CDI = models.DecimalField(
        max_digits=10, decimal_places=4, null=True, blank=True,
        verbose_name='认知深度指数',
        help_text='CDI = 认知深度指数',
        db_comment='认知深度指数 CDI',
    )
    IDI = models.DecimalField(
        max_digits=10, decimal_places=4, null=True, blank=True,
        verbose_name='探究驱动指数',
        help_text='IDI = 探究驱动指数',
        db_comment='探究驱动指数 IDI',
    )
    MDI = models.DecimalField(
        max_digits=10, decimal_places=4, null=True, blank=True,
        verbose_name='元认知指数',
        help_text='MDI = 元认知指数',
        db_comment='元认知指数 MDI',
    )
    KCI = models.DecimalField(
        max_digits=10, decimal_places=4, null=True, blank=True,
        verbose_name='知识联系指数',
        help_text='KCI = 知识联系指数',
        db_comment='知识联系指数 KCI',
    )
    CCI = models.DecimalField(
        max_digits=10, decimal_places=4, null=True, blank=True,
        verbose_name='协作建构指数',
        help_text='CCI = 协作建构指数',
        db_comment='协作建构指数 CCI',
    )
    BE = models.DecimalField(
        max_digits=10, decimal_places=4, null=True, blank=True,
        verbose_name='基础表达比例',
        help_text='BE = 基础表达占比',
        db_comment='基础表达比例 BE',
    )
    total_duration_sec = models.DecimalField(
        max_digits=12, decimal_places=4, null=True, blank=True,
        verbose_name='总发言时长(秒)',
        db_comment='总发言时长(秒)',
    )
    avg_duration_sec = models.DecimalField(
        max_digits=10, decimal_places=4, null=True, blank=True,
        verbose_name='平均每次发言时长(秒)',
        db_comment='平均每次发言时长(秒)',
    )
    total_chars = models.IntegerField(
        null=True, blank=True,
        verbose_name='发言总字数',
        db_comment='发言总字数',
    )
    avg_speech_rate = models.DecimalField(
        max_digits=8, decimal_places=4, null=True, blank=True,
        verbose_name='平均语速(字/秒)',
        db_comment='平均语速(字/秒)',
    )
    speech_frequency_ratio = models.DecimalField(
        max_digits=6, decimal_places=6, null=True, blank=True,
        verbose_name='发言频率比',
        help_text='该人 Ts / 小组总 Ts',
        db_comment='发言频率比 该人Ts/小组总Ts',
    )
    speech_rates = models.JSONField(
        null=True, blank=True,
        verbose_name='语速时序',
        help_text='[[timestamp, rate], ...]，用于图表',
        db_comment='语速时序 [[t, rate], ...]',
    )
    entropy_H = models.DecimalField(
        max_digits=10, decimal_places=4, null=True, blank=True,
        verbose_name='信息熵',
        db_comment='信息熵',
    )
    fR = models.IntegerField(null=True, blank=True, verbose_name='编码fR条数', help_text='某类发言编码计数', db_comment='编码fR条数')
    fCH = models.IntegerField(null=True, blank=True, verbose_name='编码fCH条数', help_text='某类发言编码计数', db_comment='编码fCH条数')
    fB = models.IntegerField(null=True, blank=True, verbose_name='编码fB条数', help_text='某类发言编码计数', db_comment='编码fB条数')
    fCA = models.IntegerField(null=True, blank=True, verbose_name='编码fCA条数', help_text='某类发言编码计数', db_comment='编码fCA条数')
    fIRE = models.IntegerField(null=True, blank=True, verbose_name='编码fIRE条数', help_text='某类发言编码计数', db_comment='编码fIRE条数')
    fIB = models.IntegerField(null=True, blank=True, verbose_name='编码fIB条数', help_text='某类发言编码计数', db_comment='编码fIB条数')
    fRD = models.IntegerField(null=True, blank=True, verbose_name='编码fRD条数', help_text='某类发言编码计数', db_comment='编码fRD条数')
    fC = models.IntegerField(null=True, blank=True, verbose_name='编码fC条数', help_text='某类发言编码计数', db_comment='编码fC条数')
    fE = models.IntegerField(null=True, blank=True, verbose_name='编码fE条数', help_text='某类发言编码计数', db_comment='编码fE条数')
    fG = models.IntegerField(null=True, blank=True, verbose_name='编码fG条数', help_text='某类发言编码计数', db_comment='编码fG条数')

    ai_evaluation = models.TextField(verbose_name='AI评价', db_comment='AI评价')
    ai_suggestion = models.TextField(verbose_name='AI建议', db_comment='AI建议')
    teacher_evaluation = models.TextField(blank=True, verbose_name='教师评价', db_comment='教师评价')
    teacher_suggestion = models.TextField(blank=True, verbose_name='教师建议', db_comment='教师建议')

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
        db_column='discussion_id',
        verbose_name='讨论场次',
        db_comment='讨论场次',
    )
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        db_column='student_id',
        to_field='student_id',
        verbose_name='学生',
        db_comment='学生',
    )
    sequence = models.IntegerField(verbose_name='发言序号', db_comment='发言序号')
    speaker_name = models.CharField(max_length=50, verbose_name='发言人姓名', db_comment='发言人姓名')
    group_inner_id = models.IntegerField(null=True, blank=True, verbose_name='组内序号', db_comment='组内序号')
    text = models.TextField(verbose_name='发言内容', db_comment='发言内容')
    time_start = models.CharField(max_length=30, verbose_name='开始时间', db_comment='开始时间')
    time_end = models.CharField(max_length=30, verbose_name='结束时间', db_comment='结束时间')
    tag_code = models.CharField(
        max_length=20, null=True, blank=True,
        verbose_name='标注编码',
        help_text='发言的标注/标签代码',
        db_comment='发言标注/标签代码',
    )
    annotation_reason = models.TextField(
        null=True, blank=True,
        verbose_name='标注理由',
        db_comment='标注理由',
    )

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
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        db_column='browse_history_id',
        verbose_name='记录ID',
        db_comment='浏览记录ID',
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        db_column='user_id',
        verbose_name='用户',
        db_comment='用户',
    )
    username = models.CharField(
        max_length=150,
        db_column='username',
        blank=True,
        verbose_name='用户名',
        db_comment='用户名',
    )
    user_type = models.CharField(
        max_length=10,
        choices=USER_TYPE_CHOICES,
        default='student',
        db_column='user_type',
        verbose_name='用户类型',
        db_comment='用户类型 teacher/student',
    )
    discussion = models.ForeignKey(
        Discussion,
        on_delete=models.CASCADE,
        db_column='discussion_id',
        verbose_name='讨论场次',
        db_comment='讨论场次',
    )
    browsed_at = models.DateTimeField(
        auto_now_add=True,
        db_column='browsed_at',
        verbose_name='浏览时间',
        db_comment='浏览时间',
    )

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