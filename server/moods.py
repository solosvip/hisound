"""情绪（规格-01，工单-008）：维护者自己起名的分类，比如「温柔」「悬疑」；一首可以归进好几个情绪。

只记在 hiSound 自己的运行记录里（data/moods.json），不写进曲库。文件长这样：
  {"next": 4, "nextColor": 4,
   "moods": [{"id": "m1", "name": "治愈", "color": 1}, …],     新建的顺序
   "songs": {"<歌的编号>": ["m1", "m3"], …}}                     每首归在哪几个情绪里（没归的不记）
颜色按新建的顺序在设计规范的 6 种情绪色里轮着用（1～6），存下来，改名不换色、删掉别的也不变。
"""
import json
import os
import threading
from pathlib import Path

COLORS = 6
NAME_MAX = 8                                                       # 左边栏放得下的长度（整页原型的输入框也是 8）


class MoodError(ValueError):
    """动作做不成：消息是给人看的一句话，页面直接显示。"""


class MoodBook:
    def __init__(self, path: Path):
        self.path = path
        self._lock = threading.Lock()

    # ---------- 读写文件 ----------
    def _load(self):
        try:
            d = json.loads(self.path.read_text(encoding='utf-8'))
            moods = [m for m in d.get('moods') or [] if isinstance(m, dict) and {'id', 'name', 'color'} <= m.keys()]
            ids = {m['id'] for m in moods}
            songs = {str(k): [m for m in v if m in ids] for k, v in dict(d.get('songs') or {}).items() if isinstance(v, list)}
            return {'next': int(d.get('next') or 1), 'nextColor': int(d.get('nextColor') or 1), 'moods': moods,
                    'songs': {k: v for k, v in songs.items() if v}}
        except (OSError, ValueError, TypeError, AttributeError):
            return {'next': 1, 'nextColor': 1, 'moods': [], 'songs': {}}

    def _save(self, d):
        self.path.parent.mkdir(parents=True, exist_ok=True)          # 全新安装时 data/ 还不存在
        tmp = self.path.with_suffix('.tmp')
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding='utf-8')
        os.replace(tmp, self.path)                                    # 原子替换，写到一半断电也不会留下半个文件

    @staticmethod
    def _public(d):
        return {'moods': d['moods'], 'songs': d['songs'], 'nextColor': (d['nextColor'] - 1) % COLORS + 1}

    # ---------- 对外 ----------
    def snapshot(self):
        """{'moods': [{id, name, color}], 'songs': {歌的编号: [情绪编号]}, 'nextColor': 下一个新建的情绪用第几种颜色}"""
        with self._lock:
            return self._public(self._load())

    def create(self, name):
        with self._lock:
            d = self._load()
            name = self._check_name(d, name)
            mood = {'id': f"m{d['next']}", 'name': name, 'color': (d['nextColor'] - 1) % COLORS + 1}
            d['next'] += 1
            d['nextColor'] = d['nextColor'] % COLORS + 1
            d['moods'].append(mood)
            self._save(d)
            return mood, self._public(d)

    def rename(self, mood_id, name):
        with self._lock:
            d = self._load()
            mood = self._find(d, mood_id)
            mood['name'] = self._check_name(d, name, but=mood_id)
            self._save(d)
            return self._public(d)

    def remove(self, mood_id):
        """删掉这个情绪：歌不动，只是不再归在它里面。"""
        with self._lock:
            d = self._load()
            self._find(d, mood_id)
            d['moods'] = [m for m in d['moods'] if m['id'] != mood_id]
            d['songs'] = {k: [m for m in v if m != mood_id] for k, v in d['songs'].items()}
            d['songs'] = {k: v for k, v in d['songs'].items() if v}
            self._save(d)
            return self._public(d)

    def put(self, mood_id, song_ids, on=True):
        """把这些歌放进（on）或拿出这个情绪。"""
        with self._lock:
            d = self._load()
            self._find(d, mood_id)
            for sid in song_ids:
                have = d['songs'].get(sid, [])
                if on and mood_id not in have:
                    d['songs'][sid] = have + [mood_id]
                elif not on and mood_id in have:
                    have = [m for m in have if m != mood_id]
                    if have:
                        d['songs'][sid] = have
                    else:
                        d['songs'].pop(sid)
            self._save(d)
            return self._public(d)

    def forget(self, song_ids):
        """这些歌删掉了：从所有情绪里拿掉。"""
        with self._lock:
            d = self._load()
            if any(sid in d['songs'] for sid in song_ids):
                for sid in song_ids:
                    d['songs'].pop(sid, None)
                self._save(d)

    # ---------- 核对 ----------
    @staticmethod
    def _find(d, mood_id):
        for m in d['moods']:
            if m['id'] == mood_id:
                return m
        raise MoodError('这个情绪已经不在了，刷新页面再试')

    @staticmethod
    def _check_name(d, name, but=None):
        name = ' '.join(str(name or '').split())                      # 去掉首尾空白，中间连着的空白并成一个
        if not name:
            raise MoodError('情绪的名字不能是空的')
        if len(name) > NAME_MAX:
            raise MoodError(f'情绪的名字最多 {NAME_MAX} 个字')
        if any(m['name'].casefold() == name.casefold() and m['id'] != but for m in d['moods']):
            raise MoodError(f'已经有叫「{name}」的情绪了')
        return name


def handle(book: MoodBook, body: dict, known: dict):
    """页面发来的情绪动作。body：{action: create|rename|remove|put|take, mood, name, ids}。
    返回 (状态码, 回给页面的内容)；做成了一律带上全部情绪和每首的归属，页面拿它整个换掉自己的。"""
    action = body.get('action')
    try:
        if action == 'create':
            mood, snap = book.create(body.get('name'))
            return 200, {'ok': True, 'mood': mood, **snap}
        if action == 'rename':
            return 200, {'ok': True, **book.rename(str(body.get('mood')), body.get('name'))}
        if action == 'remove':
            return 200, {'ok': True, **book.remove(str(body.get('mood')))}
        if action in ('put', 'take'):
            raw = body.get('ids') if isinstance(body.get('ids'), list) else []
            ids = [str(i) for i in raw[:1000] if str(i) in known]
            if not ids:
                return 404, {'ok': False, 'error': '曲库里没有这首歌'}
            return 200, {'ok': True, **book.put(str(body.get('mood')), ids, on=action == 'put')}
    except MoodError as e:
        return 409, {'ok': False, 'error': str(e)}
    return 400, {'ok': False, 'error': '不认识的情绪动作'}
