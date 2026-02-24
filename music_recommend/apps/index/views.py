from django.shortcuts import render, get_object_or_404, redirect
from django.views import View
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
import json

# 导入模型
from index.models import Song, Dynamic, Label, ShouCang
from user.models import MyUser


# 首页视图
class IndexViews(View):
    def get(self, request):
        # 热搜歌曲
        search_song = Dynamic.objects.select_related('song').order_by('-dynamic_search').all()[:6]
        yue_song = Dynamic.objects.select_related('song').order_by('-dynamic_search').all()[:3]

        # 歌曲分类
        label_list = Dynamic.objects.select_related('song').order_by('-dynamic_plays').all()[:3]
        # 热门歌曲
        play_hot_song = Dynamic.objects.select_related('song').order_by('-dynamic_plays').all()[:10]
        # 新歌速递（首页展示3条）
        daily_recommendation = Song.objects.order_by('-song_release').all()[:3]
        # 热门搜索、热门下载
        search_ranking = search_song[:6]
        down_ranking = Dynamic.objects.select_related('song').order_by('-dynamic_down').all()[:6]
        all_ranking = [search_song, down_ranking]

        return render(request, 'index/index.html', locals())


# 新歌速递列表视图（/new 页面）
def new_songs_list(request):
    """新歌速递全部列表页 - 按发行时间倒序展示所有歌曲"""
    try:
        # 按发行时间倒序获取所有歌曲
        songs = Song.objects.all().order_by('-song_release')
        # 热门搜索歌曲（用于页面头部）
        search_song = Dynamic.objects.select_related('song').order_by('-dynamic_search').all()[:6]

        return render(request, 'new_songs_list.html', {
            'songs': songs,
            'search_song': search_song,
            # 移除冗余的日榜/月榜数据（因为前端已删除对应展示）
        })
    except Exception as e:
        # 异常处理：避免数据查询失败导致页面崩溃
        return render(request, 'new_songs_list.html', {
            'songs': [],
            'search_song': [],
            'error_msg': f"数据加载失败：{str(e)}"
        })


# 播放视图（补充：播放页面核心逻辑）
def play(request, song_id):
    """歌曲播放页面 - 提供播放数据和播放列表"""
    # 获取当前播放歌曲信息
    song_info = get_object_or_404(Song, song_id=song_id)
    # 获取歌曲歌词
    song_lyrics = song_info.song_lyrics if song_info.song_lyrics else "暂无歌词"

    # 热门搜索歌曲（用于页面头部）
    search_song = Dynamic.objects.select_related('song').order_by('-dynamic_search').all()[:6]

    # 构建播放列表（从数据库获取或从session读取）
    if 'playlist' not in request.session:
        # 初始化播放列表：包含当前歌曲 + 推荐歌曲
        play_list = [song_info]
        # 补充推荐歌曲（排除当前歌曲）
        recommend_songs = Song.objects.exclude(song_id=song_id).order_by('-song_release')[:9]
        play_list.extend(recommend_songs)
        request.session['playlist'] = [
            {
                'song_id': song.song_id,
                'song_name': song.song_name,
                'song_singer': song.song_singer
            } for song in play_list
        ]
    else:
        # 从session读取播放列表
        play_list = request.session['playlist']
        # 确保当前歌曲在播放列表中
        current_song_in_list = any(item['song_id'] == song_id for item in play_list)
        if not current_song_in_list:
            play_list.insert(0, {
                'song_id': song_info.song_id,
                'song_name': song_info.song_name,
                'song_singer': song_info.song_singer
            })
            request.session['playlist'] = play_list

    # 相关歌曲推荐
    song_relevant = Dynamic.objects.select_related('song').exclude(song__song_id=song_id)[:6]

    # 更新播放次数
    dynamic, created = Dynamic.objects.get_or_create(song=song_info)
    dynamic.dynamic_plays += 1
    dynamic.save()

    return render(request, 'play.html', {
        'song_info': song_info,
        'song_lyrics': song_lyrics,
        'search_song': search_song,
        'play_list': play_list,
        'song_relevant': song_relevant
    })


# 收藏歌曲接口
@csrf_exempt
def shoucang(request, song_id):
    """歌曲收藏接口 - 适配播放页面的收藏功能"""
    if not request.user.is_authenticated:
        return JsonResponse({'error': 405, 'msg': '未登录'})

    try:
        song = get_object_or_404(Song, song_id=song_id)
        user = request.user

        # 检查是否已收藏
        exists = ShouCang.objects.filter(music=song, user=user).exists()
        if exists:
            return JsonResponse({'error': 1, 'msg': '已收藏该歌曲'})

        # 创建收藏记录
        ShouCang.objects.create(music=song, user=user)
        return JsonResponse({'error': 0, 'msg': '收藏成功'})
    except Exception as e:
        return JsonResponse({'error': 2, 'msg': f'收藏失败：{str(e)}'})


# 播放列表删除接口（适配播放页面的删除功能）
@csrf_exempt
@require_http_methods(["DELETE"])
def remove_from_playlist(request, song_id):
    """从播放列表删除歌曲 - 前端删除后同步后端"""
    try:
        # 从session中删除歌曲
        if 'playlist' in request.session:
            playlist = request.session['playlist']
            # 过滤掉要删除的歌曲
            new_playlist = [item for item in playlist if item['song_id'] != int(song_id)]
            request.session['playlist'] = new_playlist

            return JsonResponse({
                'success': True,
                'msg': '删除成功',
                'new_playlist_length': len(new_playlist)
            })

        return JsonResponse({'success': False, 'msg': '播放列表为空'})
    except Exception as e:
        return JsonResponse({'success': False, 'msg': f'删除失败：{str(e)}'})


# 辅助：下载歌曲（可选，补充完整功能）
def download(request, song_id):
    """歌曲下载接口 - 适配播放页面的下载按钮"""
    song = get_object_or_404(Song, song_id=song_id)
    # 更新下载次数
    dynamic, created = Dynamic.objects.get_or_create(song=song)
    dynamic.dynamic_down += 1
    dynamic.save()

    # 这里可添加实际的文件下载逻辑
    return JsonResponse({'error': 0, 'msg': '下载功能已触发', 'song_name': song.song_name})


# 辅助：歌曲评论（可选，补充完整功能）
def comment(request, song_id):
    """歌曲评论页面"""
    song = get_object_or_404(Song, song_id=song_id)
    return render(request, 'comment.html', {'song': song})