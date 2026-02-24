from django.http import StreamingHttpResponse, HttpResponseRedirect, JsonResponse
from django.shortcuts import render, get_object_or_404
from django.views import View
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
import chardet
import os

# 导入模型
from index.models import Song, Dynamic, ShouCang
from user.models import MyUser


class PlayView(View):
    def get(self, request, song_id):
        # 热搜音乐
        search_song = Dynamic.objects.select_related('song').order_by('-dynamic_search').all()[:6]

        # 歌曲信息（增加异常处理，避免ID错误崩溃）
        try:
            song_info = get_object_or_404(Song, song_id=int(song_id))
        except ValueError:
            return JsonResponse({"msg": "歌曲ID格式错误", "error": 400})

        # ========== 核心修复：播放列表同步最新数据 ==========
        play_list = request.session.get('play_list', [])
        # 关键：遍历播放列表，从Song表同步最新的歌曲名称/歌手
        updated_play_list = []
        for item in play_list:
            try:
                # 从数据库获取最新的歌曲信息
                latest_song = Song.objects.get(song_id=item['song_id'])
                updated_play_list.append({
                    'song_id': item['song_id'],
                    'song_singer': latest_song.song_singer,
                    'song_name': latest_song.song_name,
                    'song_time': latest_song.song_time
                })
            except Song.DoesNotExist:
                # 跳过已删除的歌曲，避免报错
                continue

        # 替换为更新后的列表
        play_list = updated_play_list
        song_exist = False
        exist_index = -1

        # 检查歌曲是否已在列表中，并记录位置
        if play_list:
            for idx, item in enumerate(play_list):
                if int(song_id) == item['song_id']:
                    song_exist = True
                    exist_index = idx
                    break

        if song_exist:
            # 已存在：移除旧位置，插入到顶部（最后播放的在最前）
            played_song = play_list.pop(exist_index)
            play_list.insert(0, played_song)
        else:
            # 不存在：添加到列表顶部
            play_list.insert(0, {
                'song_id': int(song_id),
                'song_singer': song_info.song_singer,
                'song_name': song_info.song_name,
                'song_time': song_info.song_time
            })

        # 限制播放列表长度（可选，避免列表过长）
        if len(play_list) > 50:
            play_list = play_list[:50]

        # 强制保存Session修改（解决删除/修改后刷新失效问题）
        request.session['play_list'] = play_list
        request.session.modified = True

        # ========== 歌词读取逻辑（解决缺失+乱码） ==========
        song_lyrics = "暂无歌词"
        lyric_file_path = f'static/songLyric/{song_info.song_lyrics}'

        if song_info.song_lyrics != '暂无歌词' and os.path.exists(lyric_file_path):
            try:
                # 二进制读取检测编码
                with open(lyric_file_path, 'rb') as f:
                    raw_data = f.read()
                    encoding_result = chardet.detect(raw_data)
                    file_encoding = encoding_result['encoding'] or 'gbk'

                    # 修正错误编码检测结果
                    if file_encoding.lower() in ['ascii', 'ISO-8859-1']:
                        file_encoding = 'gbk'

                # 用正确编码读取歌词
                with open(lyric_file_path, 'r', encoding=file_encoding) as f:
                    song_lyrics = f.read()
            except Exception as e:
                song_lyrics = f"歌词加载异常：{str(e)[:50]}"

        # 相关歌曲推荐
        try:
            song_type = Song.objects.values('song_type').get(song_id=song_id)['song_type']
            song_relevant = Dynamic.objects.select_related('song').filter(
                song__song_type=song_type
            ).exclude(song__song_id=song_id).order_by('-dynamic_plays').all()[:6]
        except Exception as e:
            # 避免推荐逻辑报错影响主功能
            song_relevant = []
            print(f"相关歌曲推荐获取失败：{e}")

        # 更新播放次数
        try:
            dynamic_info, created = Dynamic.objects.get_or_create(
                song_id=int(song_id),
                defaults={'dynamic_plays': 1, 'dynamic_search': 0, 'dynamic_down': 0}
            )
            if not created:
                dynamic_info.dynamic_plays += 1
                dynamic_info.save()
        except Exception as e:
            # 播放次数更新失败不影响主功能
            print(f"播放次数更新失败：{e}")

        return render(request, 'play/play.html', locals())


