"""新音效转格式（规格-06、工单-030）：把「待整理」里不合格式的转成短视频用的 AAC .m4a，转完逐个核对，原文件进废纸篓。

用法：python3 -I scripts/sfx/convert.py <音效库> [--do]
  不带 --do  只列出每个文件怎么处理：要转、不用转（为什么）、不管（为什么）
  带 --do    照做。转出来的先写成隐藏的临时文件，核对过才换上，原文件进废纸篓；核对不过的换高一档再转，
             最高档也不行就留着原文件、删掉转出来的。中断了再跑一次就行（转好的已经是 .m4a，不会再转）。
标准和 2026-12-10 转整个音效库是同一套：
  - 苹果编码器（ffmpeg 的 aac_at）可变码率，先用 q5（复杂的声音约 165kbps）；
  - 高于 48kHz 的降到 48kHz，AAC 不支持的采样率换成往上最近的一档；
  - 四声道按 ITU 合成立体声（同侧前路 + 0.707×后路，合成后超过 -1dBFS 的整体压低到 -1dBFS），别的多声道降成立体声；
  - 已经是 AAC 的 .m4a、≤200kbps 的 MP3 和 AAC 不重压；视频取出第一条声音；不是音频也不是视频的不管（体检会报）。
核对：完整解码一遍不报错、时长差不超过 0.05 秒、整体响度差不超过 0.3dB（几乎没声音的比峰值，差不超过 1dB）。
  高音多的声音（金属、钹、吱嘎声）q5 会削掉一截高频、响度差变大：换 q2、q0 再转；
  q0 的响度差在 1dB 以内（峰值差在 1.5dB 以内）也用它，再大就留原文件。
需要 ffmpeg 和 ffprobe（Homebrew 装的 ffmpeg 带 aac_at）。
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'server'))
sys.path.insert(0, str(HERE))
from checkup import KEEP_MAX_KBPS, kind, probe, walk  # noqa: E402
from organize import move_to_trash  # noqa: E402
from sfx_standard import INBOX  # noqa: E402

QUALITIES = ('5', '2', '0')                                         # 一档比一档高
CLOSE, LOOSE = (0.3, 1.0), (1.0, 1.5)                            # 算「一样」的响度差、峰值差（dB）：每一档要求的、最高档放宽到的
MAX_DRIFT = 0.05                                                    # 时长最多差几秒
SILENT = -70                                                        # 整体响度低于它算几乎没声音，改比峰值
AAC_RATES = [8000, 11025, 12000, 16000, 22050, 24000, 32000, 44100, 48000]
KEEP_CODEC = {'.mp3': {'mp3'}, '.aac': {'aac'}, '.m4a': {'aac'}}
PEAK_LIMIT = -1.0                                                   # 四声道合成后的峰值上限
WORKERS = 4
SAY = {'convert': '转', 'keep': '不用转', 'skip': '不管'}


def out_rate(rate: int) -> int | None:
    """要换成的采样率；不用换回 None。"""
    if rate > 48000:
        return 48000
    if rate in AAC_RATES:
        return None
    return next((r for r in AAC_RATES if r >= rate), 48000)


def pan_for(ch: int, gain: float = 1.0) -> str | None:
    if ch == 4:                                                     # 前左 前右 后左 后右
        g, r = round(gain, 4), round(0.7071 * gain, 4)
        return f'pan=stereo|c0={g}*c0+{r}*c2|c1={g}*c1+{r}*c3'
    return 'aformat=channel_layouts=stereo' if ch > 2 else None


def decide(f: Path, info: dict | None) -> dict:
    """{act: convert（要转）、keep（不用转）、skip（不管）, why: 给人看的原因, rate, pan}。"""
    what = kind(f)
    if what not in ('audio', 'video'):
        return {'act': 'skip', 'why': '不是音频（体检会报）'}
    if not info or info['dur'] <= 0:
        return {'act': 'skip', 'why': '视频里没有声音' if what == 'video' else '读不出声音，可能坏了'}
    suffix, kbps = f.suffix.lower(), info['kbps']                 # 码率是声音本身的（MP3 里的封面不算）
    if info['codec'] in KEEP_CODEC.get(suffix, ()) and (suffix == '.m4a' or kbps <= KEEP_MAX_KBPS):
        return {'act': 'keep', 'why': f'已经是 {kbps}kbps 的 {info["codec"].upper()}'}
    why = '视频：取出声音' if what == 'video' else f'{info["codec"]} {kbps}kbps'
    return {'act': 'convert', 'why': why, 'rate': out_rate(info['rate']), 'pan': pan_for(info['ch']), 'ch': info['ch']}


def last_number(pattern: str, text: str) -> float | None:
    found = re.findall(pattern, text, re.M)
    return float(found[-1]) if found and found[-1] != '-inf' else None


def measure(f: Path, pre: str | None = None) -> dict:
    """完整解码一遍：时长（秒）、整体响度（LUFS）、峰值（dBFS）、解码报错。"""
    chain = ','.join(x for x in (pre, 'ebur128=peak=sample') if x)
    r = subprocess.run(['ffmpeg', '-nostdin', '-hide_banner', '-loglevel', 'level+info', '-i', str(f), '-map', '0:a:0',
                        '-af', chain, '-f', 'null', '-'], capture_output=True, text=True, errors='replace')
    times = re.findall(r'time=(\d+):(\d+):(\d+(?:\.\d+)?)', r.stderr)
    errors = [ln for ln in r.stderr.splitlines() if ln.startswith(('[error]', '[fatal]'))][:3]
    return {'dur': int(times[-1][0]) * 3600 + int(times[-1][1]) * 60 + float(times[-1][2]) if times else None,
            'lufs': last_number(r'^\[info\]\s+I:\s+(-?[\d.]+|-inf) LUFS', r.stderr),
            'peak': last_number(r'^\[info\]\s+Peak:\s+(-?[\d.]+|-inf) dBFS', r.stderr),
            'errors': errors or ([] if r.returncode == 0 else ['解码失败'])}


def plan_one(f: Path, probe=probe, measure=measure) -> dict:
    d = decide(f, probe(f) if kind(f) in ('audio', 'video') else None)
    if d['act'] == 'convert' and d['ch'] == 4:                      # 合成后太响的整体压低
        peak = measure(f, d['pan'])['peak']
        if peak is not None and peak > PEAK_LIMIT:
            d['pan'] = pan_for(4, 10 ** ((PEAK_LIMIT - peak) / 20))
    return d


def encode(src: Path, d: dict, quality: str, out: Path) -> bool:
    cmd = ['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', str(src), '-map', '0:a:0', '-map_metadata', '0', '-map_chapters', '-1']
    cmd += ['-af', d['pan']] if d['pan'] else []
    cmd += ['-ar', str(d['rate'])] if d['rate'] else []
    cmd += ['-c:a', 'aac_at', '-q:a', quality, '-movflags', '+faststart', '-f', 'ipod', str(out)]
    return subprocess.run(cmd, capture_output=True).returncode == 0 and out.is_file()


def close(a: dict, b: dict, limits: tuple[float, float]) -> bool:
    """两次测量算不算一样：都有声音比整体响度，几乎没声音比峰值。"""
    lufs_limit, peak_limit = limits
    if a['lufs'] is not None and b['lufs'] is not None and min(a['lufs'], b['lufs']) > SILENT:
        return abs(a['lufs'] - b['lufs']) <= lufs_limit
    return a['peak'] is None or b['peak'] is None or abs(a['peak'] - b['peak']) <= peak_limit


def target_for(f: Path) -> Path:
    """转出来叫什么：同名换成 .m4a；旁边已经有同名的 .m4a，就在名字后面加原来的格式，如「嗖（wav）.m4a」。"""
    out = f.with_suffix('.m4a')
    return out if not out.exists() else f.with_name(f'{f.stem}（{f.suffix[1:].lower()}）.m4a')


def convert_one(f: Path, d: dict, encode=encode, measure=measure, trash=move_to_trash) -> dict:
    """转一个：回 {result: converted（转好了）或 kept（留原文件）, …}。"""
    before = measure(f, d['pan'])
    if before['dur'] is None:
        return {'result': 'kept', 'why': '原文件解不出来'}
    target = target_for(f)
    tmp = target.with_name(f'.{target.name}.converting')
    try:
        for q in QUALITIES:
            if not encode(f, d, q, tmp):
                continue
            after = measure(tmp)
            if after['errors'] or after['dur'] is None or abs(after['dur'] - before['dur']) > MAX_DRIFT:
                continue
            if close(before, after, CLOSE) or (q == QUALITIES[-1] and close(before, after, LOOSE)):
                st = f.stat()
                os.utime(tmp, (st.st_atime, st.st_mtime))           # 保留原来的修改时间
                os.replace(tmp, target)
                trash(f)
                return {'result': 'converted', 'to': target.name, 'q': q}
        return {'result': 'kept', 'why': '最高档转出来还是和原来差得多（发闷或解不出），留原文件'}
    finally:
        tmp.unlink(missing_ok=True)


def main(argv: list[str]) -> int:
    args = [a for a in argv[1:] if a != '--do']
    if len(args) != 1:
        print(__doc__)
        return 2
    inbox = Path(args[0]).expanduser() / INBOX
    files = [inbox / rel for rel in walk(inbox)] if inbox.is_dir() else []
    with ThreadPoolExecutor(WORKERS) as pool:
        plans = list(pool.map(plan_one, files))
    for f, d in zip(files, plans):
        print(f'{SAY[d["act"]]}  {f.relative_to(inbox)}：{d["why"]}')
    todo = [(f, d) for f, d in zip(files, plans) if d['act'] == 'convert']
    print(f'「{INBOX}」里 {len(files)} 个：要转 {len(todo)} 个')
    if '--do' not in argv or not todo:
        return 0
    with ThreadPoolExecutor(WORKERS) as pool:
        results = list(pool.map(lambda fd: convert_one(*fd), todo))
    kept = [(f, r) for (f, _), r in zip(todo, results) if r['result'] == 'kept']
    print(f'转好 {len(todo) - len(kept)} 个，原文件进了废纸篓；留原文件 {len(kept)} 个')
    for f, r in kept:
        print(f'  留着  {f.relative_to(inbox)}：{r["why"]}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
