from django.urls import path
from . import views

urlpatterns = [
    # 播放页面：/play/歌曲ID/
    path('<int:song_id>/', views.PlayView.as_view(), name='play'),
    # 下载接口：/play/download/歌曲ID/
    path('download/<int:song_id>/', views.DownloadView.as_view(), name='download'),
    # 收藏接口：/play/shoucang/歌曲ID/
    path('shoucang/<int:music_id>/', views.shoucang, name='shoucang'),
    # 播放列表删除接口：/play/api/playlist/remove/歌曲ID/
    path('api/playlist/remove/<int:song_id>/', views.remove_from_playlist, name='remove_from_playlist'),
]