"""music URL Configuration
The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/2.1/topics/http/urls/
"""
from django.urls import path, include
from django.contrib import admin
from index.views import IndexViews, new_songs_list

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('index.urls')),          # index应用路由
    path('comment/', include('comment.urls')),# 评论路由
    path('play/', include('play.urls')),      # 播放路由（核心）
    path('search/', include('search.urls')),  # 搜索路由
    path('', include('ranking.urls')),        # 推荐路由
    path('user/', include('user.urls')),      # 用户路由
    path('new/', new_songs_list, name='new_songs_list'),  # 新歌速递
]

# 404/500页面配置（可选启用）
# from index import views
# handler404 = views.page_not_found
# handler500 = views.page_not_found