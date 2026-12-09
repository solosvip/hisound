"""歌曲详情（server/song_details.py，工单-017）：改歌名、歌手、专辑前先备份，能恢复成第一次改之前的样子；输入不对一个文件都不动。"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent / 'server'))
from song_details import DetailsRefused, SongDetails  # noqa: E402

ORIGINAL = {'歌名': '海角七号 (Live)', '歌手': '东来东往', '专辑': '海角七号EP', '发行日期': '2008-12-06',
            '识别方式': 'Shazam', '音频文件': '海角七号.m4a', '封面文件': '封面.jpg'}


class SongDetailsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='hisound-details-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.song = self.tmp / '曲库' / '海角七号'
        self.song.mkdir(parents=True)
        self.info = self.song / '歌曲详情.json'
        # 维护者的识别脚本写出来的样子：两格缩进、中文不转义、末尾换行
        self.raw = (json.dumps(ORIGINAL, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
        self.info.write_bytes(self.raw)
        self.details = SongDetails(self.tmp / 'data' / 'backups')

    def read(self):
        return json.loads(self.info.read_text(encoding='utf-8'))

    def backups(self):
        return sorted((self.tmp / 'data' / 'backups' / '海角七号').glob('*.json'))

    def test_edits_the_three_fields_and_keeps_everything_else(self):
        got = self.details.edit(self.song, {'title': '  海角七号 ', 'artist': '东来东往', 'album': ''})
        want = {**ORIGINAL, '歌名': '海角七号', '专辑': ''}
        self.assertEqual(got, want)
        self.assertEqual(self.read(), want)
        self.assertEqual(list(self.read()), list(ORIGINAL), '字段的顺序不变')
        text = self.info.read_text(encoding='utf-8')
        self.assertTrue(text.endswith('}\n') and '\n  "歌名": "海角七号",\n' in text, '两格缩进、中文不转义、末尾换行')
        self.assertEqual([p.name for p in self.song.iterdir()], ['歌曲详情.json'], '不留临时文件')

    def test_keeps_the_song_folder_modified_time(self):
        os.utime(self.song, (1_600_000_000, 1_600_000_000))          # 没写识别时间的歌，拿它当入库时间
        self.details.edit(self.song, {'title': '海角七号'})
        self.assertEqual(self.song.stat().st_mtime, 1_600_000_000)

    def test_keeps_a_copy_of_the_old_file_before_writing(self):
        self.details.edit(self.song, {'title': '海角七号'})
        self.assertEqual([b.read_bytes() for b in self.backups()], [self.raw])
        self.assertTrue(self.details.edited(self.song))

    def test_nothing_changed_writes_nothing(self):
        self.details.edit(self.song, {'title': '海角七号 (Live)', 'artist': ' 东来东往 '})
        self.assertEqual(self.info.read_bytes(), self.raw)
        self.assertEqual(self.backups(), [])
        self.assertFalse(self.details.edited(self.song))

    def test_ignores_fields_it_does_not_edit(self):
        self.details.edit(self.song, {'title': '海角七号', '发行日期': '1999', 'date': '1999'})
        self.assertEqual(self.read()['发行日期'], '2008-12-06')

    def test_restore_goes_back_to_before_the_first_edit(self):
        self.details.edit(self.song, {'title': '第一次改'})
        self.details.edit(self.song, {'artist': '第二次改'})
        self.assertEqual(self.details.restore(self.song), ORIGINAL)
        self.assertEqual(self.info.read_bytes(), self.raw, '原样写回，一个字节都不差')
        self.assertFalse(self.details.edited(self.song), '恢复以后不算改过')
        self.assertEqual(len(self.backups()), 3, '恢复之前也先备份了第二次改的样子')

    def test_restore_without_any_edit_is_refused(self):
        with self.assertRaises(DetailsRefused):
            self.details.restore(self.song)
        self.assertEqual(self.info.read_bytes(), self.raw)

    def test_refuses_bad_input_and_touches_nothing(self):
        for changes in ({'title': '   '}, {'title': 'x' * 201}, {'artist': '两行\n歌手'}, {'album': 7}):
            with self.subTest(changes=changes):
                with self.assertRaises(DetailsRefused):
                    self.details.edit(self.song, changes)
        self.assertEqual(self.info.read_bytes(), self.raw)
        self.assertEqual(self.backups(), [])

    def test_two_hundred_chars_is_fine(self):
        self.details.edit(self.song, {'album': '专' * 200})
        self.assertEqual(self.read()['专辑'], '专' * 200)

    def test_refuses_a_broken_or_missing_file(self):
        self.info.write_text('{不是 JSON', encoding='utf-8')
        with self.assertRaises(DetailsRefused):
            self.details.edit(self.song, {'title': '海角七号'})
        self.assertEqual(self.info.read_text(encoding='utf-8'), '{不是 JSON')
        self.info.unlink()
        with self.assertRaises(DetailsRefused):
            self.details.edit(self.song, {'title': '海角七号'})

    def test_refuses_to_write_through_a_symlink(self):
        outside = self.tmp / '曲库外面.json'
        outside.write_bytes(self.raw)
        self.info.unlink()
        self.info.symlink_to(outside)
        with self.assertRaises(DetailsRefused):
            self.details.edit(self.song, {'title': '海角七号'})
        self.assertEqual(outside.read_bytes(), self.raw)

    def test_a_field_missing_from_the_file_and_left_empty_is_not_a_change(self):
        info = {k: v for k, v in ORIGINAL.items() if k != '专辑'}
        raw = (json.dumps(info, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
        self.info.write_bytes(raw)
        self.details.edit(self.song, {'title': '海角七号 (Live)', 'album': ''})
        self.assertEqual(self.info.read_bytes(), raw, '没变：不写、不备份')
        self.assertEqual(self.backups(), [])
        self.details.edit(self.song, {'title': '海角七号', 'album': ''})
        self.assertNotIn('专辑', self.read(), '只写真变了的项，不多出一行空的专辑')

    def test_backups_left_by_another_song_in_the_same_folder_are_not_used(self):
        self.details.edit(self.song, {'title': '旧歌改过的名字'})
        # 这个文件夹在访达里删了，后来又以同样的名字加回来一首别的歌
        other = {**ORIGINAL, '歌名': '另一首', '音频SHA256': 'b' * 64}
        other_raw = (json.dumps(other, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
        self.info.write_bytes(other_raw)
        self.assertFalse(self.details.edited(self.song), '不是这首改的，不算改过')
        with self.assertRaises(DetailsRefused):
            self.details.restore(self.song)
        self.assertEqual(self.info.read_bytes(), other_raw, '不拿旧歌的详情盖掉新歌')
        self.details.edit(self.song, {'title': '另一首（改）'})
        self.assertEqual(self.details.restore(self.song)['歌名'], '另一首', '旧备份清掉，从新歌第一次改之前记起')

    def test_an_unreadable_backup_is_refused_with_a_reason(self):
        self.details.edit(self.song, {'title': '海角七号'})
        self.backups()[0].chmod(0)
        self.addCleanup(lambda: [b.chmod(0o600) for b in self.backups()])
        with self.assertRaises(DetailsRefused):
            self.details.restore(self.song)

    def test_forget_removes_the_backups(self):
        self.details.edit(self.song, {'title': '海角七号'})
        self.details.forget('海角七号')
        self.assertEqual(self.backups(), [])
        self.assertFalse((self.tmp / 'data' / 'backups' / '海角七号').exists())


if __name__ == '__main__':
    unittest.main()
