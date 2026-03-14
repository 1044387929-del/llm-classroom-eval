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
    PipelineTaskListCreateView,
    PipelineTaskDetailUpdateView,
    PipelineTaskStartView,
    PipelineTaskConfirmDiscussionView,
)

urlpatterns = [
    path('admin/', admin.site.urls),
    path('manage/', include('manage_app.urls', namespace='manage')),
    path('', include('accounts.urls')),
    path('pipeline/', include('pipeline.urls')),
    path('api/users/me/avatar/', AvatarUploadAPIView.as_view(), name='avatar-upload'),
    path('api/voice/upload/', VoiceUploadAPIView.as_view(), name='voice-upload'),
    path('api/pipeline/group-members/', PipelineGroupMembersAPIView.as_view(), name='pipeline-group-members'),
    path('api/pipeline/options/', PipelineOptionsAPIView.as_view(), name='pipeline-options'),
    path('api/pipeline/tasks/', PipelineTaskListCreateView.as_view(), name='pipeline-task-list-create'),
    path('api/pipeline/tasks/<uuid:task_id>/', PipelineTaskDetailUpdateView.as_view(), name='pipeline-task-detail-update'),
    path('api/pipeline/tasks/<uuid:task_id>/start/', PipelineTaskStartView.as_view(), name='pipeline-task-start'),
    path('api/pipeline/tasks/<uuid:task_id>/confirm-discussion/', PipelineTaskConfirmDiscussionView.as_view(), name='pipeline-task-confirm-discussion'),
    path('api/discussions/', include('discussions.urls')),
    path('api-auth/', include('rest_framework.urls')),
    path('api/', include('djoser.urls')),
    path('api/', include('djoser.urls.jwt')),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)