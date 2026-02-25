from django.urls import path
from accounts import views

urlpatterns = [
    path("login/", views.LoginAPIView.as_view(), name="login"),
    path("", views.HomeAPIView.as_view(), name="home"),
    path("logout/", views.LogoutAPIView.as_view(), name="logout"),
    path("discussions/mine/", views.MyDiscussionsPageView.as_view(), name="my-discussions-page"),
]
