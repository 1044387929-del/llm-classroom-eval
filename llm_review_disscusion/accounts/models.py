import re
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
    """音频转录任务记录，用于后台查看与持久化（关浏览器后仍可查）。"""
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
    result = models.JSONField(null=True, blank=True, db_column='result', help_text='{ "utterances": [...] }')
    error = models.TextField(blank=True, db_column='error')
    created_at = models.DateTimeField(auto_now_add=True, db_column='created_at')
    updated_at = models.DateTimeField(auto_now=True, db_column='updated_at')

    class Meta:
        db_table = 'transcription_jobs'
        verbose_name = '转录任务'
        verbose_name_plural = '转录任务'
        ordering = ['-created_at']