"""音频文件的几样基本信息，歌和音效共用：认得哪些扩展名、多长、回给浏览器时说是什么类型。

  AUDIO_SUFFIXES   认得的音频扩展名（小写，带点）
  is_audio(文件)   扩展名是不是认得的音频
  duration(文件)   多少秒：wav 直接读文件头（快，音效多是 wav），别的用 ffprobe，没有 ffprobe 用 macOS 自带的 afinfo。
                   读不出来抛 AudioError（可能不是音频，或者文件坏了）
  mime(文件)       回给浏览器的类型
"""
from __future__ import annotations

import re
import shutil
import subprocess
import wave
from pathlib import Path

AUDIO_SUFFIXES = {'.mp3', '.m4a', '.aac', '.wav', '.flac', '.ogg', '.opus', '.aiff', '.aif'}
FFPROBE = shutil.which('ffprobe') or '/opt/homebrew/bin/ffprobe'
AFINFO = '/usr/bin/afinfo'                                          # macOS 自带的音频信息工具
MIMES = {'.mp3': 'audio/mpeg', '.wav': 'audio/wav', '.flac': 'audio/flac', '.ogg': 'audio/ogg', '.opus': 'audio/ogg',
         '.aiff': 'audio/aiff', '.aif': 'audio/aiff'}


class AudioError(Exception):
    """读不出这个音频：带一句给人看的原因。"""


def is_audio(path: Path) -> bool:
    return path.suffix.lower() in AUDIO_SUFFIXES


def mime(path: Path) -> str:
    return MIMES.get(path.suffix.lower(), 'audio/mp4')              # m4a、aac 和认不出的都按 mp4 说，浏览器自己会再认


def duration(path: Path) -> float:
    if path.suffix.lower() == '.wav':
        try:
            with wave.open(str(path), 'rb') as w:
                return w.getnframes() / float(w.getframerate())
        except (OSError, EOFError, wave.Error, ZeroDivisionError):
            pass                                                    # 有的 wav 是压缩格式，标准库读不了：交给下面
    try:
        if Path(FFPROBE).is_file():
            r = subprocess.run([FFPROBE, '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', str(path)],
                               capture_output=True, text=True, timeout=30)
            return float(r.stdout.strip())
        r = subprocess.run([AFINFO, str(path)], capture_output=True, text=True, timeout=30)
        return float(re.search(r'estimated duration: ([\d.]+) sec', r.stdout).group(1))
    except (OSError, ValueError, AttributeError, subprocess.SubprocessError):
        raise AudioError('读不出这个文件的时长：可能不是音频，或者文件坏了') from None
