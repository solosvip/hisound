"""音效库（server/sfx_library.py，工单-021、026、027、028）：在临时文件夹里放几个 wav，测读出来的大类、小类、名字、时长，
编号按内容算（改名、挪文件夹不变），时长记下来以后不重读（挪过的也不重读），文件换了才重读；读得久时先回进度；
隐藏的、不是音频的不算；音效库不在时什么都没有，也不替人建文件夹。"""
import json
import shutil
import struct
import sys
import tempfile
import threading
import time
import unittest
import wave
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'server'))
import sfx_library  # noqa: E402
from audio_info import AudioError, duration, mime  # noqa: E402
from library_delete import DeleteRefused  # noqa: E402
from sfx_library import SfxLibrary, content_id, public, sfx_id  # noqa: E402


def make_wav(f: Path, seconds: float, rate: int = 8000):
    f.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(f), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(struct.pack('<h', 0) * int(seconds * rate))


class SfxLibraryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='hisound-sfx-'))
        self.folder = self.tmp / '音效库'
        self.index = self.tmp / 'data' / 'sfx-index.json'
        make_wav(self.folder / '转场' / '嗖.wav', 0.8)
        make_wav(self.folder / '环境' / '城市' / '车流.wav', 2.5)
        make_wav(self.folder / '叮.wav', 1.2)
        make_wav(self.folder / '.藏起来.wav', 1)
        make_wav(self.folder / '.草稿' / '没做完.wav', 1)
        (self.folder / '说明.txt').write_text('不是音效')
        self.lib = SfxLibrary(self.folder, self.index)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def by_name(self, lib=None):
        return {fx['name']: fx for fx in (lib or self.lib).items().values()}

    def test_first_folder_is_the_big_category_second_is_the_small_one_and_loose_files_are_unsorted(self):
        make_wav(self.folder / '环境' / '城市' / '夜里' / '远处.wav', 0.4)
        got = {name: (fx['category'], fx['sub'], fx['path'], fx['dur'], fx['file']) for name, fx in self.by_name().items()}
        self.assertEqual(got, {'嗖': ('转场', '', '转场', 0.8, '嗖.wav'), '车流': ('环境', '城市', '环境/城市', 2.5, '车流.wav'),
                               '远处': ('环境', '城市', '环境/城市/夜里', 0.4, '远处.wav'), '叮': ('未分类', '', '', 1.2, '叮.wav')},
                         '更深的文件夹算第二层那一类；隐藏的文件、隐藏文件夹里的、不是音频的都不算')

    def test_ids_follow_the_sound_not_the_name_or_folder(self):
        before = {fx['name']: i for i, fx in self.lib.items().items()}
        self.assertTrue(all(i.startswith('fx-') and len(i) == 19 for i in before.values()), '和歌的编号（文件夹名）分得开')
        self.assertEqual(before['嗖'], content_id(self.folder / '转场' / '嗖.wav'))
        (self.folder / '打击').mkdir()
        (self.folder / '转场' / '嗖.wav').rename(self.folder / '打击' / '嗖 快速.wav')
        after = {fx['name']: i for i, fx in SfxLibrary(self.folder, self.index).items().items()}
        self.assertEqual(after['嗖 快速'], before['嗖'], '改名、挪文件夹，编号不变（星标、波形跟着走）')
        make_wav(self.folder / '叮.wav', 1.3)
        self.assertNotEqual(self.by_name()['叮']['id'], before['叮'], '内容换了，编号跟着换')

    def test_two_identical_files_still_get_different_ids(self):
        shutil.copy2(self.folder / '叮.wav', self.folder / '转场' / '叮 副本.wav')
        items = self.by_name()
        self.assertNotEqual(items['叮']['id'], items['叮 副本']['id'])
        self.assertEqual(items['叮']['id'], content_id(self.folder / '叮.wav'), '先读到的那个（音效库最上面的）用按内容算的编号')

    def test_what_the_page_gets_has_no_file_paths(self):
        fx = public(self.by_name()['嗖'])
        self.assertEqual(sorted(fx), ['added', 'category', 'dur', 'file', 'id', 'name', 'path', 'size', 'sub'])

    def test_durations_are_remembered_and_read_again_only_when_the_file_changes(self):
        self.lib.items()
        saved = json.loads(self.index.read_text(encoding='utf-8'))
        self.assertEqual(saved['转场/嗖.wav'][2], 0.8)
        with mock.patch.object(sfx_library, 'duration', side_effect=AssertionError('不该再读')):
            self.assertEqual(self.by_name()['嗖']['dur'], 0.8, '没变的不重读时长')
        make_wav(self.folder / '转场' / '嗖.wav', 1.6)
        with mock.patch.object(sfx_library, 'duration', wraps=duration) as read:
            self.assertEqual(self.by_name()['嗖']['dur'], 1.6)
        self.assertEqual(read.call_count, 1, '只重读换过的那一个')

    def test_moved_and_renamed_files_are_not_read_again(self):
        self.lib.items()
        (self.folder / '环境' / '城市' / '车流.wav').rename(self.folder / '转场' / '城市 车流.wav')
        with mock.patch.object(sfx_library, 'duration', side_effect=AssertionError('挪过的不该再读')):
            self.assertEqual(self.by_name()['城市 车流']['dur'], 2.5)
        self.assertIn('转场/城市 车流.wav', json.loads(self.index.read_text(encoding='utf-8')))

    def test_an_old_record_without_fingerprints_keeps_its_durations(self):
        st = (self.folder / '叮.wav').stat()
        self.index.parent.mkdir(parents=True)
        self.index.write_text(json.dumps({'叮.wav': [st.st_size, st.st_mtime_ns, 9.9]}), encoding='utf-8')
        with mock.patch.object(sfx_library, 'duration', wraps=duration) as read:
            items = self.by_name()
        self.assertEqual(items['叮']['dur'], 9.9, '旧记录里的时长照用，只补指纹')
        self.assertEqual(read.call_count, 2, '只读没记过的两个')
        self.assertEqual(len(json.loads(self.index.read_text(encoding='utf-8'))['叮.wav']), 4)

    def test_a_file_it_cannot_read_still_shows_with_no_length(self):
        (self.folder / '坏的.mp3').write_bytes(b'not audio')
        with mock.patch.object(sfx_library, 'duration', side_effect=AudioError('读不出')):
            self.assertEqual(self.by_name()['坏的']['dur'], 0.0)

    def test_get_finds_a_file_put_in_after_the_last_read(self):
        self.lib.items()
        make_wav(self.folder / '转场' / '新的.wav', 0.5)
        fx = self.lib.get(content_id(self.folder / '转场' / '新的.wav'))
        self.assertEqual((fx['name'], fx['_audio']), ('新的', self.folder / '转场' / '新的.wav'))
        self.assertIsNone(self.lib.get('甲'), '歌的编号不在音效里找')
        self.assertIsNone(self.lib.get('fx-0000000000000000'))

    def test_delete_removes_only_that_file(self):
        gone = self.lib.delete(self.by_name()['嗖']['id'])
        self.assertEqual(gone['name'], '嗖')
        self.assertFalse((self.folder / '转场' / '嗖.wav').exists())
        self.assertTrue((self.folder / '转场').is_dir(), '分类文件夹留着')
        self.assertEqual(sorted(self.by_name()), ['叮', '车流'])
        with self.assertRaises(DeleteRefused):
            self.lib.delete(gone['id'])

    def test_a_missing_folder_is_empty_and_is_not_created(self):
        lib = SfxLibrary(self.tmp / '没有这个', self.index)
        self.assertEqual(lib.items(), {})
        self.assertFalse((self.tmp / '没有这个').exists())

    def test_a_long_first_read_answers_with_progress_then_with_the_effects(self):
        go = threading.Event()

        def slow(f):
            go.wait(5)
            return duration(f)
        with mock.patch.object(sfx_library, 'duration', side_effect=slow):
            self.assertIsNone(self.lib.peek(0.05), '还没读完，先不等')
            for _ in range(200):                                    # 等后台那一遍数完要读几个
                if self.lib.progress()['total']:
                    break
                time.sleep(0.01)
            self.assertEqual(self.lib.progress(), {'done': 0, 'total': 3})
            go.set()
            items = self.lib.peek(5)
        self.assertEqual(sorted(fx['name'] for fx in items.values()), ['叮', '嗖', '车流'])
        self.assertEqual(self.lib.progress(), {'done': 3, 'total': 3})

    def test_moving_to_another_folder_reads_that_one(self):
        self.lib.items()
        other = self.tmp / '别的音效'
        make_wav(other / '打击' / '咚.wav', 0.3)
        self.lib.move_to(other)
        self.assertEqual(sorted(self.by_name()), ['咚'])
        self.assertTrue((self.folder / '转场' / '嗖.wav').is_file(), '原来的音效库不动')

    def test_wav_lengths_and_browser_types(self):
        self.assertEqual(round(duration(self.folder / '叮.wav'), 3), 1.2)
        self.assertEqual([mime(Path(n)) for n in ('a.wav', 'a.MP3', 'a.m4a', 'a.flac')], ['audio/wav', 'audio/mpeg', 'audio/mp4', 'audio/flac'])

    def test_path_ids_are_only_the_fallback(self):
        self.assertEqual(len(sfx_id('转场/嗖.wav')), 19)


if __name__ == '__main__':
    unittest.main()
