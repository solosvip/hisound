"""从库里物理删除（server/library_delete.py，工单-004）：只删库目录下面紧挨着的一层，别的一律拒绝，一个文件都不动。"""
import os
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

    def unlock_all(self):
        """测试完把去掉的写权限都还回去，临时文件夹才删得掉（锁住的文件夹可能已经跟着改名挪进了隐藏文件夹）。"""
        for p in [self.root, *self.root.rglob('*')]:
            if p.is_dir() and not p.is_symlink():
                p.chmod(0o700)

    def lock(self, folder):
        """让 folder 里的文件删不掉（去掉写权限）。"""
        folder.chmod(0o500)
        self.addCleanup(self.unlock_all)

    def test_removes_a_song_folder_with_everything_in_it(self):
        self.assertIsNone(remove_entry(self.root, self.song))
        self.assertFalse(self.song.exists())
        self.assertEqual(list(self.root.iterdir()), [], '删干净了，不留隐藏文件夹')
        self.assertTrue(self.root.is_dir(), '库目录本身留着')

    def test_removes_a_single_file_in_the_library(self):
        sound = self.root / '雷声.wav'                            # 以后音效库里一个音效可能就是一个文件
        sound.write_bytes(b'1')
        self.assertIsNone(remove_entry(self.root, sound))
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

    @unittest.skipIf(os.geteuid() == 0, '管理员身份不受写权限限制')
    def test_half_deleted_folder_is_out_of_the_library_and_reported(self):
        locked = self.song / '锁住的'
        locked.mkdir()
        (locked / '删不掉.wav').write_bytes(b'x')
        self.lock(locked)
        note = remove_entry(self.root, self.song)
        self.assertIn('删不掉', note)
        self.assertFalse(self.song.exists(), '删到一半出错，这首也已经不在库里，不会剩半首歌')
        hidden = [p.name for p in self.root.iterdir()]
        self.assertEqual(len(hidden), 1)
        self.assertTrue(hidden[0].startswith('.删除中-一首歌-'), hidden)
        self.assertIn(hidden[0], note, '说明里要写剩下的文件在哪')

    @unittest.skipIf(os.geteuid() == 0, '管理员身份不受写权限限制')
    def test_nothing_is_touched_when_the_folder_cannot_be_moved(self):
        self.lock(self.root)
        with self.assertRaises(DeleteRefused) as e:
            remove_entry(self.root, self.song)
        self.root.chmod(0o700)
        self.assertIn('没有权限', str(e.exception))
        self.assertNotIn('/', str(e.exception), '给人看的原因里不带完整路径')
        self.assertTrue((self.song / 'a.m4a').is_file())
        self.assertTrue((self.song / '歌曲详情.json').is_file())

    def test_missing_entry_is_refused(self):
        with self.assertRaises(DeleteRefused):
            remove_entry(self.root, self.root / '没有这首')


class RecordTest(unittest.TestCase):
    def test_appends_one_line_per_deletion(self):
        tmp = Path(tempfile.mkdtemp(prefix='hisound-del-log-'))
        self.addCleanup(shutil.rmtree, tmp, True)
        log = tmp / 'data' / 'deleted.log'
        record(log, '音乐', '歌名 - 歌手', '文件夹甲')
        record(log, '音效', '雷声\n第二行', '雷声.wav')
        lines = log.read_text(encoding='utf-8').splitlines()
        self.assertEqual(len(lines), 2, '名字里有换行也只占一行')
        self.assertRegex(lines[0], r'^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d｜音乐｜歌名 - 歌手｜文件夹甲$')
        self.assertTrue(lines[1].endswith('｜音效｜雷声 第二行｜雷声.wav'))


if __name__ == '__main__':
    unittest.main()
