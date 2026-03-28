"""教师助手相关 API：模型列表、流式对话、会话 CRUD（由 Django 提供，非 Agent 服务）。"""
from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import AgentChatSessionViewSet, AgentChatStreamAPIView, AgentModelsAPIView

router = DefaultRouter()
router.register('sessions', AgentChatSessionViewSet, basename='agent-chat-session')

urlpatterns = [
    path('models', AgentModelsAPIView.as_view(), name='agent-models'),
    path('chat/stream', AgentChatStreamAPIView.as_view(), name='agent-chat-stream'),
] + router.urls
