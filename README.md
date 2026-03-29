# video-song-tagger

自动识别视频文件中的背景音乐，并将歌曲信息（标题、艺术家）追加到视频文件名。

## 功能

- 支持两种识别引擎：
  - **Shazam**（免费，无需 API Key）
  - **ACRCloud**（需要 API Key）
- 支持批量处理目录，递归扫描子目录
- 识别成功后自动重命名：`原文件名 [歌曲 - 艺术家].扩展名`
- 已包含歌曲信息的文件自动跳过（Shazam 引擎）
- 支持格式：`mp4`、`mkv`、`avi`、`mov`、`flv`、`wmv`、`webm`、`m4v`

## 依赖

- Python 3.11+
- [FFmpeg](https://ffmpeg.org/)（需安装并加入 PATH）

```bash
uv sync
# 或
pip install shazamio requests
```

## 使用方法

### Shazam 引擎（推荐，免费）

```bash
python song_recognizer_shazam.py <视频目录或单个视频文件>

# 示例
python song_recognizer_shazam.py C:/Videos
python song_recognizer_shazam.py C:/Videos/myvideo.mp4
```

### ACRCloud 引擎

1. 注册 [ACRCloud](https://console.acrcloud.com/)，创建项目获取凭证
2. 在 `song_recognizer.py` 顶部填入 `ACR_HOST`、`ACR_ACCESS_KEY`、`ACR_ACCESS_SECRET`

```bash
python song_recognizer.py <视频目录或单个视频文件>
```

## 输出示例

```
myvideo.mp4  →  myvideo [Shape of You - Ed Sheeran].mp4
```
