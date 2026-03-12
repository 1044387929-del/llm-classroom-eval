from django.urls import path
from accounts import views

urlpatterns = [
    path("login/", views.LoginAPIView.as_view(), name="login"),
    path("", views.HomeAPIView.as_view(), name="home"),
    path("logout/", views.LogoutAPIView.as_view(), name="logout"),
    path("docs/", views.ReferenceDocsPageView.as_view(), name="reference-docs"),
    path("profile/", views.ProfilePageView.as_view(), name="profile"),
    path("voice-upload/", views.VoiceUploadPageView.as_view(), name="voice-upload"),
    path("discussions/student/transcribe/", views.TranscribePageView.as_view(), name="transcribe"),
    path("discussions/student/transcribe/jobs/", views.TranscribeJobsPageView.as_view(), name="transcribe-jobs"),
    path("discussions/student/transcribe/jobs/<uuid:job_id>/", views.TranscribeJobDetailPageView.as_view(), name="transcribe-job-detail-page"),
    path("browse-history/", views.BrowseHistoryPageView.as_view(), name="browse-history"),
    path("discussions/student/mine/", views.MyDiscussionsPageView.as_view(), name="my-discussions-page"),
    path("discussions/student/mine/<str:discussion_id>/", views.DiscussionDetailPageView.as_view(), name="discussion-detail-page"),
    path("discussions/teacher/mine/", views.TeacherMyDiscussionsPageView.as_view(), name="teacher-my-discussions"),
    path("discussions/teacher/mine/<str:discussion_id>/", views.TeacherDiscussionDetailPageView.as_view(), name="teacher-discussion-detail-page"),
    path("discussions/teacher/search/", views.TeacherSearchDiscussionsPageView.as_view(), name="teacher-search-discussions"),
    path("discussions/teacher/all/", views.TeacherAllDiscussionsPageView.as_view(), name="teacher-all-discussions"),
    path("discussions/teacher/all/<str:discussion_id>/", views.TeacherAllDiscussionDetailPageView.as_view(), name="teacher-all-discussion-detail-page"),
]
