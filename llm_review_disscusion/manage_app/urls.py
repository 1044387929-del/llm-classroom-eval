from django.urls import path
from manage_app import views as manage_views

app_name = 'manage'

urlpatterns = [
    path('login/', manage_views.ManageLoginView.as_view(), name='login'),
    path('logout/', manage_views.ManageLogoutView.as_view(), name='logout'),
    path('', manage_views.ManageDashboardView.as_view(), name='dashboard'),
    path('users/', manage_views.UserListView.as_view(), name='user_list'),
    path('users/create/', manage_views.UserCreateView.as_view(), name='user_create'),
    path('users/<int:pk>/edit/', manage_views.UserUpdateView.as_view(), name='user_edit'),
    path('users/<int:pk>/delete/', manage_views.UserDeleteView.as_view(), name='user_delete'),
    # 班级
    path('classes/', manage_views.ClassListView.as_view(), name='class_list'),
    path('classes/create/', manage_views.ClassCreateView.as_view(), name='class_create'),
    path('classes/<int:pk>/edit/', manage_views.ClassUpdateView.as_view(), name='class_edit'),
    path('classes/<int:pk>/delete/', manage_views.ClassDeleteView.as_view(), name='class_delete'),
    # 教师
    path('teachers/', manage_views.TeacherListView.as_view(), name='teacher_list'),
    path('teachers/create/', manage_views.TeacherCreateView.as_view(), name='teacher_create'),
    path('teachers/<int:pk>/edit/', manage_views.TeacherUpdateView.as_view(), name='teacher_edit'),
    path('teachers/<int:pk>/delete/', manage_views.TeacherDeleteView.as_view(), name='teacher_delete'),
    path('teachers/<int:pk>/bind-user/', manage_views.TeacherBindUserView.as_view(), name='teacher_bind_user'),
    path('teachers/<int:pk>/unbind-user/', manage_views.TeacherUnbindUserView.as_view(), name='teacher_unbind_user'),
    # 学生
    path('students/', manage_views.StudentListView.as_view(), name='student_list'),
    path('students/create/', manage_views.StudentCreateView.as_view(), name='student_create'),
    path('students/<int:pk>/edit/', manage_views.StudentUpdateView.as_view(), name='student_edit'),
    path('students/<int:pk>/delete/', manage_views.StudentDeleteView.as_view(), name='student_delete'),
    path('students/<int:pk>/bind-user/', manage_views.StudentBindUserView.as_view(), name='student_bind_user'),
    path('students/<int:pk>/unbind-user/', manage_views.StudentUnbindUserView.as_view(), name='student_unbind_user'),
    # 班级-教师-科目
    path('class-teachers/', manage_views.ClassTeacherListView.as_view(), name='class_teacher_list'),
    path('class-teachers/create/', manage_views.ClassTeacherCreateView.as_view(), name='class_teacher_create'),
    path('class-teachers/<int:pk>/edit/', manage_views.ClassTeacherUpdateView.as_view(), name='class_teacher_edit'),
    path('class-teachers/<int:pk>/delete/', manage_views.ClassTeacherDeleteView.as_view(), name='class_teacher_delete'),
]
