import requests
import os
import sys
import re
import time
import json
from datetime import datetime

# ---------------------- 1. 配置路径（和你的项目一致） ----------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, 'static')
# 创建static目录（如果不存在）
os.makedirs(STATIC_DIR, exist_ok=True)

# 歌曲存储路径
STATIC_SONG_PATH = os.path.join(STATIC_DIR, 'songFile/')
STATIC_IMG_PATH = os.path.join(STATIC_DIR, 'songImg/')
STATIC_LYRIC_PATH = os.path.join(STATIC_DIR, 'songLyric/')
# 确保文件夹存在
for path in [STATIC_SONG_PATH, STATIC_IMG_PATH, STATIC_LYRIC_PATH]:
    os.makedirs(path, exist_ok=True)

# ---------------------- 2. 爬虫配置 ----------------------
headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36',
    'Referer': 'https://music.163.com/',
    'Accept': 'application/json, text/plain, */*',
    'Cookie': 'appver=2.0.2; NMTID=00O9V2Y6owAAFB9o8U1sXZ2w120V9oAAAGK8o080w'
}

# 标签-歌曲映射（可根据需要扩展）
LABEL_SONG_MAP = {
    "流行": ['心型圈','慢慢','我是一只鱼','触碰不到的你','恶魔的爱','暗恋魔术Crushcraft','可惜你不懂','拉过勾的',
           '一直很安静','心许百年','月亮不会奔你而来','失忆蝴蝶','单向箭头','梦臆','直到你降临','大雾','阿拉斯加海湾',
           '告罪书','海屿你','挚友']
    # 可添加更多分类和歌曲
    # "民谣": ['成都', '南山南'],
    # "摇滚": ['海阔天空']
}

# ---------------------- 核心：统一文件命名过滤函数（和导入脚本完全一致） ----------------------
def get_safe_filename(song_name, singer_name):
    """
    生成安全的文件名（和导入脚本的过滤规则完全一致）
    :param song_name: 歌曲名
    :param singer_name: 歌手名
    :return: 安全的基础文件名（歌名_歌手）
    """
    # 过滤非法字符（和导入脚本的规则完全一致）
    safe_song = re.sub(r'[\\/:*?"<>|()（）]', '', song_name)
    safe_singer = re.sub(r'[\\/:*?"<>|()（）]', '', singer_name)
    # 生成核心文件名：歌名_歌手（和导入脚本的优先匹配规则一致）
    return f"{safe_song}_{safe_singer}"

# ---------------------- 辅助函数：解析发行时间 ----------------------
def parse_release_time(publish_time):
    """
    解析网易云音乐的publishTime（毫秒级时间戳），返回标准化的日期字符串
    格式：YYYY-MM-DD，解析失败返回"未知时间"
    """
    if not publish_time or publish_time == '未知时间' or publish_time == 0:
        return '未知时间'

    try:
        # 处理时间戳（毫秒转秒）
        if isinstance(publish_time, int):
            timestamp = publish_time // 1000
            # 过滤无效时间戳（1970年之前或未来1年之后视为无效）
            if 0 < timestamp < time.time() + 31536000:
                return datetime.fromtimestamp(timestamp).strftime('%Y-%m-%d')
        # 处理字符串格式的时间
        elif isinstance(publish_time, str):
            # 匹配更多日期格式
            date_patterns = [
                r'(\d{4})-(\d{2})-(\d{2})',
                r'(\d{4})年(\d{2})月(\d{2})日',
                r'(\d{4})/(\d{2})/(\d{2})',
                r'(\d{4})年(\d{2})月',
                r'(\d{4})-(\d{2})'
            ]
            for pattern in date_patterns:
                match = re.search(pattern, publish_time)
                if match:
                    if len(match.groups()) == 3:
                        return f"{match.group(1)}-{match.group(2)}-{match.group(3)}"
                    elif len(match.groups()) == 2:
                        return f"{match.group(1)}-{match.group(2)}-01"
            # 只提取年份
            year_match = re.search(r'\d{4}', publish_time)
            if year_match:
                return f"{year_match.group(0)}-01-01"
    except Exception as e:
        print(f"⚠️ 解析发行时间失败：{publish_time} - {str(e)}")

    return '未知时间'

