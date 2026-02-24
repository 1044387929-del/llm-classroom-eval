from django.db import models
from django.contrib.auth.models import AbstractUser

# Create your models here.
class User(AbstractUser):
    """自定义用户，对应表 accounts。"""
    USER_TYPE_CHOICES = [
        ('teacher', '教师'),
        ('student', '学生'),
    ]
    user_type = models.CharField(max_length=10, choices=USER_TYPE_CHOICES, default='student')

    class Meta:
        db_table = 'accounts'
        verbose_name = '用户'
        verbose_name_plural = '用户'