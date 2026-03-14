from django.urls import path
from pipeline import views

urlpatterns = [
    path("", views.PipelineListPageView.as_view(), name="pipeline-list"),
    path("<uuid:task_id>/", views.PipelineTaskDetailPageView.as_view(), name="pipeline-task-detail"),
]
