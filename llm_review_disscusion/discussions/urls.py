from django.urls import path, include
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register(r'student/mine', views.StudentDiscussionViewSet, basename='student-discussion')
router.register(r'teacher/mine', views.TeacherMyDiscussionViewSet, basename='teacher-mine-discussion')
router.register(r'teacher/all', views.TeacherAllDiscussionViewSet, basename='teacher-all-discussion')

urlpatterns = [
    path('', include(router.urls)),
    path('browse-history/', views.BrowseHistoryListAPIView.as_view(), name='browse-history'),
]
