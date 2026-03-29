#!/usr/bin/env python3
"""
根据视频音频识别歌曲名称，并将歌曲名追加到视频文件名。

依赖安装:
    pip install acrcloud-sdk-python ffmpeg-python

使用前需要:
    1. 注册 ACRCloud: https://console.acrcloud.com/
    2. 创建项目，获取 host / access_key / access_secret
    3. 复制 .env.example 为 .env，填入你的 ACRCloud 凭证

用法:
    python song_recognizer.py <视频目录或单个视频文件>

示例:
    python song_recognizer.py C:/Videos
    python song_recognizer.py C:/Videos/myvideo.mp4
"""

import os
import sys
import json
import base64
import hashlib
import hmac
import time
import subprocess
import tempfile
import requests
from dotenv import load_dotenv

load_dotenv()

ACR_HOST = os.environ.get("ACR_HOST", "identify-ap-southeast-1.acrcloud.com")
ACR_ACCESS_KEY = os.environ.get("ACR_ACCESS_KEY", "")
ACR_ACCESS_SECRET = os.environ.get("ACR_ACCESS_SECRET", "")

SUPPORTED_EXTS = {".mp4", ".mkv", ".avi", ".mov", ".flv", ".wmv", ".webm", ".m4v"}


def extract_audio_wav(video_path: str, duration: int = 20) -> bytes:
    """用 ffmpeg 从视频中提取一段 WAV 音频字节（单声道 16kHz 16bit）。"""
    cmd = [
        "ffmpeg", "-y",
        "-i", video_path,
        "-t", str(duration),
        "-ar", "16000",
        "-ac", "1",
        "-f", "wav",
        "-loglevel", "error",
        "pipe:1",
    ]
    result = subprocess.run(cmd, capture_output=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg 提取音频失败: {result.stderr.decode(errors='ignore')}")
    return result.stdout


def build_acrcloud_signature(access_secret: str, timestamp: str) -> str:
    string_to_sign = f"POST\n/v1/identify\n{ACR_ACCESS_KEY}\naudio\n1\n{timestamp}"
    hmac_obj = hmac.new(
        access_secret.encode("utf-8"),
        string_to_sign.encode("utf-8"),
        digestmod=hashlib.sha1,
    )
    return base64.b64encode(hmac_obj.digest()).decode("utf-8")


def recognize_song(video_path: str) -> dict | None:
    """识别视频中的歌曲，返回包含 title/artist 的字典，识别失败返回 None。"""
    print(f"  提取音频中...")
    audio_data = extract_audio_wav(video_path)

    timestamp = str(int(time.time()))
    signature = build_acrcloud_signature(ACR_ACCESS_SECRET, timestamp)

    files = {
        "sample": ("audio.wav", audio_data, "audio/wav"),
    }
    data = {
        "access_key": ACR_ACCESS_KEY,
        "sample_bytes": len(audio_data),
        "timestamp": timestamp,
        "signature": signature,
        "data_type": "audio",
        "signature_version": "1",
    }

    url = f"https://{ACR_HOST}/v1/identify"
    print(f"  识别中...")
    resp = requests.post(url, files=files, data=data, timeout=30)
    resp.raise_for_status()
    result = resp.json()

    status_code = result.get("status", {}).get("code", -1)
    if status_code != 0:
        msg = result.get("status", {}).get("msg", "未知错误")
        print(f"  识别结果: 未找到歌曲（{msg}）")
        return None

    music = result["metadata"]["music"][0]
    title = music.get("title", "").strip()
    artists = ", ".join(a["name"] for a in music.get("artists", []))
    return {"title": title, "artists": artists}


def sanitize_filename(name: str) -> str:
    """移除文件名中不允许的字符。"""
    forbidden = r'\/:*?"<>|'
    for ch in forbidden:
        name = name.replace(ch, "_")
    return name.strip()


def rename_video(video_path: str, song_info: dict) -> str:
    """将歌曲名追加到视频文件名，返回新路径。"""
    directory = os.path.dirname(video_path)
    basename = os.path.basename(video_path)
    name, ext = os.path.splitext(basename)

    song_label = song_info["title"]
    if song_info["artists"]:
        song_label += f" - {song_info['artists']}"
    song_label = sanitize_filename(song_label)

    new_name = f"{name} [{song_label}]{ext}"
    new_path = os.path.join(directory, new_name)

    # 避免覆盖已有文件
    counter = 1
    while os.path.exists(new_path):
        new_name = f"{name} [{song_label}] ({counter}){ext}"
        new_path = os.path.join(directory, new_name)
        counter += 1

    os.rename(video_path, new_path)
    return new_path


def process_path(target: str):
    """处理单个文件或目录下的所有视频。"""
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
            song_info = recognize_song(video_path)
            if song_info:
                new_path = rename_video(video_path, song_info)
                print(f"  重命名 -> {os.path.basename(new_path)}")
            else:
                print(f"  跳过（未识别到歌曲）")
        except Exception as e:
            print(f"  出错: {e}")
        print()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python song_recognizer.py <视频目录或视频文件路径>")
        sys.exit(1)

    if ACR_ACCESS_KEY == "your_access_key":
        print("错误: 请先在脚本顶部填入你的 ACRCloud 凭证（ACR_HOST / ACR_ACCESS_KEY / ACR_ACCESS_SECRET）")
        sys.exit(1)

    process_path(sys.argv[1])
