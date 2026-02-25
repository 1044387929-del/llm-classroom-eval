from rest_framework import serializers
from rest_framework.validators import UniqueValidator
from djoser.serializers import UserCreateSerializer as DjoserUserCreateSerializer
from djoser.serializers import UserSerializer as DjoserUserSerializer

from accounts.models import User
from school.models import Student, Teacher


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
    """当前用户：含 user_type，以及从 Student/Teacher 查得的 display_name（姓名）"""
    user_type = serializers.CharField(read_only=True)
    display_name = serializers.SerializerMethodField(read_only=True)

    class Meta(DjoserUserSerializer.Meta):
        model = User
        fields = ('id', 'username', 'email', 'user_type', 'display_name', 'is_staff', 'is_active', 'date_joined')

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