# ---------------------- 辅助函数：获取专辑详情（补充发行时间） ----------------------
def get_album_detail(album_id):
    """调用专辑详情接口，获取更完整的发行时间信息"""
    try:
        album_url = f'https://music.163.com/api/album/{album_id}'
        resp = requests.get(album_url, headers=headers, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        if data.get('code') == 200:
            return data.get('album', {})
    except Exception as e:
        print(f"⚠️ 获取专辑详情失败：{album_id} - {str(e)}")
    return {}

# ---------------------- 3. 爬取函数 ----------------------
def crawl_song_info(song_name, label_name):
    """爬取单首歌曲，返回包含label_name的完整信息（含标准化发行时间）"""
    try:
        # 1. 搜索歌曲（URL编码避免特殊字符问题）
        search_key = requests.utils.quote(song_name)
        search_url = f'https://music.163.com/api/cloudsearch/pc?s={search_key}&type=1&limit=1&offset=0'
        resp = requests.get(search_url, headers=headers, timeout=15)
        resp.raise_for_status()
        data = resp.json()

        # 兼容旧API
        if data.get('code') != 200:
            search_url = f'https://music.163.com/api/search/get/web?csrf_token=&type=1&s={search_key}&limit=1&offset=0'
            resp = requests.get(search_url, headers=headers, timeout=15)
            data = resp.json()
            if data.get('code') != 200:
                print(f"❌ 未找到歌曲：{song_name} (API返回异常)")
                return None

        songs = data.get('result', {}).get('songs', []) or data.get('data', {}).get('songs', [])
        if not songs:
            print(f"❌ 未找到歌曲：{song_name} (无搜索结果)")
            return None

        song = songs[0]
        music_id = song['id']
        music_name = song['name']
        music_singer = ','.join([a['name'] for a in song.get('artists', song.get('ar', []))])
        duration = song.get('duration', song.get('dt', 0)) // 1000
        music_time = f"{duration // 60}:{str(duration % 60).zfill(2)}"

        # 专辑信息
        album = song.get('album', song.get('al', {}))
        song_album = album.get('name', '未知专辑')
        album_id = album.get('id', '')

        # 核心：优先从专辑详情接口获取发行时间
        raw_publish_time = album.get('publishTime', '未知时间')
        # 如果搜索结果中没有发行时间，调用专辑详情接口补充
        if raw_publish_time == '未知时间' or raw_publish_time == 0 and album_id:
            album_detail = get_album_detail(album_id)
            raw_publish_time = album_detail.get('publishTime', raw_publish_time)

        song_release = parse_release_time(raw_publish_time)  # 标准化发行时间
        song_languages = '中文'
        song_type = label_name  # song_type和分类名一致

        # 2. 生成统一的基础文件名（和导入脚本匹配规则对齐）
        base_filename = get_safe_filename(music_name, music_singer)

        # 3. 下载音频（使用统一命名规则）
        audio_url = None
        # 尝试新API获取音频链接
        try:
            audio_api_url = f'https://music.163.com/song/url/v1?id={music_id}&level=standard'
            audio_resp = requests.get(audio_api_url, headers=headers, timeout=20)
            audio_data = audio_resp.json()
            audio_url = audio_data.get('data', [{}])[0].get('url', '')
        except:
            # 备用旧API
            audio_url = f'http://music.163.com/song/media/outer/url?id={music_id}.mp3'

        if not audio_url:
            print(f"❌ 无法获取{music_name}音频 (无有效链接)")
            return None

        audio_resp = requests.get(audio_url, headers=headers, timeout=20, stream=True, allow_redirects=True)
        audio_resp.raise_for_status()

        # 音频文件名：基础名.mp3（和导入脚本匹配规则一致）
        audio_filename = f'{base_filename}.mp3'
        audio_path = f'songFile/{audio_filename}'
        with open(os.path.join(STATIC_SONG_PATH, audio_filename), 'wb') as f:
            for chunk in audio_resp.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)

        # 4. 下载封面（使用统一命名规则）
        img_url = album.get('picUrl', album.get('pic_url', f'https://p1.music.126.net/6y-UleORITEDbvrOLV0Q8A/{music_id}.jpg'))
        img_resp = requests.get(img_url, headers=headers, timeout=10)
        img_resp.raise_for_status()
        img_filename = f'{base_filename}.jpg'
        img_path = f'songImg/{img_filename}'
        with open(os.path.join(STATIC_IMG_PATH, img_filename), 'wb') as f:
            f.write(img_resp.content)

        # 5. 下载歌词（使用统一命名规则）
        lyric = ""
        lyric_filename = f'{base_filename}.txt'
        try:
            lyric_url = f'https://music.163.com/api/song/lyric?id={music_id}&lv=-1'
            lyric_resp = requests.get(lyric_url, headers=headers, timeout=10)
            lyric_data = lyric_resp.json()
            lyric = lyric_data.get('lrc', {}).get('lyric', '') or '暂无歌词'
            with open(os.path.join(STATIC_LYRIC_PATH, lyric_filename), 'w', encoding='utf-8') as f:
                f.write(lyric)
        except:
            lyric = '暂无歌词'
            with open(os.path.join(STATIC_LYRIC_PATH, lyric_filename), 'w', encoding='utf-8') as f:
                f.write(f"【无歌词】{music_name} - {music_singer}")

        print(f"✅ 爬取成功：{music_name} - {music_singer} (分类：{label_name} | 发行时间：{song_release})")
        print(f"   📄 文件命名：{base_filename}.mp3/.txt/.jpg")
        # 返回包含标准化发行时间的完整数据
        return {
            'song_id': music_id,  # 新增：歌曲ID，便于后续关联
            'song_name': music_name,
            'song_singer': music_singer,
            'song_time': music_time,
            'song_album': song_album,
            'song_languages': song_languages,
            'song_type': song_type,
            'song_release': song_release,  # 标准化后的发行时间
            'song_release_raw': raw_publish_time,  # 保留原始发行时间
            'song_img': img_path,
            'song_lyrics': lyric_filename,  # 直接返回歌词文件名（而非内容）
            'song_file': audio_filename,   # 直接返回音频文件名（而非路径）
            'label_name': label_name
        }

    except Exception as e:
        print(f"❌ 爬取失败：{song_name} - {str(e)}")
        return None

