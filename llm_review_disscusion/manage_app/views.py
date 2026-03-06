# 管理后台：仅使用 Django Session 认证，与主站 JWT/Token 完全解耦

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.mixins import AccessMixin
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse_lazy
from django.views.generic import ListView, UpdateView, View
from django.views.generic.edit import FormView

from .forms import UserCreateForm, UserUpdateForm

User = get_user_model()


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
        if request.user.is_authenticated and request.user.is_staff:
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
        next_url = request.GET.get('next') or reverse_lazy('manage:dashboard')
        return redirect(next_url)


class ManageLogoutView(View):
    """管理端登出：仅清除 Session，与主站 localStorage/JWT 无关。"""
    def get(self, request):
        logout(request)
        return redirect('manage:login')


class ManageDashboardView(StaffRequiredMixin, View):
    """管理首页。"""
    def get(self, request):
        return render(request, 'manage/dashboard.html')


class UserListView(StaffRequiredMixin, ListView):
    """用户列表。"""
    model = User
    template_name = 'manage/user_list.html'
    context_object_name = 'user_list'
    paginate_by = 20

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
        return redirect('manage:user_list')
