"""智能对话会话与消息：仅挂在 /api/chat/，避免与 /api/agent/ 被反向代理整段转发到 FastAPI。"""
from rest_framework.routers import DefaultRouter

from .views import AgentChatSessionViewSet

router = DefaultRouter()
router.register('sessions', AgentChatSessionViewSet, basename='agent-chat-session')

urlpatterns = router.urls
