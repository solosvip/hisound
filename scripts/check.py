#!/usr/bin/env python3
"""检查入口：一条命令跑全部检查。GitHub 上每个 PR 和每次推 main 自动跑（.github/workflows/check.yml）。

用法：python3 scripts/check.py [--base <git 提交号>]
  --base  对比的基准提交（PR 的目标分支）。给了：行数按「改前 → 改后」比（超过 500 行的只许变短），
          行宽只查这次加进来的行；没给：只查行数硬线（任何源码文件不超过 900 行），行宽跳过。
检查项：① 文件行数 ② 行宽 ③ 文档登记 ④ 规则文件 ⑤ 锁约定自洽 ⑥ 本项目自己的检查（含页面测试）⑦ 自动测试（tests/ 下的 unittest）
规则的数字和文档地图在 scripts/guard/guard.json；规则本身在 scripts/guard/ 下各个文件里，这里只负责跑和报。
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True  # 不在仓库里留 __pycache__
sys.path.insert(0, str(ROOT / 'scripts' / 'guard'))

import doc_rules  # noqa: E402
import file_lines  # noqa: E402
import github_lock  # noqa: E402
import guard_config  # noqa: E402
import line_width  # noqa: E402
from guard_git import list_files  # noqa: E402

# ── 本项目自己的检查命令加在这里 ──
# 每条是（显示的名字, 命令）；命令在项目根目录执行，退出码不是 0 就算没通过。
# 非 Python 项目在这里加自己的测试和类型检查，例如：
#   ('前端测试', ['npm', 'test']),
#   ('类型检查', ['npx', 'tsc', '--noEmit']),
#   ('Swift 测试', ['swift', 'test']),
PROJECT_CHECKS = [
    # 设计规范（DESIGN.md）：令牌文件是不是由它生成的最新版；样式里有没有写死的颜色和尺寸；官方工具查格式和对比度（版本钉死）
    ('令牌文件和 DESIGN.md 一致', [sys.executable, 'scripts/design/build_tokens.py', '--check']),
    ('样式里没有写死的颜色和尺寸', [sys.executable, 'scripts/design/check_style.py']),
    ('DESIGN.md 格式和对比度（官方工具）', [sys.executable, 'scripts/design/lint_design.py']),
    # 新页面：列表的算法直接调；整页用无头 Chrome 打开真页面来测（规格-01）。Node 自带的测试工具，不装第三方包
    # 每条测试最多 60 秒；测完有东西没关也强制退出，不让整个检查卡住
    ('页面测试（Node 和无头 Chrome）', ['node', '--test', '--test-reporter=spec', '--test-timeout=60000', '--test-force-exit', 'tests/web/*.test.mjs']),
    # Mac App（规格-05）：App、画图标的小程序都能编译；不碰窗口的那部分（找 Python、挑端口、读令牌、读原文件路径）有测试
    ('Mac App 能编译', ['swift', 'build', '--package-path', 'app']),
    ('Mac App 的测试（Swift）', ['swift', 'test', '--package-path', 'app']),
]

SHOWN = 20          # 每项最多列出多少条问题，免得刷屏
COMMAND_SECONDS = 600  # 本项目的检查命令最多跑多久；卡住了就停下，把已经输出的东西列出来
OUTPUT_TAIL = 60    # 命令失败时，保留最后多少行输出（要看得到是哪条测试、为什么）


def check_lines(config, base):
    errors, notes = [], []
    if not base:
        for change in file_lines.files_over_limit(ROOT, config):
            errors.append(f'{change.path}：{change.after} 行，超过 {config.line_limit} 行的硬底线，必须按职责拆开')
        notes.append(f'没给 --base：只查了行数硬线；「超过 {config.shrink_only_from} 行只许变短」要和基准比，CI 里会查')
        return errors, notes
    changes = file_lines.collect_changes(ROOT, base=base, config=config)
    exempt = file_lines.exempt_paths(ROOT, base)
    for violation in file_lines.find_violations(changes, config):
        line = f'{file_lines.describe_change(violation.change)}　← {violation.reason}'
        if violation.change.path in exempt:
            notes.append(f'例外（提交说明里写明用户已同意：{exempt[violation.change.path]}）：{line}')
        else:
            errors.append(line)
    for change in file_lines.new_files_over_soft_line(changes, config):
        notes.append(f'{file_lines.describe_change(change)}：新文件超过 {config.shrink_only_from} 行，'
                     '先判断它是否只管一件事，不是就拆，并在提交报告里说明理由')
    if errors:
        errors.append(file_lines.rule_text(config))
    return errors, notes


def check_width(config, base):
    if not base:
        return [], ['没给 --base：行宽只查改动的行，没有基准可比，跳过']
    wide = line_width.find_wide_lines(ROOT, base=base, config=config)
    errors = [line_width.describe_wide_line(entry) for entry in wide[:SHOWN]]
    if len(wide) > SHOWN:
        errors.append(f'……还有 {len(wide) - SHOWN} 行')
    if errors:
        errors.append(line_width.rule_text(config))
    return errors, []


def check_docs(config, files):
    return doc_rules.unregistered_docs(files, config), []


def check_rule_files():
    paths = list_files(ROOT, include_ignored=True)
    return doc_rules.rule_file_problems(paths, lambda path: (ROOT / path).stat().st_size), []


def check_lock_contract():
    config = github_lock.load_config()
    workflow = github_lock.WORKFLOW_PATH
    text = workflow.read_text(encoding='utf-8') if workflow.is_file() else None
    errors = github_lock.contract_problems(config, text)
    return errors, github_lock.contract_notes(config)


def run_command(name, command):
    try:
        result = subprocess.run(command, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=COMMAND_SECONDS)
    except OSError as error:
        return [f'{name}：命令没法运行（{error}）'], []
    except subprocess.TimeoutExpired as stuck:
        lines = (stuck.output or b'').decode('utf-8', 'replace').strip().splitlines()[-OUTPUT_TAIL:]
        return [f'{name} 跑了 {COMMAND_SECONDS} 秒还没完，停下了。卡住前的输出：\n        ' + '\n        '.join(lines)], []
    lines = result.stdout.decode('utf-8', 'replace').strip().splitlines()
    if result.returncode == 0:
        # node --test 最后几行是「ℹ tests 23」「ℹ pass 23」「ℹ skipped 0」：通过时也列出来，看得出测试真的跑了、没有整批跳过
        counts = [line[2:] for line in lines if re.match(r'ℹ (tests|pass|skipped|todo) \d+$', line)]
        # swift test 每一组测完说一句「Executed 17 tests, with 0 failures …」，最后一句是全部的：同样列出来
        counts += [m.group(0) for line in lines if (m := re.search(r'Executed \d+ tests?, with \d+ failures?', line))][-1:]
        return [], [f'{name}：' + '，'.join(counts)] if counts else []
    return [f'{name} 没通过（退出码 {result.returncode}）：\n        ' + '\n        '.join(lines[-OUTPUT_TAIL:])], []


def check_project_commands():
    errors, notes = [], []
    for name, command in PROJECT_CHECKS:
        found, said = run_command(name, command)
        errors += found
        notes += said
    if not PROJECT_CHECKS:
        notes.append('没有（tests/ 下的 unittest 在「测试」一项里跑；有别的测试命令再加进 scripts/check.py 的 PROJECT_CHECKS）')
    return errors, notes


def check_tests():
    if not (ROOT / 'tests').is_dir():
        return [], ['没有 tests 目录']
    command = [sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-t', '.']
    result = subprocess.run(command, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    lines = result.stdout.decode('utf-8', 'replace').strip().splitlines()
    ran = next((line for line in reversed(lines) if line.startswith('Ran ')), '')
    if result.returncode == 0:
        return [], [ran] if ran else []
    return ['自动测试没通过：\n        ' + '\n        '.join(lines[-OUTPUT_TAIL:])], []


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='replace')
    parser = argparse.ArgumentParser(description='一条命令跑全部检查')
    parser.add_argument('--base', default='', help='对比的基准提交（PR 的目标分支）')
    args = parser.parse_args()
    os.environ.setdefault('PYTHONDONTWRITEBYTECODE', '1')  # 测试和它们起的子进程也不留 __pycache__
    try:
        config = guard_config.load()
        base = file_lines.resolve_base(ROOT, args.base)
        files = list_files(ROOT)
    except Exception as error:  # noqa: BLE001
        print(f'✗ 检查没法开始：{error}')
        sys.exit(1)

    steps = [
        ('文件行数', lambda: check_lines(config, base)),
        ('行宽', lambda: check_width(config, base)),
        ('文档登记', lambda: check_docs(config, files)),
        ('规则文件', check_rule_files),
        ('锁约定自洽', check_lock_contract),
        ('本项目自己的检查', check_project_commands),
        ('自动测试', check_tests),
    ]
    failed = False
    for title, step in steps:
        try:
            errors, notes = step()
        except Exception as error:  # noqa: BLE001
            errors, notes = [f'这一项自身出错：{error}'], []
        print(f"{'✗' if errors else '✓'} {title}")
        for note in notes:
            print(f'    提醒：{note}')
        for error in errors[:SHOWN + 2]:
            print(f'    {error}')
        failed = failed or bool(errors)
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
