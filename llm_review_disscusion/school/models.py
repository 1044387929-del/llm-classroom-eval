from django.db import models
from django.db.models import Q
from django.conf import settings  # 用于 AUTH_USER_MODEL

GENDER_CHOICES = [('男', '男'), ('女', '女')]


class Class(models.Model):
    """班级，表 school_class"""
    class_id = models.CharField(max_length=20, unique=True)
    class_name = models.CharField(max_length=50)

    class Meta:
        db_table = 'school_class'
        verbose_name = '班级'
        verbose_name_plural = '班级'

    def __str__(self):
        return self.class_name


class Teacher(models.Model):
    """教师，表 school_teacher"""
    teacher_id = models.CharField(max_length=20, unique=True)
    teacher_name = models.CharField(max_length=50)
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES)
    password_plain = models.CharField(max_length=100)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='teacher_profile'
    )

    class Meta:
        db_table = 'school_teacher'
        verbose_name = '教师'
        verbose_name_plural = '教师'
        constraints = [
            models.CheckConstraint(condition=Q(gender__in=['男', '女']), name='school_teacher_gender_check'),
        ]

    def __str__(self):
        return self.teacher_name


class Student(models.Model):
    """学生，表 school_student"""
    student_id = models.CharField(max_length=20, unique=True)
    student_name = models.CharField(max_length=50)
    gender = models.CharField(max_length=2, choices=GENDER_CHOICES)
    group_id = models.IntegerField()
    group_inner_id = models.IntegerField()
    password_plain = models.CharField(max_length=100)
    school_class = models.ForeignKey(
        Class,
        on_delete=models.CASCADE,
        db_column='class_id'
    )
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='student_profile'
    )

    class Meta:
        db_table = 'school_student'
        verbose_name = '学生'
        verbose_name_plural = '学生'
        constraints = [
            models.UniqueConstraint(
                fields=['school_class', 'group_id', 'group_inner_id'],
                name='school_student_class_group_inner_uniq',
            ),
            models.CheckConstraint(condition=Q(gender__in=['男', '女']), name='school_student_gender_check'),
        ]

    def __str__(self):
        return self.student_name


class ClassTeacher(models.Model):
    """班级-教师-科目，表 school_class_teacher。表中 class_id、teacher_id 存的是字符串编号，需 to_field 与 Class/Teacher 对应字段关联。"""
    subject = models.CharField(max_length=100)
    school_class = models.ForeignKey(
        Class,
        on_delete=models.CASCADE,
        db_column='class_id',
        to_field='class_id'
    )
    teacher = models.ForeignKey(
        Teacher,
        on_delete=models.CASCADE,
        db_column='teacher_id',
        to_field='teacher_id'
    )

    class Meta:
        db_table = 'school_class_teacher'
        verbose_name = '班级-教师-科目映射'
        verbose_name_plural = '班级-教师-科目映射'


class StudentVoiceProfile(models.Model):
    """学生声纹：存储用于说话人识别的 256 维 embedding，供转录服务使用。"""
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        db_column='student_id',
        to_field='student_id',
        related_name='voice_profiles',
    )
    embedding = models.JSONField(
        help_text='256 维声纹向量，如 [0.1, -0.2, ...]',
    )
    created_at = models.DateTimeField(auto_now_add=True, db_column='created_at')

    class Meta:
        db_table = 'school_student_voice_profile'
        verbose_name = '学生声纹'
        verbose_name_plural = '学生声纹'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.student.student_id} 声纹 ({self.created_at})"


# class Test(models.Model):
    # """测试，表 test"""
    # id = models.CharField(max_length=100, primary_key=True)
    # name = models.CharField(max_length=50)

    # class Meta:
    #     db_table = 'test'

    # def __str__(self):
    #     return self.name