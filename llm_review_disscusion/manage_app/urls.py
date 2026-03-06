from django.urls import path
from . import views

app_name = 'manage'

urlpatterns = [
    path('login/', views.ManageLoginView.as_view(), name='login'),
    path('logout/', views.ManageLogoutView.as_view(), name='logout'),
    path('', views.ManageDashboardView.as_view(), name='dashboard'),
    path('users/', views.UserListView.as_view(), name='user_list'),
    path('users/create/', views.UserCreateView.as_view(), name='user_create'),
    path('users/<int:pk>/edit/', views.UserUpdateView.as_view(), name='user_edit'),
    path('users/<int:pk>/delete/', views.UserDeleteView.as_view(), name='user_delete'),
]
