#!/usr/bin/env python3
"""由 DESIGN.md 生成网页用的令牌文件（默认 web/tokens.css）。

用法：
  python3 scripts/design/build_tokens.py           生成，覆盖令牌文件
  python3 scripts/design/build_tokens.py --check   只比对：令牌文件和 DESIGN.md 对不上就报错退出（检查入口用）
  --design <文件>、--out <文件> 换读写的位置（样张、测试用）

读什么：DESIGN.md 开头两行 --- 之间的令牌（colors、typography、spacing、rounded、components），
以及正文「Elevation & Depth」「Motion」两节表格里的阴影和动效（规范里没有这两类令牌，按规范写在正文）。
生成什么：:root 里的 CSS 变量。颜色 --color-*，字 --font-*（font 简写）和 --letter-spacing-*，间距和尺寸 --spacing-*，
圆角 --rounded-*，阴影 --shadow-*，动效 --motion-*；每个零件的每一项一个变量，如 --list-item-playing-color。
为什么不用官方工具导出：@google/design.md 0.4 导出的 CSS 只有颜色、间距、圆角；dtcg 格式会丢行高的单位，也不带零件和动效。
看不懂的写法一律报错，不悄悄跳过：令牌文件里少一个变量，界面会静默地变样。
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
HEADER = '/* 由 DESIGN.md 生成，不要手改。改样子先改 DESIGN.md，再运行 python3 scripts/design/build_tokens.py */'
GROUPS = {'colors': 'color', 'spacing': 'spacing', 'rounded': 'rounded'}  # 令牌类 → 变量名前缀（typography 另算）
TOP_KEYS = {'version', 'name', 'description', 'colors', 'typography', 'spacing', 'rounded', 'components'}
TYPE_KEYS = {'fontFamily', 'fontSize', 'fontWeight', 'lineHeight', 'letterSpacing'}
PROPS = {  # 零件属性 → 变量名的后半截
    'backgroundColor': 'background', 'textColor': 'color', 'rounded': 'rounded',
    'padding': 'padding', 'size': 'size', 'height': 'height', 'width': 'width',
}
TABLES = {'Elevation & Depth': 'shadow-', 'Motion': 'motion-'}  # 正文里的表 → 令牌名必须以它开头
REF = re.compile(r'^\{(colors|typography|spacing|rounded)\.([a-z0-9-]+)\}$')
DIMENSION = re.compile(r'^-?\d+(\.\d+)?(px|em|rem)$')
COLOR = re.compile(r'^(#[0-9a-fA-F]{6}|rgba\(\d{1,3}, \d{1,3}, \d{1,3}, (0|1|0?\.\d+)\))$')


class DesignError(Exception):
    """DESIGN.md 里有生成器看不懂或对不上的地方。"""


def split_front_matter(text: str) -> tuple[str, str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != '---':
        raise DesignError('DESIGN.md 第一行必须是 ---（令牌区的开头）')
    for i, line in enumerate(lines[1:], start=1):
        if line.strip() == '---':
            return '\n'.join(lines[1:i]), '\n'.join(lines[i + 1:])
    raise DesignError('找不到令牌区结尾的 ---')


def _scalar(raw: str, where: str) -> str:
    raw = raw.strip()
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in '"\'':
        return raw[1:-1]
    if raw[:1] in '[{&*|>':
        raise DesignError(f'{where}：只认普通的值和带引号的字符串，不认 {raw[:1]} 开头的写法')
    return raw


def parse_yaml(block: str) -> dict:
    """只认令牌区用到的那点 YAML：两格缩进的「键: 值」和「键:」（下面跟一层）。"""
    root: dict = {}
    stack: list[tuple[int, dict]] = [(-1, root)]
    for n, line in enumerate(block.splitlines(), start=2):
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        indent = len(line) - len(line.lstrip(' '))
        if indent % 2 or '\t' in line[:indent + 1]:
            raise DesignError(f'令牌区第 {n} 行：缩进要用两个空格一级')
        key, sep, rest = line.strip().partition(':')
        if not sep or not key:
            raise DesignError(f'令牌区第 {n} 行：要写成「名字: 值」')
        while stack[-1][0] >= indent:
            stack.pop()
        parent = stack[-1][1]
        if key in parent:
            raise DesignError(f'令牌区第 {n} 行：{key} 写了两遍')
        if rest.strip():
            parent[key] = _scalar(rest, f'令牌区第 {n} 行')
        else:
            parent[key] = {}
            stack.append((indent, parent[key]))
    return root


def parse_tables(body: str) -> dict[str, dict[str, str]]:
    """正文里「## 节名」下面的表格：第一列 `令牌名`，第二列 `值`。"""
    found: dict[str, dict[str, str]] = {}
    section = None
    for line in body.splitlines():
        if line.startswith('## '):
            section = line[3:].strip()
            continue
        if section not in TABLES or not line.startswith('|'):
            continue
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if len(cells) < 2 or not cells[0].startswith('`'):
            continue  # 表头和分隔行
        name, value = cells[0].strip('`'), cells[1].strip('`')
        if not name.startswith(TABLES[section]):
            raise DesignError(f'「{section}」表里的 {name}：名字要以 {TABLES[section]} 开头')
        found.setdefault(section, {})[name] = value
    for section in TABLES:
        if section not in found:
            raise DesignError(f'正文里找不到「## {section}」一节的令牌表')
    return found


