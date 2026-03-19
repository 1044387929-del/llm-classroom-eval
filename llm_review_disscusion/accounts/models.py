import re
import uuid
from django.db import models
from django.contrib.auth.models import AbstractUser


def pipeline_audio_upload_to(instance, filename):
    """流水线音频保存路径（供旧迁移引用，逻辑已迁移至 pipeline）。"""
    ext = (filename or "").split(".")[-1].lower() if "." in (filename or "") else "wav"
    if ext not in ("wav", "mp3", "ogg", "flac", "m4a", "webm"):
        ext = "wav"
    return f"pipeline_audio/{instance.id}.{ext}"


def avatar_upload_to(instance, filename):
    """头像保存路径：avatars/<学号或工号>.<扩展名>，扩展名仅保留常见图片格式。"""
    ext = filename.split('.')[-1].lower() if '.' in filename else 'png'
    if ext not in ('jpg', 'jpeg', 'png', 'gif', 'webp'):
        ext = 'png'
    # 学号/工号做安全文件名（只保留字母数字下划线横线）
    safe_username = re.sub(r'[^\w\-]', '_', (instance.username or 'user')[:50])
    return f'avatars/{safe_username}.{ext}'


class User(AbstractUser):
    """自定义用户，对应表 accounts。用于教师/学生登录，与 school.Teacher、school.Student 可一对一关联。"""
    USER_TYPE_CHOICES = [
        ('teacher', '教师'),
        ('student', '学生'),
    ]
    user_type = models.CharField(
        max_length=10,
        choices=USER_TYPE_CHOICES,
        default='student',
        verbose_name='用户类型',
        help_text='教师或学生，用于权限与首页展示',
        db_comment='用户类型 teacher/student',
    )
    avatar = models.ImageField(
        upload_to=avatar_upload_to,
        null=True,
        blank=True,
        verbose_name='头像',
        help_text='头像图片，路径为 avatars/<学号或工号>.<扩展名>',
        db_comment='头像路径 avatars/<学号或工号>.<ext>',
    )

    class Meta:
        db_table = 'accounts'
        verbose_name = '用户'
        verbose_name_plural = '用户'