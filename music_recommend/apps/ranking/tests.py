#爬虫
import requests
import os
import sys
import re
import time

# ---------------------- 1. 精准配置Django环境（修复模型导入） ----------------------
# 1. 指定项目内层目录（包含music/settings.py）
inner_music_recommend = r'D:/BYSJ+LW/Django深度学习音乐推荐系统/music_recommend/music_recommend'
sys.path.append(inner_music_recommend)
# 2. 配置Django settings
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'music.settings')

DJANGO_ENABLED = False
try:
    import django

    django.setup()
    # 核心修复：指定index目录的models.py（绝对路径导入，避免混淆）
    index_models_path = r'D:/BYSJ+LW/Django深度学习音乐推荐系统/music_recommend/music_recommend/apps/index'
    sys.path.append(index_models_path)
    # 导入index/models.py中的Song（确保该文件有Song模型）
    from models import Song as IndexSong  # 别名避免冲突

    DJANGO_ENABLED = True
    print("✅ Django环境初始化成功，可以写入数据库！")
except ModuleNotFoundError as e:
    print(f"❌ Django环境初始化失败：找不到模型文件 - {e}")
    print(f"   检查路径：{index_models_path}/models.py 是否存在")
except ImportError as e:
    print(f"❌ Django环境初始化失败：找不到Song模型 - {e}")
    print("   检查index/models.py中是否定义了Song类")
except Exception as e:
    print(f"❌ Django环境初始化失败：{e}")
print("爬虫功能仍可正常运行，音频和封面会保存到本地文件夹")

# ---------------------- 2. 基础配置 ----------------------
headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36',
    'Referer': 'https://music.163.com/',
    'Accept': 'application/json, text/plain, */*',
    'Cookie': 'appver=2.0.2'  # 模拟客户端，避免API限制
}

# 创建文件夹（确保路径正确）
STATIC_SONG_PATH = os.path.join(os.path.dirname(__file__), 'music_recommend/static/songFile/')
STATIC_IMG_PATH = os.path.join(os.path.dirname(__file__), 'musice_recommend/static/songImg/')
for path in [STATIC_SONG_PATH, STATIC_IMG_PATH]:
    if not os.path.exists(path):
        os.makedirs(path)


