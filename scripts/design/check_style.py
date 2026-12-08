#!/usr/bin/env python3
"""查样式里有没有写死的颜色和尺寸（AGENTS.md B 段「组件与页面只引用令牌，不写字面量样式值」）。

用法：python3 scripts/design/check_style.py [--tokens web/tokens.css] [文件或目录 ...]
  不给文件：查 web/ 下除令牌文件以外的全部 .css。查出问题退出码 1。
规则（注释不算）：
  ① 颜色：不许写 #RGB、rgb()、hsl() 这些和颜色名，一律 var(--color-…) 或零件变量；transparent、currentColor 可以。
  ② 尺寸：不许写带 px、rem、em 等单位的数，一律用间距、尺寸令牌（可以 calc 组合）。
     例外：1px（细线）；1ch（按数字的位数算宽，比如序号那一列）；box-shadow 里的参数（阴影偏移、模糊）；0 和百分比、vw、vh 这些相对单位不算尺寸。
  ③ 字：font、font-size、font-family、font-weight、line-height、letter-spacing 只能引用变量。
  ④ @container、@media 的条件里写不了变量，只能写数：这个数必须等于某个 --spacing-* 令牌的值，令牌改了这里要跟着改。
另外列出「DESIGN.md 里写了、样式里一次也没用到」的零件变量（只提示，不算错）：多半是零件改了名或删了，DESIGN.md 没跟上。
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
COLOR_NAMES = ('white|black|red|green|blue|gray|grey|orange|yellow|purple|pink|brown|silver|gold|navy|teal|maroon|olive|lime|aqua|'
               'fuchsia|cyan|magenta|beige|ivory|coral|salmon|crimson|indigo|violet|tan|khaki')
COLOR = re.compile(r'#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\(|\b(?:' + COLOR_NAMES + r')\b', re.I)
SIZE = re.compile(r'(?<![\w.-])(-?(?:\d+\.?\d*|\.\d+))(px|rem|em|pt|pc|cm|mm|in|ch|ex)\b')
FONT_PROPS = {'font', 'font-size', 'font-family', 'font-weight', 'line-height', 'letter-spacing'}
COMMENT = re.compile(r'/\*.*?\*/', re.S)


def _blank_comments(text: str) -> str:
    """把注释换成等长的空白，行号不变。"""
    return COMMENT.sub(lambda m: re.sub(r'[^\n]', ' ', m.group()), text)


def variables(tokens_css: str) -> dict[str, str]:
    return {m.group(1): m.group(2).strip() for m in re.finditer(r'--([a-z0-9-]+):\s*([^;]+);', tokens_css)}


def spacing_values(tokens_css: str) -> set[str]:
    return {v for k, v in variables(tokens_css).items() if k.startswith('spacing-')}


def component_vars(tokens_css: str) -> list[str]:
    """令牌文件里「零件」一段、样式应该用上的变量名。不算两种：
    零件同时写了字色时的底色（那是给官方工具算对比度用的「字放在什么底上」，底多半由外面那层画）；
    字距是 normal 的（字样没写字距，用不用都一样）。"""
    part = tokens_css.split('/* 零件', 1)
    if len(part) != 2:
        return []
    names = re.findall(r'--([a-z0-9-]+):', part[1])
    values = variables(tokens_css)
    keep = []
    for n in names:
        if n.endswith('-background') and n[:-len('background')] + 'color' in names:
            continue
        ref = re.fullmatch(r'var\(--([a-z0-9-]+)\)', values.get(n, ''))
        if n.endswith('-letter-spacing') and ref and values.get(ref.group(1)) == 'normal':
            continue
        keep.append(n)
    return keep


def check_css(text: str, allowed_query_px: set[str]) -> list[tuple[int, str]]:
    """一份样式 → [(行号, 问题)]。"""
    clean = _blank_comments(text)
    problems = []
    start = 0
    for m in re.finditer(r'[{};]', clean):
        seg = clean[start:m.start()]
        line = clean.count('\n', 0, start + len(seg) - len(seg.lstrip())) + 1
        start = m.end()
        body = seg.strip()
        if not body:
            continue
        if m.group() == '{':
            if body.startswith(('@container', '@media')):
                for num, unit in SIZE.findall(body):
                    if f'{num}{unit}' not in allowed_query_px:
                        problems.append((line, f'条件里的 {num}{unit} 不等于任何 --spacing-* 令牌的值'))
            continue
        prop, sep, value = body.partition(':')
        if not sep:
            continue  # 自定义变量（--名字: 值）也照查：零件里不许拿它藏具体值
        prop = prop.strip().lower()
        for c in COLOR.finditer(value):
            problems.append((line, f'{prop} 里写死了颜色 {c.group().rstrip("(")}，改用 var(--color-…)'))
        if prop in FONT_PROPS and 'var(' not in value and value.strip() not in ('inherit', 'normal'):
            problems.append((line, f'{prop} 要引用字的令牌（var(--font-…)、var(--letter-spacing-…)）'))
        if prop == 'box-shadow':
            continue
        for num, unit in SIZE.findall(value):
            if not ((unit == 'px' and abs(float(num)) == 1) or (unit == 'ch' and float(num) == 1)):
                problems.append((line, f'{prop} 里写死了尺寸 {num}{unit}，改用 var(--spacing-…) 等令牌'))
    return problems


def _shown(path: Path) -> Path:
    """报告里的路径：在项目里的写相对路径。"""
    path = path.resolve()
    return path.relative_to(ROOT) if ROOT in path.parents else path


def css_files(paths: list[Path], tokens: Path) -> list[Path]:
    found = []
    for p in paths:
        found += sorted(p.rglob('*.css')) if p.is_dir() else [p]
    return [f for f in found if f.resolve() != tokens.resolve()]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='查样式里写死的颜色和尺寸')
    ap.add_argument('--tokens', type=Path, default=ROOT / 'web' / 'tokens.css')
    ap.add_argument('paths', nargs='*', type=Path)
    args = ap.parse_args(argv)
    tokens_css = args.tokens.read_text(encoding='utf-8')
    allowed = spacing_values(tokens_css)
    files = css_files(args.paths or [ROOT / 'web'], args.tokens)
    bad = 0
    used = ''
    for f in files:
        text = f.read_text(encoding='utf-8')
        used += text
        for line, msg in check_css(text, allowed):
            print(f'{_shown(f)}:{line}：{msg}')
            bad += 1
    unused = [v for v in component_vars(tokens_css) if f'var(--{v})' not in used]
    if unused:
        print(f'提示：DESIGN.md 里写了、样式里没用到的零件变量 {len(unused)} 个：' + '、'.join(unused))
    if bad:
        print(f'共 {bad} 处写死的样式值。颜色、尺寸、字都要引用令牌；令牌里没有的，先加进 DESIGN.md 再生成', file=sys.stderr)
        return 1
    print(f'查了 {len(files)} 个样式文件，没有写死的颜色和尺寸')
    return 0


if __name__ == '__main__':
    sys.exit(main())
