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
from pipeline.views import (
    PipelineGroupMembersAPIView,
    PipelineOptionsAPIView,
    PipelineLiveWsConfigAPIView,
    PipelineLiveRefineLabelAPIView,
    PipelineTaskListCreateView,
    PipelineTaskDetailUpdateView,
    PipelineTaskStartView,
    PipelineTaskConfirmDiscussionView,
    PipelineTaskRunMetricsEvalView,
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
    # 流水线
    path('api/pipeline/group-members/', PipelineGroupMembersAPIView.as_view(), name='pipeline-group-members'),
    path('api/pipeline/live-ws-config/', PipelineLiveWsConfigAPIView.as_view(), name='pipeline-live-ws-config'),
    path('api/pipeline/live-refine-label/', PipelineLiveRefineLabelAPIView.as_view(), name='pipeline-live-refine-label'),
    path('api/pipeline/options/', PipelineOptionsAPIView.as_view(), name='pipeline-options'),
    # 流水线任务列表
    path('api/pipeline/tasks/', PipelineTaskListCreateView.as_view(), name='pipeline-task-list-create'),
    # 流水线任务详情
    path('api/pipeline/tasks/<uuid:task_id>/', PipelineTaskDetailUpdateView.as_view(), name='pipeline-task-detail-update'),
    # 流水线任务启动
    path('api/pipeline/tasks/<uuid:task_id>/start/', PipelineTaskStartView.as_view(), name='pipeline-task-start'),
    # 流水线任务确认讨论
    path('api/pipeline/tasks/<uuid:task_id>/confirm-discussion/', PipelineTaskConfirmDiscussionView.as_view(), name='pipeline-task-confirm-discussion'),
    # 流水线任务运行指标与评价
    path('api/pipeline/tasks/<uuid:task_id>/run-metrics-eval/', PipelineTaskRunMetricsEvalView.as_view(), name='pipeline-task-run-metrics-eval'),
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