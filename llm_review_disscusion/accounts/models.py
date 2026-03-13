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


class TranscriptionJob(models.Model):
    """音频转录任务记录，用于后台查看与持久化（关浏览器后仍可查）。发言存于 TranscriptionUtterance，无 result 列。"""
    STATUS_CHOICES = [
        ('running', '进行中'),
        ('done', '已完成'),
        ('cancelled', '已取消'),
    ]
    id = models.UUIDField(primary_key=True, editable=False)
    owner = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        db_column='owner_id',
        related_name='transcription_jobs',
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='running', db_column='status')
    audio_filename = models.CharField(max_length=255, blank=True, db_column='audio_filename')
    student_ids = models.JSONField(default=list, db_column='student_ids', help_text='参与人学号列表')
    error = models.TextField(blank=True, db_column='error')
    created_at = models.DateTimeField(auto_now_add=True, db_column='created_at')
    updated_at = models.DateTimeField(auto_now=True, db_column='updated_at')

    class Meta:
        db_table = 'transcription_jobs'
        verbose_name = '转录任务'
        verbose_name_plural = '转录任务'
        ordering = ['-created_at']


class TranscriptionUtterance(models.Model):
    """转录发言，表 transcription_job_utterances。粗糙=layer=0, node_index=1。流水线启用后仅转录步写入此处。"""
    job = models.ForeignKey(
        TranscriptionJob,
        on_delete=models.CASCADE,
        db_column='job_id',
        related_name='utterances',
    )
    layer = models.PositiveIntegerField(db_column='layer', default=0, help_text='第几层，0=粗糙文本')
    node_index = models.PositiveIntegerField(db_column='node_index', default=1, help_text='该层第几个节点，从 1 开始')
    order = models.PositiveIntegerField(db_column='order', default=1, help_text='该节点内发言顺序，从 1 开始')
    speaker = models.CharField(max_length=128, blank=True, db_column='speaker')
    student_id = models.CharField(max_length=64, blank=True, db_column='student_id')
    start = models.FloatField(default=0, db_column='start', help_text='开始时间（秒）')
    end = models.FloatField(default=0, db_column='end', help_text='结束时间（秒）')
    text = models.TextField(blank=True, db_column='text')

    class Meta:
        db_table = 'transcription_job_utterances'
        verbose_name = '转录发言'
        verbose_name_plural = '转录发言'
        ordering = ['job', 'layer', 'node_index', 'order']
        unique_together = [('job', 'layer', 'node_index', 'order')]


# 流水线步骤类型（与 FastAPI 接口对应）
PIPELINE_STEP_TRANSCRIBE = 'transcribe'
PIPELINE_STEP_REFINE = 'refine'
PIPELINE_STEP_LABEL = 'label'
PIPELINE_STEP_METRICS = 'metrics'
PIPELINE_STEP_EVALUATION = 'evaluation'
PIPELINE_STEP_TYPES = [
    (PIPELINE_STEP_TRANSCRIBE, '转录'),
    (PIPELINE_STEP_REFINE, '精修'),
    (PIPELINE_STEP_LABEL, '标注'),
    (PIPELINE_STEP_METRICS, '指标'),
    (PIPELINE_STEP_EVALUATION, '评价'),
]


class PipelineRun(models.Model):
    """一次流水线执行：关联某转录任务，按步骤顺序执行（转录→精修→标注→指标→评价）。"""
    STATUS_CHOICES = [
        ('pending', '待执行'),
        ('running', '执行中'),
        ('paused', '已暂停'),
        ('completed', '已完成'),
        ('failed', '失败'),
    ]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, db_column='pipeline_run_id')
    job = models.ForeignKey(
        TranscriptionJob,
        on_delete=models.CASCADE,
        db_column='job_id',
        related_name='pipeline_runs',
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', db_column='status')
    current_step_index = models.PositiveIntegerField(default=0, db_column='current_step_index', help_text='下一待执行步骤序号，1-based')
    created_at = models.DateTimeField(auto_now_add=True, db_column='created_at')
    updated_at = models.DateTimeField(auto_now=True, db_column='updated_at')

    class Meta:
        db_table = 'pipeline_runs'
        verbose_name = '流水线执行'
        verbose_name_plural = '流水线执行'
        ordering = ['-created_at']


class PipelineRunStep(models.Model):
    """流水线单步执行记录：类型、顺序、状态、输出 JSON。"""
    STATUS_CHOICES = [
        ('pending', '待执行'),
        ('running', '执行中'),
        ('success', '成功'),
        ('failed', '失败'),
        ('skipped', '已跳过'),
    ]
    run = models.ForeignKey(
        PipelineRun,
        on_delete=models.CASCADE,
        db_column='run_id',
        related_name='steps',
    )
    step_type = models.CharField(max_length=32, choices=PIPELINE_STEP_TYPES, db_column='step_type')
    step_order = models.PositiveIntegerField(db_column='step_order', help_text='步骤顺序 1=转录 2=精修 3=标注 4=指标 5=评价')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', db_column='status')
    output = models.JSONField(null=True, blank=True, db_column='output', help_text='该步输出摘要或完整 JSON')
    error_message = models.TextField(blank=True, db_column='error_message')
    started_at = models.DateTimeField(null=True, blank=True, db_column='started_at')
    finished_at = models.DateTimeField(null=True, blank=True, db_column='finished_at')

    class Meta:
        db_table = 'pipeline_run_steps'
        verbose_name = '流水线步骤'
        verbose_name_plural = '流水线步骤'
        ordering = ['run', 'step_order']
        unique_together = [('run', 'step_order')]