"""从库里物理删除（server/library_delete.py，工单-004）：只删库目录下面紧挨着的一层，别的一律拒绝，一个文件都不动。"""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent / 'server'))
from library_delete import DeleteRefused, record, remove_entry  # noqa: E402


class RemoveEntryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='hisound-del-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.root = self.tmp / '曲库'
        self.song = self.root / '一首歌'
        self.song.mkdir(parents=True)
        (self.song / 'a.m4a').write_bytes(b'0' * 10)
        (self.song / '歌曲详情.json').write_text('{}', encoding='utf-8')
        self.outside = self.tmp / '曲库外面'
        self.outside.mkdir()
        (self.outside / '别动.txt').write_text('x', encoding='utf-8')

    def test_removes_a_song_folder_with_everything_in_it(self):
        remove_entry(self.root, self.song)
        self.assertFalse(self.song.exists())
        self.assertTrue(self.root.is_dir(), '库目录本身留着')

    def test_removes_a_single_file_in_the_library(self):
        sound = self.root / '雷声.wav'                            # 以后音效库里一个音效可能就是一个文件
        sound.write_bytes(b'1')
        remove_entry(self.root, sound)
        self.assertFalse(sound.exists())

    def test_refuses_anything_not_directly_inside_the_library(self):
        for target in (self.outside, self.root / '..' / '曲库外面', self.song / 'a.m4a', self.root, self.root / '.'):
            with self.subTest(target=str(target)):
                with self.assertRaises(DeleteRefused):
                    remove_entry(self.root, target)
        self.assertTrue((self.outside / '别动.txt').is_file())
        self.assertTrue((self.song / 'a.m4a').is_file())

    def test_refuses_a_symlink_and_leaves_its_target(self):
        link = self.root / '替身'
        link.symlink_to(self.outside, target_is_directory=True)
        with self.assertRaises(DeleteRefused):
            remove_entry(self.root, link)
        self.assertTrue((self.outside / '别动.txt').is_file())

    def test_symlink_inside_a_song_folder_is_removed_but_not_followed(self):
        (self.song / '链接').symlink_to(self.outside, target_is_directory=True)
        remove_entry(self.root, self.song)
        self.assertFalse(self.song.exists())
        self.assertTrue((self.outside / '别动.txt').is_file(), '删歌时不能顺着替身删到库外面')

    def test_missing_entry_is_refused(self):
        with self.assertRaises(DeleteRefused):
            remove_entry(self.root, self.root / '没有这首')


class RecordTest(unittest.TestCase):
    def test_appends_one_line_per_deletion(self):
        tmp = Path(tempfile.mkdtemp(prefix='hisound-del-log-'))
        self.addCleanup(shutil.rmtree, tmp, True)
        log = tmp / 'data' / 'deleted.log'
        record(log, '音乐', '歌名 - 歌手', '文件夹甲')
        record(log, '音效', '雷声', '雷声.wav')
        lines = log.read_text(encoding='utf-8').splitlines()
        self.assertEqual(len(lines), 2)
        self.assertRegex(lines[0], r'^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d｜音乐｜歌名 - 歌手｜文件夹甲$')
        self.assertTrue(lines[1].endswith('｜音效｜雷声｜雷声.wav'))


if __name__ == '__main__':
    unittest.main()
