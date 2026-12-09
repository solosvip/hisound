"""情绪（工单-008）：直接调 MoodBook，不起服务。"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'server'))
from moods import MoodBook, MoodError, handle  # noqa: E402


class MoodBookTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='hisound-moods-'))
        self.file = self.tmp / 'data' / 'moods.json'                 # data/ 还不存在：全新安装
        self.book = MoodBook(self.file)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_new_moods_take_the_six_colors_in_turn(self):
        colors = [self.book.create(f'情绪{i}')[0]['color'] for i in range(8)]
        self.assertEqual(colors, [1, 2, 3, 4, 5, 6, 1, 2])

    def test_color_keeps_turning_after_a_mood_is_removed(self):
        a, _ = self.book.create('治愈')
        self.book.create('热血')
        self.book.remove(a['id'])
        self.assertEqual(self.book.snapshot()['nextColor'], 3, '页面画新建输入框时先用上这个颜色')
        third, snap = self.book.create('悬疑')
        self.assertEqual(third['color'], 3, '删掉一个不回头复用它的颜色：别的情绪颜色不变，新的接着轮')
        self.assertEqual([m['name'] for m in snap['moods']], ['热血', '悬疑'])

    def test_rename_keeps_color_and_songs(self):
        m, _ = self.book.create('治愈')
        self.book.put(m['id'], ['甲'])
        snap = self.book.rename(m['id'], ' 温柔  一点 ')
        self.assertEqual(snap['moods'], [{'id': m['id'], 'name': '温柔 一点', 'color': 1}])
        self.assertEqual(snap['songs'], {'甲': [m['id']]})

    def test_names_must_be_present_short_and_unique(self):
        self.book.create('Calm')
        for bad, why in (('', '不能是空的'), ('   ', '不能是空的'), ('一二三四五六七八九', '最多 8 个字'), ('calm', '已经有叫「calm」的情绪了')):
            with self.subTest(bad=bad), self.assertRaises(MoodError) as e:
                self.book.create(bad)
            self.assertIn(why, str(e.exception))

    def test_renaming_to_its_own_name_is_fine(self):
        m, _ = self.book.create('治愈')
        self.assertEqual(self.book.rename(m['id'], '治愈')['moods'][0]['name'], '治愈')

    def test_put_and_take_songs(self):
        a, _ = self.book.create('治愈')
        b, _ = self.book.create('热血')
        self.book.put(a['id'], ['甲', '乙'])
        self.book.put(b['id'], ['甲'])
        self.book.put(a['id'], ['甲'])                                # 放两次不重复
        self.assertEqual(self.book.snapshot()['songs'], {'甲': [a['id'], b['id']], '乙': [a['id']]})
        snap = self.book.put(a['id'], ['甲', '乙'], on=False)
        self.assertEqual(snap['songs'], {'甲': [b['id']]}, '拿空了的歌不再记')

    def test_removing_a_mood_takes_it_off_every_song(self):
        a, _ = self.book.create('治愈')
        b, _ = self.book.create('热血')
        self.book.put(a['id'], ['甲', '乙'])
        self.book.put(b['id'], ['乙'])
        self.assertEqual(self.book.remove(a['id'])['songs'], {'乙': [b['id']]})

    def test_forget_deleted_songs(self):
        a, _ = self.book.create('治愈')
        self.book.put(a['id'], ['甲', '乙'])
        self.book.forget(['甲', '不在的'])
        self.assertEqual(self.book.snapshot()['songs'], {'乙': [a['id']]})

    def test_unknown_mood_is_refused(self):
        for act in (lambda: self.book.rename('m9', '新名'), lambda: self.book.remove('m9'), lambda: self.book.put('m9', ['甲'])):
            with self.assertRaises(MoodError):
                act()

    def test_survives_restart_and_a_broken_file(self):
        a, _ = self.book.create('治愈')
        self.book.put(a['id'], ['甲'])
        self.assertEqual(MoodBook(self.file).snapshot()['songs'], {'甲': [a['id']]})
        self.file.write_text('{坏的', encoding='utf-8')
        self.assertEqual(MoodBook(self.file).snapshot(), {'moods': [], 'songs': {}, 'nextColor': 1}, '文件坏了当成没有情绪，不让服务出错')

    def test_songs_pointing_at_missing_moods_are_dropped_on_read(self):
        self.file.parent.mkdir(parents=True)
        self.file.write_text(json.dumps({'moods': [{'id': 'm1', 'name': '治愈', 'color': 1}], 'songs': {'甲': ['m1', 'm7'], '乙': ['m7']}}),
                             encoding='utf-8')
        self.assertEqual(self.book.snapshot()['songs'], {'甲': ['m1']})


class HandleTest(unittest.TestCase):
    """页面发来的动作：回什么状态码、什么话。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='hisound-moods-'))
        self.book = MoodBook(self.tmp / 'moods.json')
        self.known = {'甲': {}, '乙': {}}

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_create_put_take_round_trip(self):
        code, res = handle(self.book, {'action': 'create', 'name': '治愈'}, self.known)
        self.assertEqual((code, res['ok'], res['mood']['name']), (200, True, '治愈'))
        mid = res['mood']['id']
        code, res = handle(self.book, {'action': 'put', 'mood': mid, 'ids': ['甲', '不在曲库里的']}, self.known)
        self.assertEqual((code, res['songs']), (200, {'甲': [mid]}), '曲库里没有的歌不记')
        code, res = handle(self.book, {'action': 'take', 'mood': mid, 'ids': ['甲']}, self.known)
        self.assertEqual((code, res['songs']), (200, {}))

    def test_refusals_say_why(self):
        handle(self.book, {'action': 'create', 'name': '治愈'}, self.known)
        self.assertEqual(handle(self.book, {'action': 'create', 'name': '治愈'}, self.known), (409, {'ok': False, 'error': '已经有叫「治愈」的情绪了'}))
        self.assertEqual(handle(self.book, {'action': 'put', 'mood': 'm1', 'ids': ['不在的']}, self.known)[0], 404)
        self.assertEqual(handle(self.book, {'action': 'rename', 'mood': 'm9', 'name': 'x'}, self.known)[0], 409)
        self.assertEqual(handle(self.book, {'action': 'explode'}, self.known)[0], 400)


if __name__ == '__main__':
    unittest.main()