# ---------------------- 4. 主函数：爬取并生成JSON ----------------------
def main():
    print(f"📌 开始爬取歌曲 ({datetime.now().strftime('%Y-%m-%d %H:%M:%S')})...")
    all_song_data = []

    # 遍历所有标签和歌曲
    for label_name, song_list in LABEL_SONG_MAP.items():
        print(f"\n============= 处理分类：{label_name} =============")
        for song_name in song_list:
            song_info = crawl_song_info(song_name, label_name)
            if song_info:
                all_song_data.append(song_info)
            time.sleep(3)  # 防反爬延迟

    # 生成song_data.json到正确路径
    json_path = os.path.join(STATIC_DIR, 'song_data.json')
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(all_song_data, f, ensure_ascii=False, indent=4)

    print(f"\n🎉 爬取完成！共获取 {len(all_song_data)} 首歌曲")
    print(f"📄 song_data.json已生成：{json_path}")
    # 统计发行时间解析情况
    known_release = sum(1 for song in all_song_data if song['song_release'] != '未知时间')
    print(f"📊 发行时间解析：{known_release}/{len(all_song_data)} 首歌曲解析成功")

if __name__ == '__main__':
    # 全局异常捕获，避免脚本崩溃
    try:
        main()
    except KeyboardInterrupt:
        print("\n⚠️ 脚本被手动终止")
    except Exception as e:
        print(f"\n❌ 脚本执行失败：{str(e)}")
        sys.exit(1)