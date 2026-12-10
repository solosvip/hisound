"""音效库规范（规格-06）：分类表和起名规则。服务按分类表排分类，整理脚本（scripts/sfx/）按起名规则检查。

  TAXONOMY            {大类: [小类, …]}，顺序就是 hiSound 里显示的顺序
  INBOX               新音效先放的文件夹（直接在音效库下面）
  in_taxonomy(大类, 小类)
  category_rank(大类, 小类)   排序用：表里的按表的顺序，不在表里的排在后面（再按名字），待整理最后
  name_problems(名字, 大类)   名字哪里不合规则，回一串说明；合规则回 []
"""
from __future__ import annotations

import re
import unicodedata

TAXONOMY: dict[str, list[str]] = {
    '转场': ['快速嗖', '厚重嗖', '低沉嗖', '气流风声', '上升', '故障', '耳鸣光效'],
    '打击': ['金属撞击', '金属摩擦', '打斗', '钹和鼓'],
    '综艺': ['笑声', '网络用语', '提示音', '口播点缀', '片头片尾'],
    '氛围': ['悬疑低沉', '惊悚', '紧张心跳', '希望起势', '平静叙述', '唯美温馨', '时间回忆', '运动热血'],
    '环境': ['城市街道', '室内场所', '人群欢呼', '山林原野', '水', '雨雷风', '火', '夜晚节日'],
    '拟声': ['脚步', '吃喝厨房', '开关门', '手机相机', '电脑办公', '家居物件', '工具', '机械齿轮', '枪械', '人声'],
    '交通': ['汽车', '火车地铁', '飞机', '船'],
    '动物': ['鸟', '猫狗', '家禽家畜', '虫和蛙', '其他动物'],
    '配乐': ['紧张追逐', '动作', '惊吓恐怖', '悬疑', '史诗', '情感', '轻柔叙事', '欢快', '搞怪', '吉他', '其他'],
}
INBOX = '待整理'
MUSIC = '配乐'
MAX_LEN, MAX_LEN_MUSIC = 20, 32                                     # 名字最多几个字（一个汉字、字母、空格都算一个）

BAD_CHARS = set('/\\:*?"<>|、，,()（）[]【】{}_')
BAD_WORDS = re.compile(r'fcp|taobao|mpgzs|www\.|\.com|b00m|3ds\d|更新', re.I)
VERSION_MARK = re.compile(r'(?<![A-Za-z0-9])(v\d+|hi|lo|[24]\.0)(?![A-Za-z0-9\u4e00-\u9fff])', re.I)   # 后面紧跟中文的是型号（V6引擎），不算
VERSION_MARK_MUSIC = re.compile(r'(?<![A-Za-z0-9])v\d+(?![A-Za-z0-9\u4e00-\u9fff])', re.I)
TRAILING_NUMBER = re.compile(r'\s\d{1,3}$')                         # 「笑声 16」：序号由程序加，起名时不加
EXTENSION = re.compile(r'\.(m4a|mp3|wav|aac|flac|aiff?)$', re.I)
CJK = re.compile(r'[一-鿿]')


def in_taxonomy(big: str, small: str) -> bool:
    return small in TAXONOMY.get(big, [])


def category_rank(big: str, small: str | None = None) -> tuple:
    """大类、小类的排序键。表里的按表的顺序；不在表里的排在表里的后面，按名字；待整理永远最后。"""
    if big == INBOX:
        return (2, 0, '', 0, '')
    head = (0, list(TAXONOMY).index(big), '') if big in TAXONOMY else (1, 0, big)
    if small is None:
        return head + (0, '')
    smalls = TAXONOMY.get(big, [])
    return head + ((smalls.index(small), '') if small in smalls else (len(smalls), small))


def name_problems(name: str, big: str) -> list[str]:
    """名字合不合规格-06 的起名规则；回不合的地方（给人看的一句话），合规则回 []。"""
    problems = []
    if not name or not name.strip():
        return ['名字是空的']
    if name != name.strip() or '  ' in name:
        problems.append('前后有空格或连着两个空格')
    if unicodedata.normalize('NFC', name) != name:
        problems.append('有不规范的 Unicode 写法')
    limit = MAX_LEN_MUSIC if big == MUSIC else MAX_LEN
    if len(name) > limit:
        problems.append(f'超过 {limit} 个字')
    bad = sorted({c for c in name if c in BAD_CHARS})
    if bad:
        problems.append('有不能用的字符：' + ' '.join(bad))
    if name.startswith('.'):
        problems.append('开头是点')
    if BAD_WORDS.search(name):
        problems.append('带了店铺、素材包或「更新」这类字样')
    if (VERSION_MARK_MUSIC if big == MUSIC else VERSION_MARK).search(name):      # 配乐曲名里的 Hi、Lo（如 Lo-Fi）是原名，不拦
        problems.append('带了 V1、Hi、Lo、4.0 这类版本或声道记号')
    if big != MUSIC and TRAILING_NUMBER.search(name):                         # 配乐曲名末尾的数是原名（Lucky 13）
        problems.append('末尾带了序号（序号由程序加）')
    if EXTENSION.search(name):
        problems.append('带了扩展名')
    if big != MUSIC and not CJK.search(name):
        problems.append('音效的名字要有中文')
    return problems
