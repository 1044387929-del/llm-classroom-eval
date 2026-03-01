from rest_framework import serializers
from rest_framework.validators import UniqueValidator
from djoser.serializers import UserCreateSerializer as DjoserUserCreateSerializer
from djoser.serializers import UserSerializer as DjoserUserSerializer

from django.conf import settings

from accounts.models import User
from school.models import Student, Teacher, ClassTeacher


class CustomUniqueValidator(UniqueValidator):
    """与 drf_movie 一致：邮箱唯一性错误提示"""
    def __call__(self, value, serializer_field):
        self.message = '邮箱 %s 已经存在' % value
        return super().__call__(value, serializer_field)


class CustomUserCreateSerializer(DjoserUserCreateSerializer):
    """与 drf_movie 一致：注册用，邮箱唯一；本项目无 Profile，仅创建 User"""
    email = serializers.EmailField(
        validators=[CustomUniqueValidator(queryset=User.objects.all())]
    )
    user_type = serializers.ChoiceField(choices=User.USER_TYPE_CHOICES, default='student')

    class Meta(DjoserUserCreateSerializer.Meta):
        model = User
        fields = ('id', 'username', 'email', 'password', 'user_type')

    def create(self, validated_data):
        user = super().create(validated_data)
        return user


class UserSerializer(DjoserUserSerializer):
    """当前用户：含 user_type、display_name、avatar_url；学生时跨表返回班级、组号、组内号及任课教师；教师时跨表返回任教班级及科目"""
    user_type = serializers.CharField(read_only=True)
    display_name = serializers.SerializerMethodField(read_only=True)
    avatar_url = serializers.SerializerMethodField(read_only=True)
    student_class_id = serializers.SerializerMethodField(read_only=True)
    student_class_name = serializers.SerializerMethodField(read_only=True)
    group_id = serializers.SerializerMethodField(read_only=True)
    group_inner_id = serializers.SerializerMethodField(read_only=True)
    teachers = serializers.SerializerMethodField(read_only=True)
    teaching_classes_subjects = serializers.SerializerMethodField(read_only=True)

    class Meta(DjoserUserSerializer.Meta):
        model = User
        fields = (
            'id', 'username', 'email', 'user_type', 'display_name', 'avatar_url',
            'student_class_id', 'student_class_name', 'group_id', 'group_inner_id', 'teachers',
            'teaching_classes_subjects',
            'is_staff', 'is_active', 'date_joined'
        )

    def get_avatar_url(self, obj):
        """有头像返回其 URL，否则返回默认头像 URL（avatars/dog_head.png）。"""
        request = self.context.get('request')
        if obj and getattr(obj, 'avatar', None) and obj.avatar:
            url = obj.avatar.url
        else:
            default_path = getattr(settings, 'AVATAR_DEFAULT_PATH', 'avatars/dog_head.png')
            url = (settings.MEDIA_URL or '/media/').rstrip('/') + '/' + default_path.lstrip('/')
        if request:
            return request.build_absolute_uri(url)
        return url

    def get_display_name(self, obj):
        if not obj or not obj.username:
            return ''
        if getattr(obj, 'user_type', None) == 'teacher':
            t = Teacher.objects.filter(teacher_id=obj.username).values_list('teacher_name', flat=True).first()
            return t or ''
        try:
            s = Student.objects.filter(student_id=obj.username).values_list('student_name', flat=True).first()
            return s or ''
        except Exception:
            return ''

    def _get_student(self, obj):
        if not obj or getattr(obj, 'user_type', None) != 'student':
            return None
        try:
            return Student.objects.filter(student_id=obj.username).select_related('school_class').first()
        except Exception:
            return None

    def get_student_class_id(self, obj):
        s = self._get_student(obj)
        return s.school_class.class_id if (s and s.school_class) else None

    def get_student_class_name(self, obj):
        s = self._get_student(obj)
        return s.school_class.class_name if (s and s.school_class) else None

    def get_group_id(self, obj):
        """
        获取学生所属班级的组号
        """
        s = self._get_student(obj)
        return s.group_id if s else None

    def get_group_inner_id(self, obj):
        """
        获取学生所属班级的组内号
        """
        s = self._get_student(obj)
        return s.group_inner_id if s else None

    def get_teachers(self, obj):
        """
        获取学生所属班级的任课教师列表（ClassTeacher 表通过 school_class 关联 Class，用 class_id 匹配）
        """
        s = self._get_student(obj)
        if not s or not s.school_class:
            return []
        try:
            # 按班级的 class_id 字段匹配，避免 db_column 与主键混用导致查不到
            class_id: str = s.school_class.class_id
            qs = ClassTeacher.objects.filter(school_class__class_id=class_id).select_related('teacher')
            return [
                {'teacher_id': ct.teacher.teacher_id, 'teacher_name': ct.teacher.teacher_name,
                'subject': ct.subject}
                for ct in qs
            ]
        except Exception:
            return []

    def get_teaching_classes_subjects(self, obj):
        """
        获取教师任教班级及科目列表（ClassTeacher 表通过 teacher_id 关联 Teacher）
        """
        if not obj or getattr(obj, 'user_type', None) != 'teacher':
            return []
        try:
            qs = ClassTeacher.objects.filter(
                teacher__teacher_id=obj.username
            ).select_related('school_class').order_by('school_class__class_id')
            return [
                {
                    'class_id': ct.school_class.class_id,
                    'class_name': ct.school_class.class_name,
                    'subject': ct.subject,
                }
                for ct in qs
            ]
        except Exception:
            return []