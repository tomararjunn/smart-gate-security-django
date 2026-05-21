from django.urls import path
from . import views

urlpatterns = [
    path('', views.index, name='home'),
    path('scan/', views.scan, name='scan'),
    path('register/', views.register_user, name='register'),
    path('video_feed/', views.video_feed, name='video_feed'),
    path('status/', views.status_view, name='status'),
    path('logs/', views.view_logs, name='logs'),
    path('register/capture/', views.capture_and_register, name='capture_register'),
    path('delete_user/<int:user_id>/', views.delete_user, name='delete_user'),
]
