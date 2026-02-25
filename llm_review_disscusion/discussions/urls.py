from django.urls import path
from . import views

urlpatterns = [
    path('mine/', views.MyDiscussionsAPIView.as_view(), name='my-discussions'),
]