#!/usr/bin/env python3
"""
根据视频音频识别歌曲名称（使用 Shazam，完全免费），并将歌曲名追加到视频文件名。

依赖安装:
    uv add shazamio asyncio

用法:
    python song_recognizer_shazam.py <视频目录或单个视频文件>

示例:
    python song_recognizer_shazam.py C:/Videos
    python song_recognizer_shazam.py C:/Videos/myvideo.mp4
"""

import os
import sys
import asyncio
import subprocess
import tempfile
from shazamio import Shazam

SUPPORTED_EXTS = {".mp4", ".mkv", ".avi", ".mov", ".flv", ".wmv", ".webm", ".m4v"}


def extract_audio_wav(video_path: str, duration: int = 20) -> str:
    """用 ffmpeg 从视频中提取一段 WAV 音频，返回临时文件路径。"""
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    tmp.close()
    cmd = [
        "ffmpeg", "-y",
        "-i", video_path,
        "-t", str(duration),
        "-ar", "44100",
        "-ac", "1",
        "-f", "wav",
        "-loglevel", "error",
        tmp.name,
    ]
    result = subprocess.run(cmd, capture_output=True)
    if result.returncode != 0:
        os.unlink(tmp.name)
        raise RuntimeError(f"ffmpeg 提取音频失败: {result.stderr.decode(errors='ignore')}")
    return tmp.name


async def recognize_song(video_path: str, retries: int = 3, retry_delay: float = 5.0) -> dict | None:
    """识别视频中的歌曲，返回包含 title/artist 的字典，识别失败返回 None。"""
    print("  提取音频中...")
    wav_path = extract_audio_wav(video_path)
    try:
        shazam = Shazam()
        for attempt in range(1, retries + 1):
            try:
                print(f"  识别中{'（第 ' + str(attempt) + ' 次尝试）' if attempt > 1 else ''}...")
                out = await shazam.recognize(wav_path)
                track = out.get("track")
                if not track:
                    print("  识别结果: 未找到歌曲")
                    return None
                title = track.get("title", "").strip()
                artist = track.get("subtitle", "").strip()
                return {"title": title, "artists": artist}
            except Exception as e:
                if attempt < retries:
                    wait = retry_delay * attempt
                    print(f"  连接失败，{wait:.0f} 秒后重试... ({e})")
                    await asyncio.sleep(wait)
                else:
                    raise
    finally:
        os.unlink(wav_path)


def sanitize_filename(name: str) -> str:
    """移除文件名中不允许的字符。"""
    for ch in r'\/:*?"<>|':
        name = name.replace(ch, "_")
    return name.strip()


def rename_video(video_path: str, song_info: dict) -> str:
    """将歌曲信息追加到视频文件名。"""
    directory = os.path.dirname(video_path)
    base = os.path.basename(video_path)
    name, ext = os.path.splitext(base)

    song_label = sanitize_filename(f"{song_info['title']} - {song_info['artists']}")

    # 若文件名已包含该标记则跳过
    if f"[{song_label}]" in name:
        return video_path

    new_name = f"{name} [{song_label}]{ext}"
    new_path = os.path.join(directory, new_name)

    counter = 1
    while os.path.exists(new_path):
        new_name = f"{name} [{song_label}] ({counter}){ext}"
        new_path = os.path.join(directory, new_name)
        counter += 1

    os.rename(video_path, new_path)
    return new_path


async def process_path(target: str):
    """处理单个文件或目录（递归）下的所有视频。"""
    if os.path.isfile(target):
        video_files = [target] if os.path.splitext(target)[1].lower() in SUPPORTED_EXTS else []
    elif os.path.isdir(target):
        video_files = [
            os.path.join(root, f)
            for root, _, files in os.walk(target)
            for f in files
            if os.path.splitext(f)[1].lower() in SUPPORTED_EXTS
        ]
    else:
        print(f"路径不存在: {target}")
        return

    if not video_files:
        print("未找到支持的视频文件。")
        return

    print(f"找到 {len(video_files)} 个视频文件\n")

    for video_path in video_files:
        print(f"处理: {os.path.basename(video_path)}")
        name = os.path.splitext(os.path.basename(video_path))[0]
        if "[" in name and "]" in name:
            print(f"  跳过（文件名已包含歌曲信息）")
            print()
            continue
        try:
            song_info = await recognize_song(video_path)
            if song_info:
                new_path = rename_video(video_path, song_info)
                if new_path != video_path:
                    print(f"  重命名 -> {os.path.basename(new_path)}")
                else:
                    print(f"  跳过（文件名已包含歌曲信息）")
            else:
                print("  跳过（未识别到歌曲）")
        except Exception as e:
            print(f"  出错: {e}")
        print()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python song_recognizer_shazam.py <视频目录或视频文件路径>")
        sys.exit(1)

    asyncio.run(process_path(sys.argv[1]))
