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