from django.urls import path
from . import views

urlpatterns = [
    path('student/mine/', views.StudentMyDiscussionsAPIView.as_view(), name='student-my-discussions'),
    path('student/mine/<str:discussion_id>/', views.StudentDiscussionDetailAPIView.as_view(), name='student-discussion-detail'),
    path('teacher/mine/', views.TeacherMyDiscussionsAPIView.as_view(), name='teacher-my-discussions'),
    path('teacher/mine/<str:discussion_id>/', views.TeacherDiscussionDetailAPIView.as_view(), name='teacher-discussion-detail'),
    path('teacher/all/', views.TeacherAllDiscussionsAPIView.as_view(), name='teacher-all-discussions'),
    path('teacher/all/<str:discussion_id>/', views.TeacherAllDiscussionDetailAPIView.as_view(), name='teacher-all-discussion-detail'),
    path('browse-history/', views.BrowseHistoryListAPIView.as_view(), name='browse-history'),
]