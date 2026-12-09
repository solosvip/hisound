#!/usr/bin/env python3
"""做 hiSound 的 Mac App（规格-05）：编译 app/ 里的 Swift 程序，装成 build/hiSound.app，画上图标，签上本机用的签名。

用法：python3 scripts/app/build_app.py [--install]
  --install  做好以后放进自己的「应用程序」文件夹（~/Applications/hiSound.app，有旧的就换掉），以后从启动台、访达里打开。

App 里不装服务和网页，用的是这个程序文件夹里的（ADR-0001），所以 Info.plist 里记着这个文件夹在哪（HiSoundRoot）：
  - 代码更新（git pull）以后不用重做 App，重开就是新的；只有 app/ 里的 Swift 改了才要重做。
  - 这个文件夹挪了地方要重做一次（App 打开时找不到会说）。
需要 Xcode 或 Command Line Tools（swift、iconutil、codesign 都是它带的）。
"""
from __future__ import annotations

import argparse
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
PACKAGE = ROOT / 'app'
BUILD = ROOT / 'build'                      # 不进仓库（.gitignore）
APP = BUILD / 'hiSound.app'
INSTALLED = Path.home() / 'Applications' / 'hiSound.app'
ICON_STYLE = 'A'                            # 图标款式（app/Sources/make-icon 画的 A 墨、B 纸、C 朱），维护者在问答台选
BUNDLE_ID = 'io.github.hisound.app'


def run(*command: str | Path, quiet: bool = False) -> str:
    result = subprocess.run([str(c) for c in command], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if result.returncode != 0:
        sys.exit(f'没做成：{" ".join(map(str, command))}\n{result.stdout}')
    if not quiet and result.stdout.strip():
        print(result.stdout.strip().splitlines()[-1])
    return result.stdout.strip()


def info_plist() -> dict:
    commit = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, stdout=subprocess.PIPE, text=True).stdout.strip()
    return {
        'CFBundleName': 'hiSound',
        'CFBundleDisplayName': 'hiSound',
        'CFBundleIdentifier': BUNDLE_ID,
        'CFBundleExecutable': 'hiSound',
        'CFBundlePackageType': 'APPL',
        'CFBundleIconFile': 'AppIcon',
        'CFBundleShortVersionString': '开发版',            # 开发期不定版本号（AGENTS.md H 段）
        'CFBundleVersion': commit or '本机',                 # 「关于 hiSound」里看得到是哪一次的代码做的
        'CFBundleDevelopmentRegion': 'zh_CN',
        'LSMinimumSystemVersion': '14.0',
        'LSApplicationCategoryType': 'public.app-category.music',
        'NSHighResolutionCapable': True,
        'NSPrincipalClass': 'NSApplication',
        'NSHumanReadableCopyright': '开源（MIT）',
        'NSAppTransportSecurity': {'NSAllowsLocalNetworking': True},   # 网页从本机小服务（http://127.0.0.1）来
        'HiSoundRoot': str(ROOT),                                       # 服务和网页在哪（见文件开头）
    }


def build() -> None:
    print('编译 Swift 程序（第一次要一两分钟）…')
    run('swift', 'build', '-c', 'release', '--package-path', PACKAGE)
    binaries = Path(run('swift', 'build', '-c', 'release', '--package-path', PACKAGE, '--show-bin-path', quiet=True).splitlines()[-1])
    if APP.exists():
        shutil.rmtree(APP)                                              # 上一次做的 App（本脚本自己的产物）
    (APP / 'Contents' / 'MacOS').mkdir(parents=True)
    (APP / 'Contents' / 'Resources').mkdir()
    shutil.copy2(binaries / 'hiSound', APP / 'Contents' / 'MacOS' / 'hiSound')
    print('画图标…')
    iconset = BUILD / 'AppIcon.iconset'
    if iconset.exists():
        shutil.rmtree(iconset)
    run(binaries / 'make-icon', ICON_STYLE, ROOT / 'web' / 'tokens.css', iconset)
    run('iconutil', '-c', 'icns', iconset, '-o', APP / 'Contents' / 'Resources' / 'AppIcon.icns')
    shutil.rmtree(iconset)
    with open(APP / 'Contents' / 'Info.plist', 'wb') as f:
        plistlib.dump(info_plist(), f)
    print('签名（本机用，不经 Apple 公证）…')
    run('codesign', '--force', '--sign', '-', '--timestamp=none', APP)
    print(f'做好了：{APP.relative_to(ROOT)}')


def install() -> None:
    INSTALLED.parent.mkdir(exist_ok=True)
    if INSTALLED.exists():
        shutil.rmtree(INSTALLED)                                        # 旧的那个（也是本脚本做的）
    shutil.copytree(APP, INSTALLED, symlinks=True)
    run('/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister', '-f', INSTALLED,
        quiet=True)                                                     # 让启动台、访达马上认出新图标
    print('放进了「应用程序」文件夹：~/Applications/hiSound.app')


def main() -> None:
    parser = argparse.ArgumentParser(description='做 hiSound 的 Mac App')
    parser.add_argument('--install', action='store_true', help='做好以后放进 ~/Applications')
    args = parser.parse_args()
    build()
    if args.install:
        install()


if __name__ == '__main__':
    main()
