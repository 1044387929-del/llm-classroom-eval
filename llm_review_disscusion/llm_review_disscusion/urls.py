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
    TranscribeGroupMembersAPIView,
    TranscribeDiscussionAPIView,
    TranscribeJobStatusAPIView,
    TranscriptionJobListView,
    TranscriptionJobDetailView,
    RefineTranscriptionAPIView,
    SaveJobRefinedAPIView,
    RefineAndSaveJobAPIView,
    PipelineRunCreateView,
    PipelineRunDetailView,
    PipelineRunPauseView,
    PipelineRunStepExecuteView,
)

urlpatterns = [
    path('admin/', admin.site.urls),
    path('manage/', include('manage_app.urls', namespace='manage')),
    path('', include('accounts.urls')),
    path('api/users/me/avatar/', AvatarUploadAPIView.as_view(), name='avatar-upload'),
    path('api/voice/upload/', VoiceUploadAPIView.as_view(), name='voice-upload'),
    path('api/transcribe/group-members/', TranscribeGroupMembersAPIView.as_view(), name='transcribe-group-members'),
    path('api/transcribe/', TranscribeDiscussionAPIView.as_view(), name='transcribe-discussion'),
    path('api/transcribe/status/<str:job_id>/', TranscribeJobStatusAPIView.as_view(), name='transcribe-job-status'),
    path('api/transcribe/jobs/', TranscriptionJobListView.as_view(), name='transcribe-job-list'),
    path('api/transcribe/jobs/<uuid:job_id>/', TranscriptionJobDetailView.as_view(), name='transcribe-job-detail'),
    path('api/transcribe/jobs/<uuid:job_id>/refined/', SaveJobRefinedAPIView.as_view(), name='transcribe-job-save-refined'),
    path('api/transcribe/jobs/<uuid:job_id>/refine-and-save/', RefineAndSaveJobAPIView.as_view(), name='transcribe-job-refine-and-save'),
    path('api/transcribe/jobs/<uuid:job_id>/pipeline/', PipelineRunCreateView.as_view(), name='pipeline-run-create'),
    path('api/transcribe/pipeline/<uuid:run_id>/', PipelineRunDetailView.as_view(), name='pipeline-run-detail'),
    path('api/transcribe/pipeline/<uuid:run_id>/pause/', PipelineRunPauseView.as_view(), name='pipeline-run-pause'),  # PATCH 暂停
    path('api/transcribe/pipeline/<uuid:run_id>/step/<int:step_order>/run/', PipelineRunStepExecuteView.as_view(), name='pipeline-run-step-execute'),
    path('api/transcribe/refine/', RefineTranscriptionAPIView.as_view(), name='transcribe-refine'),
    path('api/discussions/', include('discussions.urls')),
    path('api-auth/', include('rest_framework.urls')),
    path('api/', include('djoser.urls')),
    path('api/', include('djoser.urls.jwt')),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)