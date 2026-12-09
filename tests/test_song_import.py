"""添加音乐（server/song_import.py，工单-019、020）：直接调它，不起服务、不联网。认歌换成按内容查表的假识别，
测的是：认出来的、没认出来的、曲库里已经有的各怎样，加进曲库后文件夹和「歌曲详情.json」和原来的识别脚本一样，原文件不动。"""
import hashlib
import io
import json
import shutil
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'server'))
import song_archive  # noqa: E402
from recognizer import RecognizeError, Refused  # noqa: E402
from song_archive import HOW_MANUAL, HOW_SHAZAM  # noqa: E402
from song_import import ImportRefused, Importer, handle  # noqa: E402

PNG = b'\x89PNG\r\n\x1a\n' + b'0' * 32
FIELDS = ['歌名', '歌手', '专辑', '发行日期', '唱片公司', '音乐类型', '歌曲详情页', '封面来源', 'Shazam歌曲编号', '音频时长秒数',
          '原文件路径', '原文件名', '识别时间', '识别依据', '识别方式', '音频文件', '封面文件', '音频SHA256']


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def track(title, artist, album='', cover=None):
    return {'title': title, 'artist': artist, 'album': album, 'date': '2021-05-01', 'label': '某唱片', 'genre': '流行',
            'url': 'https://www.shazam.com/track/7', 'key': '7', 'cover_url': 'https://img.example/c.png', 'cover': cover}


class Recognizer:
    """假识别：table 是 {音频内容: 认出来的一首}，查不到就是没认出来。refuse 里的内容当成被拒，broken 里的读不出时长（坏文件）；
    gate 给了就等它放行再回话。"""

    def __init__(self, table=None, durations=None, refuse=(), gate=None, broken=()):
        self.table, self.durations, self.refuse, self.gate, self.broken = table or {}, durations or {}, set(refuse), gate, set(broken)
        self.asked = []

    def duration(self, path):
        if path.read_bytes() in self.broken:
            raise RecognizeError('读不出这个文件的时长：可能不是音频，或者文件坏了')
        return self.durations.get(path.read_bytes(), 200.0)

    def recognize(self, path, seconds):
        data = path.read_bytes()
        self.asked.append(data)
        if self.gate:
            self.gate.wait(5)
        if data in self.refuse:
            raise Refused('识别服务拒绝了请求，过一会儿再试')
        found = self.table.get(data)
        return {**found, 'attempt': {'起点秒数': 94.0, '片段秒数': 12}} if found else None


class ImportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='hisound-import-'))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.lib, self.data, self.jianying = self.tmp / 'lib', self.tmp / 'data', self.tmp / 'jianying'
        self.song('老歌', b'old-song', with_sha=True)
        self.song('乙', b'second-song', with_sha=False)                 # 详情里没写「音频SHA256」：现算

    def song(self, folder, audio, with_sha):
        d = self.lib / folder
        d.mkdir(parents=True)
        (d / 'a.mp3').write_bytes(audio)
        info = {'歌名': folder, '音频文件': 'a.mp3', **({'音频SHA256': sha(audio)} if with_sha else {})}
        (d / '歌曲详情.json').write_text(json.dumps(info, ensure_ascii=False), encoding='utf-8')

    def importer(self, recognizer):
        return Importer(self.lib, self.data, recognizer, self.jianying)

    def upload(self, imp, name, data):
        return imp.upload(name, io.BytesIO(data), len(data))

    def settle(self, imp):
        """等这一批都认完（不再有等着认、在认的）。"""
        deadline = time.monotonic() + 5
        while any(j['state'] in ('waiting', 'identifying') for j in imp.jobs()):
            self.assertLess(time.monotonic(), deadline, f'5 秒没认完：{imp.jobs()}')
            time.sleep(0.02)
        return imp.jobs()

    def info(self, folder):
        return json.loads((self.lib / folder / '歌曲详情.json').read_text(encoding='utf-8'))

    def test_found_song_is_added_like_the_old_script(self):
        imp = self.importer(Recognizer({b'new-song': track('晚风', '林间小屋', '远行', cover=(PNG, '.png'))}))
        job = self.upload(imp, '下载的歌.mp3', b'new-song')
        self.assertEqual(job['state'], 'waiting')
        [job] = self.settle(imp)
        self.assertEqual((job['state'], job['title'], job['artist'], job['album'], job['hasCover']), ('found', '晚风', '林间小屋', '远行', True))
        added, notes = imp.add([{'id': job['id'], 'title': '不用这个', 'artist': '也不用'}])
        self.assertEqual((added, notes), (['晚风'], {}))
        folder = self.lib / '晚风'
        self.assertEqual(sorted(p.name for p in folder.iterdir()), ['封面.png', '晚风.mp3', '歌曲详情.json'])
        self.assertEqual((folder / '晚风.mp3').read_bytes(), b'new-song')
        self.assertEqual((folder / '封面.png').read_bytes(), PNG)
        info = self.info('晚风')
        self.assertEqual(list(info), FIELDS, '字段和原来的识别脚本一样，多一个「识别方式」')
        self.assertEqual({k: info[k] for k in ('歌名', '歌手', '专辑', 'Shazam歌曲编号', '音频时长秒数', '原文件路径', '原文件名', '识别方式')},
                         {'歌名': '晚风', '歌手': '林间小屋', '专辑': '远行', 'Shazam歌曲编号': '7', '音频时长秒数': 200.0,
                          '原文件路径': '', '原文件名': '下载的歌.mp3', '识别方式': HOW_SHAZAM})
        self.assertEqual((info['音频文件'], info['封面文件'], info['音频SHA256']), ('晚风.mp3', '封面.png', sha(b'new-song')))
        self.assertEqual(imp.jobs()[0]['state'], 'added')
        self.assertFalse(any(self.data.joinpath('incoming').iterdir()), '拖进来时存的那份加完就删')
        self.assertFalse([d for d in self.lib.iterdir() if d.name.startswith('.')], '曲库里没留下放到一半的隐藏文件夹')

    def test_m4a_content_is_named_m4a_and_odd_titles_make_safe_folder_names(self):
        m4a = b'\0\0\0\x20ftypM4A \0\0\0\0'
        imp = self.importer(Recognizer({m4a: track('AC/DC: Live?', 'Band')}))
        job = self.upload(imp, 'x.mp3', m4a)
        self.settle(imp)
        [name], _ = imp.add([{'id': job['id']}])
        self.assertNotIn('/', name)
        self.assertEqual(self.info(name)['音频文件'], f'{name}.m4a')
        self.assertEqual(self.info(name)['歌名'], 'AC/DC: Live?', '详情里的歌名照原样')

    def test_unknown_song_is_added_with_what_you_typed(self):
        imp = self.importer(Recognizer())
        job = self.upload(imp, '不知道.mp3', b'mystery')
        [job] = self.settle(imp)
        self.assertEqual(job['state'], 'unknown')
        self.assertEqual(imp.add([{'id': job['id'], 'title': '  '}]), ([], {job['id']: '歌名不能空着'}))
        self.assertEqual(imp.add([{'id': job['id'], 'title': ' 雨后的  公园 ', 'artist': '我'}]), (['雨后的 公园'], {}))
        info = self.info('雨后的 公园')
        self.assertEqual((info['歌手'], info['识别方式'], info['封面文件'], info['识别依据']), ('我', HOW_MANUAL, '', []))
        self.assertNotIn('Shazam歌曲编号', info)

    def test_songs_already_in_the_library_are_found_by_content(self):
        imp = self.importer(Recognizer())
        self.upload(imp, '换了名字.mp3', b'old-song')
        self.upload(imp, '另一个.mp3', b'second-song')
        first, second = self.settle(imp)
        self.assertEqual((first['state'], first['song']), ('exists', '老歌'))
        self.assertEqual((second['state'], second['song']), ('exists', '乙'), '详情里没写内容指纹的也认得出来')
        self.assertEqual(imp.add([{'id': first['id']}]), ([], {first['id']: '这一首不在待添加里了'}))

    def test_the_same_file_twice_in_one_batch_is_added_once(self):
        imp = self.importer(Recognizer({b'new-song': track('晚风', '林间小屋')}))
        self.upload(imp, 'a.mp3', b'new-song')
        self.upload(imp, 'b.mp3', b'new-song')
        first, second = self.settle(imp)
        self.assertEqual(first['state'], 'found')
        self.assertEqual((second['state'], second['error']), ('duplicate', '和这一批里的「晚风」是同一首'))

    def test_not_audio_empty_or_cut_short_is_refused(self):
        imp = self.importer(Recognizer())
        with self.assertRaisesRegex(ImportRefused, '不是音频文件'):
            self.upload(imp, '说明.txt', b'hello')
        with self.assertRaisesRegex(ImportRefused, '没收到文件'):
            self.upload(imp, 'a.mp3', b'')
        with self.assertRaisesRegex(ImportRefused, '没传完'):
            imp.upload('a.mp3', io.BytesIO(b'abc'), 10)
        self.assertEqual(imp.jobs(), [])
        self.assertFalse(self.data.joinpath('incoming').exists() and any(self.data.joinpath('incoming').iterdir()), '没传完的不留下')

    def test_a_long_name_keeps_its_extension_and_a_full_disk_is_said_plainly(self):
        imp = self.importer(Recognizer())
        job = self.upload(imp, '很长的名字' * 12 + '.MP3', b'mystery')
        self.assertTrue(job['name'].endswith('.mp3'), '名字太长只截前面，扩展名留着')
        self.assertLessEqual(len(job['name'].encode()), 164)
        self.settle(imp)
        shutil.rmtree(self.data / 'incoming')
        (self.data / 'incoming').write_text('挡路')                    # 存不进去（和磁盘满一样是写盘出错）
        with self.assertRaisesRegex(ImportRefused, '存不下这个文件'):
            self.upload(imp, 'b.mp3', b'other')

    def test_a_broken_file_fails_on_its_own(self):
        imp = self.importer(Recognizer({b'new-song': track('晚风', '林间小屋')}, broken={b'garbage'}))
        self.upload(imp, 'bad.mp3', b'garbage')
        self.upload(imp, 'good.mp3', b'new-song')
        bad, good = self.settle(imp)
        self.assertEqual((bad['state'], good['state']), ('failed', 'found'))
        self.assertIn('读不出这个文件的时长', bad['error'])

    def test_results_are_remembered_so_the_same_file_is_not_asked_again(self):
        first = Recognizer({b'new-song': track('晚风', '林间小屋', cover=(PNG, '.png'))})
        imp = self.importer(first)
        self.upload(imp, 'a.mp3', b'new-song')
        self.settle(imp)
        again = Recognizer()                                          # 服务重启以后：识别服务这回什么都认不出
        imp2 = self.importer(again)
        self.upload(imp2, 'a.mp3', b'new-song')
        [job] = self.settle(imp2)
        self.assertEqual((job['state'], job['title'], job['hasCover']), ('found', '晚风', True))
        self.assertEqual(again.asked, [])

    def test_when_the_service_refuses_the_rest_are_not_tried(self):
        gate = threading.Event()
        rec = Recognizer(refuse={b'one'}, gate=gate)
        imp = self.importer(rec)
        for name in ('one', 'two', 'three'):
            self.upload(imp, f'{name}.mp3', name.encode())
        gate.set()
        jobs = self.settle(imp)
        self.assertEqual([j['state'] for j in jobs], ['failed'] * 3)
        self.assertTrue(all('拒绝' in j['error'] for j in jobs))
        self.assertEqual(rec.asked, [b'one'])
        self.upload(imp, 'four.mp3', b'four')                         # 被拒以后再拖进来的：也不问
        self.assertEqual(self.settle(imp)[-1]['state'], 'failed')
        self.assertEqual(rec.asked, [b'one'])
        imp.clear()                                                   # 清空列表后重来：再问
        self.upload(imp, 'four.mp3', b'four')
        self.assertEqual(self.settle(imp)[-1]['state'], 'unknown')
        self.assertEqual(rec.asked, [b'one', b'four'])

    def test_too_short_is_unknown_without_asking(self):
        rec = Recognizer({b'blip': track('不会用到', 'x')}, durations={b'blip': 2.0})
        imp = self.importer(rec)
        self.upload(imp, 'blip.mp3', b'blip')
        [job] = self.settle(imp)
        self.assertEqual(job['state'], 'unknown')
        self.assertIn('太短', job['error'])
        self.assertEqual(rec.asked, [])

    def test_jianying_lists_only_new_songs_and_leaves_its_files_alone(self):
        self.jianying.mkdir()
        (self.jianying / 'a1b2.mp3').write_bytes(b'new-song')
        (self.jianying / 'c3d4.mp3').write_bytes(b'old-song')         # 曲库里已经有了
        (self.jianying / 'e5f6.mp3').write_bytes(b'mystery')
        (self.jianying / 'note.txt').write_bytes(b'not audio')
        imp = self.importer(Recognizer({b'new-song': track('晚风', '林间小屋')}))
        found = imp.from_jianying()
        self.assertEqual([j['name'] for j in found], ['a1b2.mp3', 'e5f6.mp3'])
        self.assertEqual(imp.from_jianying(), [], '已经在这一批里的不再列')
        jobs = self.settle(imp)
        imp.add([{'id': jobs[0]['id']}])
        self.assertEqual((self.jianying / 'a1b2.mp3').read_bytes(), b'new-song', '剪映缓存里的原文件不动')
        self.assertEqual(self.info('晚风')['原文件路径'], str(self.jianying / 'a1b2.mp3'))
        imp.clear()
        self.assertTrue((self.jianying / 'e5f6.mp3').is_file(), '清掉这一批也不删剪映的文件')

    def test_jianying_folder_missing_says_so(self):
        with self.assertRaisesRegex(ImportRefused, '找不到剪映的缓存文件夹'):
            self.importer(Recognizer()).from_jianying()

    def test_folder_names_that_are_taken_get_the_artist_then_a_number(self):
        (self.lib / '晚风').mkdir()
        rec = Recognizer({b'v1': track('晚风', '林间小屋'), b'v2': track('晚风', '林间小屋'), b'v3': track('晚风', '林间小屋')})
        imp = self.importer(rec)
        names = []
        for data in (b'v1', b'v2', b'v3'):
            job = self.upload(imp, '晚风 原声.mp3', data)
            self.settle(imp)
            names += imp.add([{'id': job['id']}])[0]
        self.assertEqual(names, ['晚风 - 林间小屋', '晚风 - 林间小屋 (2)', '晚风 - 林间小屋 (3)'])
        (self.lib / '山海').mkdir()
        job = self.upload(imp, '山海.mp3', b'v4')                     # 没认出来、只填了歌名：没有歌手可加，直接加数
        self.settle(imp)
        self.assertEqual(imp.add([{'id': job['id'], 'title': '山海'}])[0], ['山海 (2)'])

    def test_a_copy_that_does_not_check_out_leaves_nothing_in_the_library(self):
        imp = self.importer(Recognizer({b'new-song': track('晚风', '林间小屋', cover=(PNG, '.png'))}))
        job = self.upload(imp, 'a.mp3', b'new-song')
        self.settle(imp)
        before = sorted(p.name for p in self.lib.iterdir())
        bad_copy = lambda src, dst: Path(dst).write_bytes(b'damaged')  # noqa: E731
        with mock.patch.object(song_archive.shutil, 'copy2', bad_copy):
            self.assertEqual(imp.add([{'id': job['id']}]), ([], {job['id']: '复制进曲库后核对不上，没加；原文件还在'}))
        real_copyfile = shutil.copyfile

        def full_disk_at_the_cover(src, dst, *args, **kwargs):          # 音频放好了，放封面时磁盘满了
            if Path(dst).name.startswith('封面'):
                raise OSError(28, 'No space left on device')
            return real_copyfile(src, dst, *args, **kwargs)
        with mock.patch.object(song_archive.shutil, 'copyfile', full_disk_at_the_cover):
            self.assertEqual(imp.add([{'id': job['id']}]), ([], {job['id']: '写不进曲库，没加：No space left on device'}))
        self.assertEqual(sorted(p.name for p in self.lib.iterdir()), before, '曲库里不多出半首，也不留隐藏文件夹')
        self.assertEqual(imp.jobs()[0]['state'], 'found', '还能再加')
        self.assertEqual(imp.add([{'id': job['id']}])[0], ['晚风'])

    def test_adding_the_same_song_twice_at_once_adds_one_copy(self):
        imp = self.importer(Recognizer({b'new-song': track('晚风', '林间小屋')}))
        job = self.upload(imp, 'a.mp3', b'new-song')
        self.settle(imp)
        real, results = shutil.copy2, []
        slow = lambda src, dst: (time.sleep(0.2), real(src, dst))[1]  # noqa: E731
        with mock.patch.object(song_archive.shutil, 'copy2', slow):
            threads = [threading.Thread(target=lambda: results.append(imp.add([{'id': job['id']}]))) for _ in range(2)]
            [th.start() for th in threads]
            [th.join() for th in threads]
        self.assertEqual(sorted(len(added) for added, _ in results), [0, 1])
        self.assertEqual([p.name for p in self.lib.iterdir() if p.name.startswith('晚风')], ['晚风'])

    def test_a_file_changed_after_it_was_identified_is_not_added(self):
        self.jianying.mkdir()
        f = self.jianying / 'a.mp3'
        f.write_bytes(b'new-song')
        imp = self.importer(Recognizer({b'new-song': track('晚风', '林间小屋')}))
        imp.from_jianying()
        [job] = self.settle(imp)
        f.write_bytes(b'changed!')
        self.assertEqual(imp.add([{'id': job['id']}]), ([], {job['id']: '原文件在这期间变了，重新加一次试试'}))
        self.assertFalse((self.lib / '晚风').exists())

    def test_clear_drops_the_batch_and_clean_tidies_up_after_a_restart(self):
        imp = self.importer(Recognizer())
        job = self.upload(imp, 'a.mp3', b'mystery')
        self.settle(imp)
        imp.clear()
        self.assertEqual(imp.jobs(), [])
        self.assertFalse((self.data / 'incoming' / job['id']).exists())
        (self.data / 'incoming' / 'leftover').mkdir(parents=True)
        (self.lib / '.正在添加-abc').mkdir()
        imp.clean()
        self.assertFalse((self.data / 'incoming').exists())
        self.assertFalse((self.lib / '.正在添加-abc').exists())
        self.assertTrue((self.lib / '老歌').is_dir())

    def test_an_action_it_does_not_know_is_not_taken_as_adding(self):
        imp = self.importer(Recognizer())
        job = self.upload(imp, 'a.mp3', b'mystery')
        self.settle(imp)
        code, res = handle(imp, '/api/import/remove', {'items': [{'id': job['id'], 'title': '雨后'}]}, refresh=lambda: None)
        self.assertEqual((code, imp.jobs()[0]['state']), (404, 'unknown'))

    def test_preview_audio_and_cover_of_a_waiting_song(self):
        imp = self.importer(Recognizer({b'new-song': track('晚风', '林间小屋', cover=(PNG, '.png'))}))
        job = self.upload(imp, 'a.mp3', b'new-song')
        self.settle(imp)
        self.assertEqual(imp.audio(job['id']).read_bytes(), b'new-song')
        self.assertEqual(imp.cover(job['id']).read_bytes(), PNG)
        self.assertIsNone(imp.audio('nope'))
        imp.add([{'id': job['id']}])
        self.assertIsNone(imp.audio(job['id']), '加进曲库后试听曲库里的那首')


if __name__ == '__main__':
    unittest.main()