# ---------------------- 3. 核心爬取函数（修复picUrl字段+兼容API） ----------------------
def crawl_song_info(song_name):
    """纯API爬取，修复字段名+增强容错"""
    try:
        # 1. 搜索歌曲（兼容新版API）
        search_url = f'https://music.163.com/api/cloudsearch/pc?s={song_name}&type=1&limit=1&offset=0'
        resp = requests.get(search_url, headers=headers, timeout=15)
        resp.raise_for_status()
        data = resp.json()

        # 兼容新旧API返回结构
        if data.get('code') != 200:
            # 备用搜索接口
            search_url = f'https://music.163.com/api/search/get/web?csrf_token=&type=1&s={song_name}&limit=1&offset=0'
            resp = requests.get(search_url, headers=headers, timeout=15)
            data = resp.json()
            if data.get('code') != 200:
                print(f"❌ 未找到歌曲：{song_name}（API返回错误）")
                return None

        # 提取歌曲列表（兼容两种返回结构）
        songs = data.get('result', {}).get('songs', []) or data.get('data', {}).get('songs', [])
        if not songs:
            print(f"❌ 未找到歌曲：{song_name}（无搜索结果）")
            return None

        # 提取歌曲基础信息
        song = songs[0]
        music_id = song['id']
        music_name = song['name']
        music_singer = ','.join([a['name'] for a in song.get('artists', song.get('ar', []))])

        # 转换时长（毫秒→分:秒）
        duration = song.get('duration', song.get('dt', 0)) // 1000
        music_time = f"{duration // 60}:{str(duration % 60).zfill(2)}"

        # 2. 下载音频文件（增强容错）
        audio_url = f'http://music.163.com/song/media/outer/url?id={music_id}.mp3'
        try:
            audio_resp = requests.get(audio_url, headers=headers, timeout=20, stream=True, allow_redirects=True)
            audio_resp.raise_for_status()
        except:
            # 备用音频接口
            audio_url = f'https://music.163.com/song/url/v1?id={music_id}&level=standard'
            audio_resp = requests.get(audio_url, headers=headers, timeout=20)
            audio_data = audio_resp.json()
            audio_url = audio_data.get('data', [{}])[0].get('url', '')
            if not audio_url:
                print(f"❌ 无法获取{song_name}音频地址")
                return None
            audio_resp = requests.get(audio_url, headers=headers, timeout=20, stream=True)

        # 处理文件名特殊字符
        safe_name = re.sub(r'[\\/:*?"<>|]', '_', f'{music_name}_{music_singer}')
        audio_filename = f'{safe_name}.mp3'
        audio_path = f'songFile/{audio_filename}'
        # 分块下载音频
        with open(os.path.join(STATIC_SONG_PATH, audio_filename), 'wb') as f:
            for chunk in audio_resp.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)

        # 3. 下载封面图片（修复picUrl→pic_url，兼容两种字段名）
        album = song.get('album', song.get('al', {}))
        img_url = album.get('pic_url', album.get('picUrl', ''))
        if not img_url:
            img_url = f'https://p1.music.126.net/6y-UleORITEDbvrOLV0Q8A/{music_id}.jpg'  # 备用封面接口
        img_resp = requests.get(img_url, headers=headers, timeout=10)
        img_resp.raise_for_status()
        img_filename = f'{safe_name}.jpg'
        img_path = f'songImg/{img_filename}'
        with open(os.path.join(STATIC_IMG_PATH, img_filename), 'wb') as f:
            f.write(img_resp.content)

        # 4. 获取歌词（增强容错）
        lyric = ""
        try:
            lyric_url = f'https://music.163.com/api/song/lyric?id={music_id}&lv=-1'
            lyric_resp = requests.get(lyric_url, headers=headers, timeout=10)
            lyric_data = lyric_resp.json()
            lyric = lyric_data.get('lrc', {}).get('lyric', '') or lyric_data.get('lyric', '')
        except:
            print(f"⚠️ 无法获取{song_name}歌词（非核心错误）")

        print(f"✅ 爬取成功：{music_name} - {music_singer}")
        return {
            'song_name': music_name,
            'song_singer': music_singer,
            'song_time': music_time,
            'song_file': audio_path,
            'song_img': img_path,
            'song_lyrics': lyric
        }

    except Exception as e:
        print(f"❌ 爬取失败：{song_name} - {str(e)}")
        return None


# ---------------------- 4. 写入数据库（修复模型引用） ----------------------
def save_to_db(song_info):
    if not song_info or not DJANGO_ENABLED:
        return False
    try:
        # 使用别名IndexSong（避免和其他models冲突）
        song, created = IndexSong.objects.update_or_create(
            song_name=song_info['song_name'],
            song_singer=song_info['song_singer'],
            defaults=song_info
        )
        if created:
            print(f"✅ 写入数据库：{song.song_name}")
        else:
            print(f"ℹ️ 更新数据库：{song.song_name}")
        return True
    except Exception as e:
        print(f"❌ 写入数据库失败：{e}")
        return False


# ---------------------- 5. 主函数 ----------------------
def main(song_names):
    print("\n📌 开始批量爬取歌曲...")
    for idx, name in enumerate(song_names):
        print(f"\n[{idx + 1}/{len(song_names)}] 处理：{name}")
        song_info = crawl_song_info(name)
        if song_info:
            save_to_db(song_info)
        time.sleep(3)  # 防反爬间隔


# ---------------------- 运行入口 ----------------------
if __name__ == '__main__':
    target_songs = ['偷偷做个梦', '开始懂了', '遗憾', '多远都要在一起', '来自天堂的魔鬼']
    main(target_songs)
    print("\n🎉 所有任务完成！")