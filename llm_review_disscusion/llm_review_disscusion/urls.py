"""
URL configuration for llm_review_disscusion project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path, include

from accounts.views import (
    AvatarUploadAPIView,
    VoiceUploadAPIView,
)

urlpatterns = [
    # 管理后台
    path('admin/', admin.site.urls),
    # 管理后台
    path('manage/', include('manage_app.urls', namespace='manage')),
    # 账户
    path('', include('accounts.urls')),
    # 头像上传
    path('api/users/me/avatar/', AvatarUploadAPIView.as_view(), name='avatar-upload'),
    # 语音上传
    path('api/voice/upload/', VoiceUploadAPIView.as_view(), name='voice-upload'),
    # 教师智能助手：模型 + 流式（勿把整段 /api/agent 代理到 FastAPI，会误伤会话）
    path('api/agent/', include('agent_chat.urls')),
    # 会话与消息仅 Django，前缀与 /api/agent 分离，避免 dev/nginx 将 agent 全量指到 8002
    path('api/chat/', include('agent_chat.session_urls')),
    # 流水线
    path('api/pipeline/', include('pipeline.urls')),
    # 讨论
    path('api/discussions/', include('discussions.urls')),
    # 认证
    path('api-auth/', include('rest_framework.urls')),
    # 账户
    path('api/', include('djoser.urls')),
    # 认证
    path('api/', include('djoser.urls.jwt')),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)