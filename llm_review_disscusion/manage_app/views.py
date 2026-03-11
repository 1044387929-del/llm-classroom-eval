# 管理后台：仅使用 Django Session 认证，与主站 JWT/Token 完全解耦；列表页使用 Redis 缓存加速

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.hashers import make_password
from django.contrib.auth.mixins import AccessMixin
from django.contrib.auth import get_user_model
from django.core.cache import caches
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse_lazy
from django.views.generic import ListView, UpdateView, View
from django.views.generic.edit import FormView, CreateView

from school.models import Class, Teacher, Student, ClassTeacher
from utils.cache_helpers import cache_key_manage_list, invalidate_manage_list, MANAGE_CACHE_TTL
from .middleware import MANAGE_SESSION_KEY
from .forms import (
    UserCreateForm, UserUpdateForm,
    ClassForm, TeacherForm, TeacherBindUserForm,
    StudentForm, StudentBindUserForm, ClassTeacherForm,
)

User = get_user_model()


class ManageListCacheMixin:
    """管理后台列表页 Redis 缓存：子类需定义 manage_cache_prefix。Redis 宕机时降级为直连数据库，不报错。"""
    manage_cache_prefix = None  # 如 'user_list', 'class_list'

    def get(self, request, *args, **kwargs):
        if not self.manage_cache_prefix:
            return super().get(request, *args, **kwargs)
        try:
            cache = caches["manage"]  # 管理后台使用 Redis 2 号库
            cache_key = cache_key_manage_list(self.manage_cache_prefix, request)
            cached = cache.get(cache_key)
            if cached is not None:
                return HttpResponse(cached, content_type="text/html; charset=utf-8")
        except Exception:
            pass
        response = super().get(request, *args, **kwargs)
        response.render()  # TemplateResponse 延迟渲染，必须先 render 再读 content
        try:
            cache = caches["manage"]
            cache_key = cache_key_manage_list(self.manage_cache_prefix, request)
            cache.set(cache_key, response.content, MANAGE_CACHE_TTL)
        except Exception:
            pass
        return response


class StaffRequiredMixin(AccessMixin):
    """仅允许 is_staff 且已通过管理端 Session 登录的用户访问。"""
    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not request.user.is_staff:
            return self.handle_no_permission()
        return super().dispatch(request, *args, **kwargs)

    def handle_no_permission(self):
        return redirect('manage:login')


class ManageLoginView(View):
    """管理端登录：表单 POST 用户名/密码，仅 Session 登录，不涉及 JWT 或主站 token。"""
    def get(self, request):
        # 仅当通过管理端登录过（有 manage_login 标记）才直接进 dashboard，避免主站/admin 的 Session 直接进后台
        if request.user.is_authenticated and request.user.is_staff and request.session.get(MANAGE_SESSION_KEY):
            return redirect('manage:dashboard')
        return render(request, 'manage/login.html')

    def post(self, request):
        username = (request.POST.get('username') or '').strip()
        password = request.POST.get('password') or ''
        if not username or not password:
            return render(request, 'manage/login.html', {
                'error': '请输入用户名和密码',
                'username': username,
            })
        user = authenticate(request, username=username, password=password)
        if user is None:
            return render(request, 'manage/login.html', {
                'error': '用户名或密码错误',
                'username': username,
            })
        if not user.is_active:
            return render(request, 'manage/login.html', {
                'error': '该账户已被禁用',
                'username': username,
            })
        if not user.is_staff:
            return render(request, 'manage/login.html', {
                'error': '无管理权限，仅管理员可登录此页面',
                'username': username,
            })
        login(request, user)
        request.session[MANAGE_SESSION_KEY] = True  # 标记为“已通过管理端登录”，与主站/admin Session 区分
        next_url = request.GET.get('next') or reverse_lazy('manage:dashboard')
        return redirect(next_url)


class ManageLogoutView(View):
    """管理端登出：清除管理端登录标记并 logout，下次进 /manage/ 需重新在管理端登录。"""
    def get(self, request):
        if MANAGE_SESSION_KEY in request.session:
            del request.session[MANAGE_SESSION_KEY]
        logout(request)
        return redirect('manage:login')


class ManageDashboardView(StaffRequiredMixin, View):
    """管理首页。"""
    def get(self, request):
        return render(request, 'manage/dashboard.html')


class UserListView(ManageListCacheMixin, StaffRequiredMixin, ListView):
    """用户列表（Redis 缓存）。"""
    model = User
    template_name = 'manage/user_list.html'
    context_object_name = 'user_list'
    paginate_by = 20
    manage_cache_prefix = 'user_list'

    def get_queryset(self):
        qs = User.objects.all().order_by('-date_joined')
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(
                Q(username__icontains=q) | Q(email__icontains=q)
            )
        return qs


class UserCreateView(StaffRequiredMixin, FormView):
    """新增用户。"""
    form_class = UserCreateForm
    template_name = 'manage/user_form.html'
    success_url = reverse_lazy('manage:user_list')

    def form_valid(self, form):
        form.save()
        invalidate_manage_list('user_list')
        return redirect(self.success_url)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['form_title'] = '新增用户'
        return ctx


