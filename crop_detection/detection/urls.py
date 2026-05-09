from django.urls import path
from . import views

app_name = 'detection'
urlpatterns = [
    path('', views.index, name='index'),
    path('detect/', views.detect, name='detect'),
    path('result/<int:pk>/', views.result, name='result'),
    path('export_pdf/<int:pk>/', views.export_pdf, name='export_pdf'),
    path('profile/', views.profile, name='profile'),
    path('user_manage/', views.user_manage, name='user_manage'),
    path('user_manage/edit/<int:user_id>/', views.user_edit, name='user_edit'),
    path('register/', views.register, name='register'),
    path('user_manage/reset_password/<int:user_id>/', views.user_reset_password, name='user_reset_password'),
    path('profile/change_password/', views.change_password, name='change_password'),
]