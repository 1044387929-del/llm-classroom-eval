from django.urls import path
from . import views

urlpatterns = [
    path('mine/', views.MyDiscussionsAPIView.as_view(), name='my-discussions'),
    path('mine/<str:discussion_id>/', views.MyDiscussionDetailAPIView.as_view(), name='my-discussion-detail'),
]