def _check_name(name: str, where: str) -> None:
    if not re.fullmatch(r'[a-z0-9]+(-[a-z0-9]+)*', name):
        raise DesignError(f'{where}：名字 {name} 只能用小写字母、数字和连字符')


def _typography_var(name: str, spec: dict) -> list[tuple[str, str]]:
    where = f'typography.{name}'
    if not isinstance(spec, dict):
        raise DesignError(f'{where}：要写成 fontFamily、fontSize 这些项')
    unknown = set(spec) - TYPE_KEYS
    missing = {'fontFamily', 'fontSize', 'fontWeight', 'lineHeight'} - set(spec)
    if unknown or missing:
        raise DesignError(f'{where}：' + '；'.join(filter(None, [
            unknown and f'不认识 {"、".join(sorted(unknown))}', missing and f'缺 {"、".join(sorted(missing))}'])))
    for key in ('fontSize', 'lineHeight') + (('letterSpacing',) if 'letterSpacing' in spec else ()):
        if not DIMENSION.match(spec[key]):
            raise DesignError(f'{where}.{key}：{spec[key]} 要带单位（px、em、rem）')
    font = f'{spec["fontWeight"]} {spec["fontSize"]}/{spec["lineHeight"]} {spec["fontFamily"]}'
    return [(f'font-{name}', font), (f'letter-spacing-{name}', spec.get('letterSpacing', 'normal'))]


def _resolve(value: str, where: str, tokens: dict) -> list[tuple[str, str]]:
    """零件属性的值 → [(变量名后缀, CSS 值)]；字样一项会变成 font 和 letter-spacing 两个变量。"""
    m = REF.match(value)
    if not m:
        if DIMENSION.match(value):
            return [('', value)]
        raise DesignError(f'{where}：{value} 既不是 {{colors.名字}} 这样的引用，也不是带单位的尺寸')
    group, name = m.groups()
    if name not in tokens.get(group, {}):
        raise DesignError(f'{where}：引用的 {group}.{name} 不存在')
    if group == 'typography':
        return [('font', f'var(--font-{name})'), ('letter-spacing', f'var(--letter-spacing-{name})')]
    return [('', f'var(--{GROUPS[group]}-{name})')]