class DownloadView(View):
    def get(self, request, song_id):
        # 查找歌曲信息（增加异常处理）
        try:
            song_info = get_object_or_404(Song, song_id=int(song_id))
        except ValueError:
            return JsonResponse({"msg": "歌曲ID格式错误", "error": 400})

        # 更新下载次数
        try:
            dynamic_info, created = Dynamic.objects.get_or_create(
                song_id=song_id,
                defaults={'dynamic_plays': 0, 'dynamic_search': 0, 'dynamic_down': 1}
            )
            if not created:
                dynamic_info.dynamic_down += 1
                dynamic_info.save()
        except Exception as e:
            print(f"下载次数更新失败：{e}")

        # 检查文件是否存在
        file_path = f'static/songFile/{song_info.song_file}'
        if not os.path.exists(file_path):
            return JsonResponse({"msg": "音频文件不存在", "error": 404})

        # 文件迭代器（流式下载）
        def file_iterator(file, chunk_size=512):
            with open(file, 'rb') as f:
                while True:
                    c = f.read(chunk_size)
                    if c:
                        yield c
                    else:
                        break

        # 优化下载文件名（处理特殊字符）
        filename = f"{song_info.song_name}-{song_info.song_singer}.mp3"
        filename = filename.replace('/', '_').replace('\\', '_').replace(':', '_').replace('*', '_').replace('?', '_')

        # 构建下载响应
        response = StreamingHttpResponse(file_iterator(file_path))
        response['Content-Type'] = 'application/octet-stream'
        response['Content-Disposition'] = f'attachment;filename="{filename}"'
        return response


@csrf_exempt
def shoucang(request, music_id):
    """歌曲收藏接口（优化参数校验+异常捕获）"""
    try:
        # 校验歌曲是否存在
        song_obj = get_object_or_404(Song, song_id=music_id)

        # 校验用户是否登录
        username = request.session.get('username', '')
        if not username:
            return JsonResponse({"msg": "请先登录", "error": 405})

        # 校验用户是否存在
        user_obj = get_object_or_404(MyUser, username=username)

        # 检查是否已收藏
        if ShouCang.objects.filter(music=song_obj, user=user_obj).exists():
            return JsonResponse({"msg": "已收藏该歌曲", "error": 1})

        # 创建收藏记录
        ShouCang.objects.create(music=song_obj, user=user_obj)
        return JsonResponse({"msg": "收藏成功", "error": 0})

    except Exception as e:
        return JsonResponse({"msg": f"收藏失败：{str(e)[:50]}", "error": 500})


def remove_from_playlist(request, song_id):
    """从播放列表删除歌曲（确保Session持久化）"""
    try:
        # 从Session读取播放列表
        play_list = request.session.get('play_list', [])
        if not play_list:
            return JsonResponse({'success': False, 'msg': '播放列表为空', 'error': 200})

        # 过滤掉要删除的歌曲
        new_playlist = [item for item in play_list if item['song_id'] != int(song_id)]

        # 关键步骤：直接覆盖Session并强制保存
        request.session['play_list'] = new_playlist
        request.session.modified = True  # 强制Django保存Session

        # 可选：直接保存Session对象（更保险）
        if hasattr(request.session, 'save'):
            request.session.save()

        return JsonResponse({
            'success': True,
            'msg': '已从播放列表移除',
            'count': len(new_playlist),
            'error': 0
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'msg': f'删除失败：{str(e)[:50]}',
            'error': 500
        })