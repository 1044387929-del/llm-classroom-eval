from django.db import models
from django.db.models import Q
from django.conf import settings  # 用于 AUTH_USER_MODEL

GENDER_CHOICES = [('男', '男'), ('女', '女')]


class Class(models.Model):
    """班级，表 school_class"""
    class_id = models.CharField(
        max_length=20,
        unique=True,
        verbose_name='班级编号',
        help_text='班级唯一编号，如 2024-1',
        db_comment='班级唯一编号，如 2024-1',
    )
    class_name = models.CharField(
        max_length=50,
        verbose_name='班级名称',
        help_text='班级显示名称',
        db_comment='班级显示名称',
    )

    class Meta:
        db_table = 'school_class'
        verbose_name = '班级'
        verbose_name_plural = '班级'

    def __str__(self):
        return self.class_name


class Teacher(models.Model):
    """教师，表 school_teacher"""
    teacher_id = models.CharField(
        max_length=20,
        unique=True,
        verbose_name='教师工号',
        help_text='教师唯一工号',
        db_comment='教师唯一工号',
    )
    teacher_name = models.CharField(
        max_length=50,
        verbose_name='教师姓名',
        db_comment='教师姓名',
    )
    gender = models.CharField(
        max_length=10,
        choices=GENDER_CHOICES,
        verbose_name='性别',
        db_comment='性别：男/女',
    )
    password_plain = models.CharField(
        max_length=100,
        verbose_name='明文密码',
        help_text='登录用密码（明文存储，仅限内部环境）',
        db_comment='登录用密码（明文，仅限内部）',
    )
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='teacher_profile',
        verbose_name='关联用户',
        help_text='与 accounts 用户表一对一，用于登录',
        db_comment='关联 accounts 用户，用于登录',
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
    student_id = models.CharField(
        max_length=20,
        unique=True,
        verbose_name='学号',
        help_text='学生唯一学号',
        db_comment='学生唯一学号',
    )
    student_name = models.CharField(
        max_length=50,
        verbose_name='学生姓名',
        db_comment='学生姓名',
    )
    gender = models.CharField(
        max_length=2,
        choices=GENDER_CHOICES,
        verbose_name='性别',
        db_comment='性别：男/女',
    )
    group_id = models.IntegerField(
        verbose_name='小组号',
        help_text='讨论时所在小组编号，同一班级内与 group_inner_id 组合唯一',
        db_comment='讨论时小组编号，与 group_inner_id 组合唯一',
    )
    group_inner_id = models.IntegerField(
        verbose_name='组内序号',
        help_text='小组内的成员序号，从 1 开始',
        db_comment='小组内成员序号，从 1 开始',
    )
    password_plain = models.CharField(
        max_length=100,
        verbose_name='明文密码',
        help_text='登录用密码（明文存储，仅限内部环境）',
        db_comment='登录用密码（明文，仅限内部）',
    )
    school_class = models.ForeignKey(
        Class,
        on_delete=models.CASCADE,
        db_column='class_id',
        verbose_name='所属班级',
        db_comment='所属班级',
    )
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='student_profile',
        verbose_name='关联用户',
        help_text='与 accounts 用户表一对一，用于登录',
        db_comment='关联 accounts 用户，用于登录',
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
    subject = models.CharField(
        max_length=100,
        verbose_name='科目',
        help_text='如语文、数学',
        db_comment='科目，如语文、数学',
    )
    school_class = models.ForeignKey(
        Class,
        on_delete=models.CASCADE,
        db_column='class_id',
        to_field='class_id',
        verbose_name='班级',
        db_comment='班级',
    )
    teacher = models.ForeignKey(
        Teacher,
        on_delete=models.CASCADE,
        db_column='teacher_id',
        to_field='teacher_id',
        verbose_name='教师',
        db_comment='教师',
    )

    class Meta:
        db_table = 'school_class_teacher'
        verbose_name = '班级-教师-科目映射'
        verbose_name_plural = '班级-教师-科目映射'


class StudentVoiceProfile(models.Model):
    """学生声纹：每人仅一条，存储用于说话人识别的 256 维 embedding。"""
    student = models.OneToOneField(
        Student,
        on_delete=models.CASCADE,
        db_column='student_id',
        to_field='student_id',
        related_name='voice_profile',
        verbose_name='学生',
        db_comment='学生',
    )
    embedding = models.JSONField(
        verbose_name='声纹向量',
        help_text='256 维声纹向量，如 [0.1, -0.2, ...]，用于说话人识别',
        db_comment='256 维声纹向量，用于说话人识别',
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        db_column='created_at',
        verbose_name='创建时间',
        db_comment='创建时间',
    )

    class Meta:
        db_table = 'school_student_voice_profile'
        verbose_name = '学生声纹'
        verbose_name_plural = '学生声纹'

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