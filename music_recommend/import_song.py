import os
import sys
import json
import django
import re
from django.db import models  # 新增：用于聚合查询最大ID

# ---------------------- 1. 精准适配路径 ----------------------
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(SCRIPT_DIR, 'static')
# 歌词/音频文件实际存放目录
LYRIC_DIR = os.path.join(STATIC_DIR, 'songLyric')
SONG_FILE_DIR = os.path.join(STATIC_DIR, 'songFile')
IMG_DIR = os.path.join(STATIC_DIR, 'songImg')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'music.settings')

try:
    from django.apps import apps
    from django.conf import settings

    settings.MODEL_MODULES = {'index': 'apps.index.models'}
    django.setup()
    Song = apps.get_model('index', 'Song')
    Label = apps.get_model('index', 'Label')
    print("✅ Django环境初始化成功！")
except Exception as e:
    print(f"❌ Django环境初始化失败：{e}")
    import traceback

    traceback.print_exc()
    sys.exit(1)

# ---------------------- 3. 初始化分类 ----------------------
def init_labels():
    label_list = [(1, "民谣"), (2, "爱情"), (3, "失恋"), (4, "流行")]
    for label_id, label_name in label_list:
        Label.objects.update_or_create(
            label_id=label_id,
            defaults={"label_name": label_name}
        )
    print(f"✅ 分类初始化完成：{[name for _, name in label_list]}")

# ---------------------- 4. 导入歌曲（直接使用爬虫生成的文件名，ID连续递增） ----------------------
DATA_JSON_PATH = os.path.join(STATIC_DIR, 'song_data.json')
print(f"🔍 正在查找JSON文件：{DATA_JSON_PATH}")

def import_songs_to_db():
    init_labels()

    if not os.path.exists(DATA_JSON_PATH):
        print(f"❌ 未找到song_data.json，路径：{DATA_JSON_PATH}")
        return

    # 确保目录存在
    os.makedirs(LYRIC_DIR, exist_ok=True)
    os.makedirs(SONG_FILE_DIR, exist_ok=True)
    os.makedirs(IMG_DIR, exist_ok=True)
    print(f"📂 歌词文件目录：{LYRIC_DIR}")
    print(f"📂 音频文件目录：{SONG_FILE_DIR}")
    print(f"📂 封面文件目录：{IMG_DIR}")

    with open(DATA_JSON_PATH, 'r', encoding='utf-8') as f:
        song_list = json.load(f)

    label_map = {"民谣": 1, "爱情": 2, "失恋": 3, "流行": 4}
    success, failed = 0, 0

    # 核心：获取当前数据库中最大的song_id，作为新增数据的起始ID
    max_song_id = Song.objects.all().aggregate(models.Max('song_id'))['song_id__max'] or 0
    next_song_id = max_song_id + 1  # 下一个要分配的ID

    for song_data in song_list:
        try:
            # 提取基础字段
            song_name = song_data['song_name']
            song_singer = song_data['song_singer']
            song_time = song_data.get('song_time', '0:00')
            song_album = song_data.get('song_album', '未知专辑')
            song_languages = song_data.get('song_languages', '中文')
            song_type = song_data.get('song_type', '流行')
            song_release = song_data.get('song_release', '未知时间')

            # 核心：直接使用爬虫生成的文件名（无需再匹配）
            song_img = os.path.basename(song_data.get('song_img', '')) or 'default.jpg'
            song_lyrics = song_data.get('song_lyrics', '')  # 爬虫生成的歌词文件名
            song_file = song_data.get('song_file', '')      # 爬虫生成的音频文件名

            # 校验文件是否存在（兜底）
            if not os.path.exists(os.path.join(LYRIC_DIR, song_lyrics)):
                print(f"⚠️  歌词文件不存在：{song_lyrics}，已跳过校验")
            if not os.path.exists(os.path.join(SONG_FILE_DIR, song_file)):
                print(f"⚠️  音频文件不存在：{song_file}，已跳过校验")

            # 匹配分类
            label_name = song_data.get('label_name', song_type)
            label_id = label_map.get(label_name, 4)
            label_obj = Label.objects.get(label_id=label_id)

            # 先检查歌曲是否已存在（按歌名+歌手唯一判断）
            existing_song = Song.objects.filter(
                song_name=song_name,
                song_singer=song_singer
            ).first()

            if existing_song:
                # 已存在则更新，保留原有ID
                existing_song.song_time = song_time
                existing_song.song_album = song_album
                existing_song.song_languages = song_languages
                existing_song.song_type = label_name
                existing_song.song_release = song_release
                existing_song.song_img = song_img
                existing_song.song_lyrics = song_lyrics
                existing_song.song_file = song_file
                existing_song.label = label_obj
                existing_song.save()
                status = "ℹ️ 更新"
                print(
                    f"{status}：{song_name} - {song_singer} | ID：{existing_song.song_id} | 分类：{label_name}(id={label_id}) | 音频：{song_file} | 歌词：{song_lyrics}")
            else:
                # 不存在则新增，手动分配连续的ID
                song = Song.objects.create(
                    song_id=next_song_id,  # 手动指定连续ID
                    song_name=song_name,
                    song_singer=song_singer,
                    song_time=song_time,
                    song_album=song_album,
                    song_languages=song_languages,
                    song_type=label_name,
                    song_release=song_release,
                    song_img=song_img,
                    song_lyrics=song_lyrics,
                    song_file=song_file,
                    label=label_obj
                )
                status = "✅ 新增"
                print(
                    f"{status}：{song_name} - {song_singer} | ID：{next_song_id} | 分类：{label_name}(id={label_id}) | 音频：{song_file} | 歌词：{song_lyrics}")
                next_song_id += 1  # 下一条新增数据ID+1

            success += 1

        except Exception as e:
            print(f"❌ 失败：{song_data.get('song_name', '未知歌曲')} → {str(e)}")
            failed += 1

    # 最终统计
    print(f"\n🎉 导入完成 | 成功：{success} 条 | 失败：{failed} 条")
    print("\n📌 数据库分类列表：")
    for label in Label.objects.all().order_by('label_id'):
        print(f"   label_id={label.label_id} → {label.label_name}")

if __name__ == '__main__':
    import_songs_to_db()