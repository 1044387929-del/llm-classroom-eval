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
    AgentModelsAPIView,
    AgentChatStreamAPIView,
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
    # 教师智能助手（Kamiu Agent）代理，仅教师可访问
    path('api/agent/models', AgentModelsAPIView.as_view(), name='agent-models'),
    path('api/agent/chat/stream', AgentChatStreamAPIView.as_view(), name='agent-chat-stream'),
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