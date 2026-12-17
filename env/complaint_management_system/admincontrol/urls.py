from django.urls import path

from . import views

app_name = 'admin_panel'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('notifications/feed/', views.notifications_feed, name='notifications_feed'),
    path('notifications/<int:pk>/', views.notification_open, name='notification_open'),
    path('notifications/read-all/', views.notifications_mark_all_read, name='notifications_mark_all_read'),
    path('complaints/', views.complaint_list, name='complaint_list'),
    path('complaints/<int:pk>/', views.complaint_detail, name='complaint_detail'),
    path('complaints/<int:pk>/edit/', views.complaint_edit, name='complaint_edit'),
    path('complaints/<int:pk>/delete/', views.complaint_delete, name='complaint_delete'),
    path('users/', views.user_list, name='user_list'),
    path('users/create/', views.user_create, name='user_create'),
    path('users/<int:pk>/', views.user_detail, name='user_detail'),
    path('users/<int:pk>/edit/', views.user_edit, name='user_edit'),
    path('users/<int:pk>/delete/', views.user_delete, name='user_delete'),
    path('categories/', views.category_list, name='category_list'),
    path('categories/create/', views.category_create, name='category_create'),
    path('categories/<int:pk>/', views.category_detail, name='category_detail'),
    path('categories/<int:pk>/edit/', views.category_edit, name='category_edit'),
    path('categories/<int:pk>/delete/', views.category_delete, name='category_delete'),
    path('departments/', views.department_list, name='department_list'),
    path('departments/create/', views.department_create, name='department_create'),
    path('departments/<int:pk>/', views.department_detail, name='department_detail'),
    path('departments/<int:pk>/edit/', views.department_edit, name='department_edit'),
    path('departments/<int:pk>/delete/', views.department_delete, name='department_delete'),
    path('responses/', views.response_list, name='response_list'),
    path('responses/create/', views.response_create, name='response_create'),
    path('responses/<int:pk>/', views.response_detail, name='response_detail'),
    path('responses/<int:pk>/edit/', views.response_edit, name='response_edit'),
    path('responses/<int:pk>/delete/', views.response_delete, name='response_delete'),
    path('status-history/', views.status_history_list, name='status_history_list'),
    path('status-history/create/', views.status_history_create, name='status_history_create'),
    path('status-history/<int:pk>/', views.status_history_detail, name='status_history_detail'),
]