def build_variables(design_text: str) -> list[tuple[str, list[tuple[str, str]]]]:
    """DESIGN.md 全文 → [(分组说明, [(变量名, 值)])]。"""
    front, body = split_front_matter(design_text)
    tokens = parse_yaml(front)
    unknown = set(tokens) - TOP_KEYS
    if unknown:
        raise DesignError(f'令牌区有生成器不认识的类：{"、".join(sorted(unknown))}')
    out = []
    colors = []
    for name, value in tokens.get('colors', {}).items():
        _check_name(name, 'colors')
        if not COLOR.match(value):
            raise DesignError(f'colors.{name}：{value} 要写成 #RRGGBB 或 rgba(r, g, b, a)')
        colors.append((f'color-{name}', value))
    out.append(('颜色', colors))
    typo = []
    for name, spec in tokens.get('typography', {}).items():
        _check_name(name, 'typography')
        typo += _typography_var(name, spec)
    out.append(('字：font 简写（字重 字号/行高 字体）和字距', typo))
    for group, title in (('spacing', '间距和尺寸'), ('rounded', '圆角')):
        items = []
        for name, value in tokens.get(group, {}).items():
            _check_name(name, group)
            if not DIMENSION.match(value):
                raise DesignError(f'{group}.{name}：{value} 要带单位（px、em、rem）')
            items.append((f'{GROUPS[group]}-{name}', value))
        out.append((title, items))
    tables = parse_tables(body)
    out.append(('阴影（正文 Elevation & Depth）', list(tables['Elevation & Depth'].items())))
    out.append(('动效（正文 Motion）', list(tables['Motion'].items())))
    parts = []
    for comp, props in tokens.get('components', {}).items():
        _check_name(comp, 'components')
        if not isinstance(props, dict):
            raise DesignError(f'components.{comp}：要写成 backgroundColor、textColor 这些项')
        for prop, value in props.items():
            where = f'components.{comp}.{prop}'
            if prop == 'typography':
                if not REF.match(value) or not value.startswith('{typography.'):
                    raise DesignError(f'{where}：要写成 {{typography.名字}}')
            elif prop not in PROPS:
                raise DesignError(f'{where}：不认识这一项，只认 typography、{"、".join(PROPS)}')
            for suffix, css in _resolve(value, where, tokens):
                parts.append((f'{comp}-{suffix or PROPS[prop]}', css))
    out.append(('零件：每个零件的每一项（名字是「零件名-项」）', parts))
    seen: dict[str, str] = {}
    for _, items in out:
        for name, _ in items:
            if name in seen:
                raise DesignError(f'生成的变量 --{name} 重名了，改一下其中一个令牌或零件的名字')
            seen[name] = name
    return out


def render(groups) -> str:
    lines = [HEADER, ':root {']
    for i, (title, items) in enumerate(groups):
        if i:
            lines.append('')
        lines.append(f'  /* {title} */')
        lines += [f'  --{name}: {value};' for name, value in items]
    lines.append('}')
    return '\n'.join(lines) + '\n'


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='由 DESIGN.md 生成网页令牌文件')
    ap.add_argument('--design', type=Path, default=ROOT / 'DESIGN.md')
    ap.add_argument('--out', type=Path, default=ROOT / 'web' / 'tokens.css')
    ap.add_argument('--check', action='store_true', help='只比对，不写文件')
    args = ap.parse_args(argv)
    try:
        css = render(build_variables(args.design.read_text(encoding='utf-8')))
    except DesignError as e:
        print(f'DESIGN.md 有问题：{e}', file=sys.stderr)
        return 1
    if args.check:
        current = args.out.read_text(encoding='utf-8') if args.out.exists() else ''
        if current != css:
            print(f'{args.out.name} 和 DESIGN.md 对不上：改了 DESIGN.md 之后要运行 python3 scripts/design/build_tokens.py 重新生成；'
                  '令牌文件不要手改', file=sys.stderr)
            return 1
        print(f'{args.out.name} 和 DESIGN.md 一致')
        return 0
    args.out.write_text(css, encoding='utf-8')
    out = args.out.resolve()
    print(f'已生成 {out.relative_to(ROOT) if ROOT in out.parents else out}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
