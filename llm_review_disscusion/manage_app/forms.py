from django import forms
from django.contrib.auth import get_user_model

User = get_user_model()


class UserCreateForm(forms.ModelForm):
    """管理端新增用户。"""
    password = forms.CharField(label='密码', widget=forms.PasswordInput, min_length=6)

    class Meta:
        model = User
        fields = ('username', 'email', 'password', 'user_type', 'is_staff', 'is_active')
        labels = {
            'username': '用户名（学号/工号）',
            'email': '邮箱',
            'user_type': '角色',
            'is_staff': '管理员',
            'is_active': '启用',
        }

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data['password'])
        if commit:
            user.save()
        return user


class UserUpdateForm(forms.ModelForm):
    """管理端编辑用户；密码可选修改。"""
    password = forms.CharField(
        label='新密码',
        widget=forms.PasswordInput,
        required=False,
        min_length=6,
        help_text='不填则保持原密码',
    )

    class Meta:
        model = User
        fields = ('username', 'email', 'user_type', 'is_staff', 'is_active')
        labels = {
            'username': '用户名（学号/工号）',
            'email': '邮箱',
            'user_type': '角色',
            'is_staff': '管理员',
            'is_active': '启用',
        }

    def save(self, commit=True):
        user = super().save(commit=False)
        pwd = self.cleaned_data.get('password')
        if pwd:
            user.set_password(pwd)
        if commit:
            user.save()
        return user
