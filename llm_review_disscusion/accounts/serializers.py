from rest_framework import serializers
from rest_framework.validators import UniqueValidator
from djoser.serializers import UserCreateSerializer as DjoserUserCreateSerializer
from djoser.serializers import UserSerializer as DjoserUserSerializer

from accounts.models import User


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
    """与 drf_movie 的 CustomUserSerializer 对应：当前用户，无 Profile 故只加 user_type"""
    user_type = serializers.CharField(read_only=True)

    class Meta(DjoserUserSerializer.Meta):
        model = User
        fields = ('id', 'username', 'email', 'user_type', 'is_staff', 'is_active', 'date_joined')