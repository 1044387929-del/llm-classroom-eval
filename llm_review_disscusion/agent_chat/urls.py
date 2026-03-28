"""教师助手：模型列表、流式对话（/api/agent/）；会话见 session_urls → /api/chat/。"""
from django.urls import path

from .views import AgentChatStreamAPIView, AgentModelsAPIView

urlpatterns = [
    path('models', AgentModelsAPIView.as_view(), name='agent-models'),
    path('chat/stream', AgentChatStreamAPIView.as_view(), name='agent-chat-stream'),
]
