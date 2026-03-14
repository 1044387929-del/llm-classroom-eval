"""纯后端模式：不再提供 HTML 页面路由，由 Vue 前端负责页面渲染。"""
from django.urls import path
from accounts import views

urlpatterns = [
    path("", views.RootAPIView.as_view(), name="root"),
]