class UserUpdateView(StaffRequiredMixin, UpdateView):
    """编辑用户。"""
    model = User
    form_class = UserUpdateForm
    template_name = 'manage/user_form.html'
    context_object_name = 'user_obj'
    success_url = reverse_lazy('manage:user_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        invalidate_manage_list('user_list')
        return response

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['form_title'] = '编辑用户'
        return ctx


class UserDeleteView(StaffRequiredMixin, View):
    """删除用户。"""
    def post(self, request, pk):
        user_obj = get_object_or_404(User, pk=pk)
        if user_obj == request.user:
            return redirect('manage:user_list')  # 不删自己
        user_obj.delete()
        invalidate_manage_list('user_list')
        return redirect('manage:user_list')


# ----- 班级 -----
class ClassListView(ManageListCacheMixin, StaffRequiredMixin, ListView):
    model = Class
    template_name = 'manage/class_list.html'
    context_object_name = 'class_list'
    paginate_by = 20
    manage_cache_prefix = 'class_list'

    def get_queryset(self):
        qs = Class.objects.all().order_by('class_id')
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(Q(class_id__icontains=q) | Q(class_name__icontains=q))
        return qs


class ClassCreateView(StaffRequiredMixin, FormView):
    form_class = ClassForm
    template_name = 'manage/class_form.html'
    success_url = reverse_lazy('manage:class_list')

    def form_valid(self, form):
        form.save()
        invalidate_manage_list('class_list')
        return redirect(self.success_url)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['form_title'] = '新增班级'
        return ctx


class ClassUpdateView(StaffRequiredMixin, UpdateView):
    model = Class
    form_class = ClassForm
    template_name = 'manage/class_form.html'
    context_object_name = 'obj'
    success_url = reverse_lazy('manage:class_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        invalidate_manage_list('class_list')
        return response

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['form_title'] = '编辑班级'
        return ctx


class ClassDeleteView(StaffRequiredMixin, View):
    def post(self, request, pk):
        obj = get_object_or_404(Class, pk=pk)
        obj.delete()
        invalidate_manage_list('class_list')
        return redirect('manage:class_list')


# ----- 教师 -----
class TeacherListView(ManageListCacheMixin, StaffRequiredMixin, ListView):
    model = Teacher
    template_name = 'manage/teacher_list.html'
    context_object_name = 'teacher_list'
    paginate_by = 20
    manage_cache_prefix = 'teacher_list'

    def get_queryset(self):
        qs = Teacher.objects.select_related('user').all().order_by('teacher_id')
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(
                Q(teacher_id__icontains=q) | Q(teacher_name__icontains=q)
            )
        return qs


class TeacherCreateView(StaffRequiredMixin, FormView):
    form_class = TeacherForm
    template_name = 'manage/teacher_form.html'
    success_url = reverse_lazy('manage:teacher_list')

    def form_valid(self, form):
        password_plain = form.cleaned_data.get('password_plain') or ''
        with transaction.atomic():
            teacher = form.save()
            user, created = User.objects.get_or_create(
                username=teacher.teacher_id,
                defaults={
                    'user_type': 'teacher',
                    'password': make_password(password_plain),
                },
            )
            # 若该账号曾绑定其他教师，先解绑，保证一账号对应一教师
            Teacher.objects.filter(user=user).exclude(pk=teacher.pk).update(user=None)
            teacher.user = user
            teacher.save(update_fields=['user'])
        invalidate_manage_list('teacher_list')
        invalidate_manage_list('user_list')
        return redirect(self.success_url)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['form_title'] = '新增教师'
        return ctx


class TeacherUpdateView(StaffRequiredMixin, UpdateView):
    model = Teacher
    form_class = TeacherForm
    template_name = 'manage/teacher_form.html'
    context_object_name = 'obj'
    success_url = reverse_lazy('manage:teacher_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        invalidate_manage_list('teacher_list')
        return response

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['form_title'] = '编辑教师'
        return ctx


class TeacherDeleteView(StaffRequiredMixin, View):
    def post(self, request, pk):
        obj = get_object_or_404(Teacher, pk=pk)
        obj.delete()
        invalidate_manage_list('teacher_list')
        return redirect('manage:teacher_list')


class TeacherBindUserView(StaffRequiredMixin, View):
    """教师绑定登录账号（User）。"""
    def get(self, request, pk):
        teacher = get_object_or_404(Teacher, pk=pk)
        form = TeacherBindUserForm(teacher=teacher)
        return render(request, 'manage/teacher_bind_user.html', {'teacher': teacher, 'form': form})

    def post(self, request, pk):
        teacher = get_object_or_404(Teacher, pk=pk)
        form = TeacherBindUserForm(request.POST, teacher=teacher)
        if form.is_valid():
            user = form.cleaned_data['user']
            Teacher.objects.filter(user=user).exclude(pk=teacher.pk).update(user=None)
            teacher.user = user
            teacher.save()
            invalidate_manage_list('teacher_list')
            return redirect('manage:teacher_list')
        return render(request, 'manage/teacher_bind_user.html', {'teacher': teacher, 'form': form})


class TeacherUnbindUserView(StaffRequiredMixin, View):
    """教师解绑登录账号。"""
    def post(self, request, pk):
        teacher = get_object_or_404(Teacher, pk=pk)
        teacher.user = None
        teacher.save()
        invalidate_manage_list('teacher_list')
        return redirect('manage:teacher_list')


# ----- 学生 -----
class StudentListView(ManageListCacheMixin, StaffRequiredMixin, ListView):
    model = Student
    template_name = 'manage/student_list.html'
    context_object_name = 'student_list'
    paginate_by = 20
    manage_cache_prefix = 'student_list'

    def get_queryset(self):
        qs = Student.objects.select_related('school_class', 'user').all().order_by('student_id')
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(
                Q(student_id__icontains=q) | Q(student_name__icontains=q)
            )
        return qs


class StudentCreateView(StaffRequiredMixin, FormView):
    form_class = StudentForm
    template_name = 'manage/student_form.html'
    success_url = reverse_lazy('manage:student_list')

    def form_valid(self, form):
        password_plain = form.cleaned_data.get('password_plain') or ''
        with transaction.atomic():
            student = form.save()
            user, created = User.objects.get_or_create(
                username=student.student_id,
                defaults={
                    'user_type': 'student',
                    'password': make_password(password_plain),
                },
            )
            # 若该账号曾绑定其他学生，先解绑，保证一账号对应一学生
            Student.objects.filter(user=user).exclude(pk=student.pk).update(user=None)
            student.user = user
            student.save(update_fields=['user'])
        invalidate_manage_list('student_list')
        invalidate_manage_list('user_list')
        return redirect(self.success_url)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['form_title'] = '新增学生'
        return ctx


class StudentUpdateView(StaffRequiredMixin, UpdateView):
    model = Student
    form_class = StudentForm
    template_name = 'manage/student_form.html'
    context_object_name = 'obj'
    success_url = reverse_lazy('manage:student_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        invalidate_manage_list('student_list')
        return response

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['form_title'] = '编辑学生'
        return ctx


class StudentDeleteView(StaffRequiredMixin, View):
    def post(self, request, pk):
        obj = get_object_or_404(Student, pk=pk)
        obj.delete()
        invalidate_manage_list('student_list')
        return redirect('manage:student_list')


class StudentBindUserView(StaffRequiredMixin, View):
    """学生绑定登录账号（User）。"""
    def get(self, request, pk):
        student = get_object_or_404(Student, pk=pk)
        form = StudentBindUserForm()
        return render(request, 'manage/student_bind_user.html', {'student': student, 'form': form})

    def post(self, request, pk):
        student = get_object_or_404(Student, pk=pk)
        form = StudentBindUserForm(request.POST)
        if form.is_valid():
            user = form.cleaned_data['user']
            Student.objects.filter(user=user).exclude(pk=student.pk).update(user=None)
            student.user = user
            student.save()
            invalidate_manage_list('student_list')
            return redirect('manage:student_list')
        return render(request, 'manage/student_bind_user.html', {'student': student, 'form': form})


class StudentUnbindUserView(StaffRequiredMixin, View):
    def post(self, request, pk):
        student = get_object_or_404(Student, pk=pk)
        student.user = None
        student.save()
        invalidate_manage_list('student_list')
        return redirect('manage:student_list')


# ----- 班级-教师-科目 -----
class ClassTeacherListView(ManageListCacheMixin, StaffRequiredMixin, ListView):
    model = ClassTeacher
    template_name = 'manage/class_teacher_list.html'
    context_object_name = 'class_teacher_list'
    paginate_by = 20
    manage_cache_prefix = 'class_teacher_list'

    def get_queryset(self):
        return ClassTeacher.objects.select_related('school_class', 'teacher').all().order_by('school_class__class_id', 'teacher__teacher_id')


class ClassTeacherCreateView(StaffRequiredMixin, FormView):
    form_class = ClassTeacherForm
    template_name = 'manage/class_teacher_form.html'
    success_url = reverse_lazy('manage:class_teacher_list')

    def form_valid(self, form):
        form.save()
        invalidate_manage_list('class_teacher_list')
        return redirect(self.success_url)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['form_title'] = '新增班级-教师-科目'
        return ctx


class ClassTeacherUpdateView(StaffRequiredMixin, UpdateView):
    model = ClassTeacher
    form_class = ClassTeacherForm
    template_name = 'manage/class_teacher_form.html'
    context_object_name = 'obj'
    success_url = reverse_lazy('manage:class_teacher_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        invalidate_manage_list('class_teacher_list')
        return response

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['form_title'] = '编辑班级-教师-科目'
        return ctx


class ClassTeacherDeleteView(StaffRequiredMixin, View):
    def post(self, request, pk):
        obj = get_object_or_404(ClassTeacher, pk=pk)
        obj.delete()
        invalidate_manage_list('class_teacher_list')
        return redirect('manage:class_teacher_list')
