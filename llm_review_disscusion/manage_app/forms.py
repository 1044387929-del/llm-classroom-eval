from django import forms
from django.contrib.auth import get_user_model

from school.models import Class, Teacher, Student, ClassTeacher

User = get_user_model()


# ----- 班级 -----
class ClassForm(forms.ModelForm):
    class Meta:
        model = Class
        fields = ('class_id', 'class_name')
        labels = {'class_id': '班级编号', 'class_name': '班级名称'}


# ----- 教师 -----
class TeacherForm(forms.ModelForm):
    class Meta:
        model = Teacher
        fields = ('teacher_id', 'teacher_name', 'gender', 'password_plain')
        labels = {
            'teacher_id': '工号',
            'teacher_name': '姓名',
            'gender': '性别',
            'password_plain': '明文密码（存档用）',
        }
        widgets = {'password_plain': forms.PasswordInput(render_value=True)}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields['password_plain'].required = False
            self.fields['password_plain'].help_text = '编辑时留空则不修改'

    def save(self, commit=True):
        if self.instance and self.instance.pk and not self.cleaned_data.get('password_plain'):
            self.cleaned_data['password_plain'] = Teacher.objects.get(pk=self.instance.pk).password_plain
        return super().save(commit=commit)


class TeacherBindUserForm(forms.Form):
    """教师绑定账号：选择已存在的教师类型 User。"""
    user = forms.ModelChoiceField(
        queryset=User.objects.none(),
        label='选择账号',
        required=True,
    )

    def __init__(self, *args, **kwargs):
        teacher = kwargs.pop('teacher', None)
        super().__init__(*args, **kwargs)
        if teacher:
            # 可选：仅展示 user_type=teacher 且 username 与工号一致或未绑定的
            qs = User.objects.filter(user_type='teacher').order_by('username')
            self.fields['user'].queryset = qs


# ----- 学生 -----
class StudentForm(forms.ModelForm):
    class Meta:
        model = Student
        fields = ('student_id', 'student_name', 'gender', 'school_class', 'group_id', 'group_inner_id', 'password_plain')
        labels = {
            'student_id': '学号',
            'student_name': '姓名',
            'gender': '性别',
            'school_class': '所属班级',
            'group_id': '小组号',
            'group_inner_id': '组内序号',
            'password_plain': '明文密码（存档用）',
        }
        widgets = {'password_plain': forms.PasswordInput(render_value=True)}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields['password_plain'].required = False
            self.fields['password_plain'].help_text = '编辑时留空则不修改'

    def save(self, commit=True):
        if self.instance and self.instance.pk and not self.cleaned_data.get('password_plain'):
            self.cleaned_data['password_plain'] = Student.objects.get(pk=self.instance.pk).password_plain
        return super().save(commit=commit)


class StudentBindUserForm(forms.Form):
    """学生绑定账号。"""
    user = forms.ModelChoiceField(
        queryset=User.objects.none(),
        label='选择账号',
        required=True,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['user'].queryset = User.objects.filter(user_type='student').order_by('username')


# ----- 班级-教师-科目 -----
class ClassTeacherForm(forms.ModelForm):
    class Meta:
        model = ClassTeacher
        fields = ('school_class', 'teacher', 'subject')
        labels = {
            'school_class': '班级',
            'teacher': '教师',
            'subject': '科目',
        }


# ----- 用户（原有） -----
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
