"""音效库（server/sfx_library.py，工单-021）：在临时文件夹里放几个 wav，测读出来的分类、名字、时长，
时长记下来以后不重读，文件换了才重读；隐藏的、不是音频的不算；音效库不在时什么都没有，也不替人建文件夹。"""
import json
import shutil
import struct
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'server'))
import sfx_library  # noqa: E402
from audio_info import AudioError, duration, mime  # noqa: E402
from library_delete import DeleteRefused  # noqa: E402
from sfx_library import SfxLibrary, public, sfx_id  # noqa: E402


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

    def by_name(self):
        return {fx['name']: fx for fx in self.lib.items().values()}

    def test_first_level_folder_is_the_category_and_loose_files_are_unsorted(self):
        got = {name: (fx['category'], fx['dur'], fx['file']) for name, fx in self.by_name().items()}
        self.assertEqual(got, {'嗖': ('转场', 0.8, '嗖.wav'), '车流': ('环境', 2.5, '车流.wav'), '叮': ('未分类', 1.2, '叮.wav')},
                         '更深的文件夹算第一层那一类；隐藏的文件、隐藏文件夹里的、不是音频的都不算')

    def test_ids_come_from_the_path_and_stay_the_same(self):
        first = self.lib.items()
        self.assertEqual(sorted(first), sorted(SfxLibrary(self.folder, self.index).items()))
        self.assertIn(sfx_id('转场/嗖.wav'), first)
        self.assertTrue(all(i.startswith('fx-') and len(i) == 19 for i in first), '和歌的编号（文件夹名）分得开')

    def test_what_the_page_gets_has_no_file_paths(self):
        fx = public(self.by_name()['嗖'])
        self.assertEqual(sorted(fx), ['added', 'category', 'dur', 'file', 'id', 'name', 'size'])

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

    def test_a_file_it_cannot_read_still_shows_with_no_length(self):
        (self.folder / '坏的.mp3').write_bytes(b'not audio')
        with mock.patch.object(sfx_library, 'duration', side_effect=AudioError('读不出')):
            self.assertEqual(self.by_name()['坏的']['dur'], 0.0)

    def test_get_finds_a_file_put_in_after_the_last_read(self):
        self.lib.items()
        make_wav(self.folder / '转场' / '新的.wav', 0.5)
        fx = self.lib.get(sfx_id('转场/新的.wav'))
        self.assertEqual((fx['name'], fx['_audio']), ('新的', self.folder / '转场' / '新的.wav'))
        self.assertIsNone(self.lib.get('甲'), '歌的编号不在音效里找')
        self.assertIsNone(self.lib.get('fx-0000000000000000'))

    def test_delete_removes_only_that_file(self):
        gone = self.lib.delete(sfx_id('转场/嗖.wav'))
        self.assertEqual(gone['name'], '嗖')
        self.assertFalse((self.folder / '转场' / '嗖.wav').exists())
        self.assertTrue((self.folder / '转场').is_dir(), '分类文件夹留着')
        self.assertEqual(sorted(self.by_name()), ['叮', '车流'])
        with self.assertRaises(DeleteRefused):
            self.lib.delete(sfx_id('转场/嗖.wav'))

    def test_a_missing_folder_is_empty_and_is_not_created(self):
        lib = SfxLibrary(self.tmp / '没有这个', self.index)
        self.assertEqual(lib.items(), {})
        self.assertFalse((self.tmp / '没有这个').exists())

    def test_wav_lengths_and_browser_types(self):
        self.assertEqual(round(duration(self.folder / '叮.wav'), 3), 1.2)
        self.assertEqual([mime(Path(n)) for n in ('a.wav', 'a.MP3', 'a.m4a', 'a.flac')], ['audio/wav', 'audio/mpeg', 'audio/mp4', 'audio/flac'])


if __name__ == '__main__':
    unittest.main()
