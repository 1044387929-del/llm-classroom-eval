"""流水线 API 路由。"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter

from pipeline.views import (
    PipelineGroupMembersAPIView,
    PipelineOptionsAPIView,
    PipelineLiveWsConfigAPIView,
    PipelineLiveRefineLabelAPIView,
    PipelineTaskViewSet,
)

router = DefaultRouter()
router.register(r'tasks', PipelineTaskViewSet, basename='pipeline-task')

urlpatterns = [
    path('group-members/', PipelineGroupMembersAPIView.as_view(), name='pipeline-group-members'),
    path('live-ws-config/', PipelineLiveWsConfigAPIView.as_view(), name='pipeline-live-ws-config'),
    path('live-refine-label/', PipelineLiveRefineLabelAPIView.as_view(), name='pipeline-live-refine-label'),
    path('options/', PipelineOptionsAPIView.as_view(), name='pipeline-options'),
    path('', include(router.urls)),
]
