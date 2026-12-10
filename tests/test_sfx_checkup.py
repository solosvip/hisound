"""音效库体检（scripts/sfx/checkup.py，规格-06、工单-030）：在临时音效库里摆出每一种不合规范的情况，体检都找得出来；
合规范的不报；待整理里的只数个数；整理记录、隐藏文件不算；只报告，一个文件都不动。不用 ffmpeg（码率用假的）。"""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'server'))
sys.path.insert(0, str(ROOT / 'scripts' / 'sfx'))
import checkup  # noqa: E402

GOOD = ['转场/快速嗖/嗖 快速 尖锐.m4a', '转场/快速嗖/嗖 01.m4a', '转场/快速嗖/嗖 02.m4a', '配乐/动作/Lucky 13.m4a',
        '综艺/笑声/笑声 001.m4a', '拟声/枪械/AK47 单发.mp3']


class CheckupTest(unittest.TestCase):
    def setUp(self):
        self.lib = Path(tempfile.mkdtemp(prefix='hisound-checkup-'))
        self.addCleanup(shutil.rmtree, self.lib)

    def put(self, rel, content=None):
        f = self.lib / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(content if content is not None else rel.encode())  # 内容各不相同，不算重复
        return f

    def run_checkup(self, kbps=None):
        """kbps：{文件名: 声音本身的码率}，没写的算 128；写 None 是读不出声音。"""
        kbps = kbps or {}

        def probe(f):
            rate = kbps.get(f.name, 128)
            return None if rate is None else {'codec': 'mp3', 'rate': 44100, 'ch': 2, 'dur': 1.0, 'kbps': rate}
        return checkup.checkup(self.lib, probe=probe)

    def test_a_library_that_follows_the_standard_passes(self):
        for rel in GOOD:
            self.put(rel)
        self.put(checkup.RECORD, b'\xef\xbb\xbf')
        self.put('.DS_Store')
        self.put('转场/.隐藏/嗖.wav')
        self.put('待整理/新买的 whoosh.wav')
        self.put('待整理/下载的视频.mp4')
        report = self.run_checkup()
        self.assertEqual([report[k] for k in checkup.PROBLEMS], [[], [], [], []], '序号、配乐曲名末尾的数、小码率 MP3 都不算问题')
        self.assertEqual((report['文件数'], report['待整理'], report['格式']), (len(GOOD) + 2, 2, []), '整理记录、隐藏的不算；待整理只数个数')
        self.assertIn('✓ 位置：没问题', checkup.render(self.lib, report))

    def test_every_kind_of_misplaced_file_is_found(self):
        cases = {'嗖.m4a': '直接放在音效库里', '转场/嗖.m4a': '直接放在大类「转场」里', '转场/快速嗖/更深/嗖.m4a': '超过两层',
                 '音效素材/快速嗖/嗖.m4a': '大类「音效素材」不在分类表里', '转场/嗖嗖嗖/嗖.m4a': '小类「嗖嗖嗖」不在「转场」的分类表里'}
        for rel in cases:
            self.put(rel)
        found = dict(self.run_checkup()['位置'])
        self.assertEqual(set(found), set(cases))
        for rel, words in cases.items():
            self.assertIn(words, found[rel], rel)

    def test_bad_names_are_found_but_program_numbers_are_not(self):
        self.put('环境/水/湖水 V2.m4a')
        self.put('转场/快速嗖/嗖_快速 03.m4a')
        self.put('环境/水/Wave Lap.m4a')
        self.put('环境/水/湖水 拍岸 07.m4a')
        found = dict(self.run_checkup()['名字'])
        self.assertEqual(set(found), {'环境/水/湖水 V2.m4a', '转场/快速嗖/嗖_快速 03.m4a', '环境/水/Wave Lap.m4a'})
        self.assertIn('版本', found['环境/水/湖水 V2.m4a'])
        self.assertIn('字符', found['转场/快速嗖/嗖_快速 03.m4a'])

    def test_videos_pictures_links_leftovers_and_other_files_are_reported(self):
        cases = {'转场/快速嗖/片头.mp4': '视频', '转场/快速嗖/封面.jpg': '图片', '转场/快速嗖/素材网.webloc': '网址',
                 '转场/快速嗖/嗖.wav.part': '下载残留', '转场/快速嗖/嗖.mp3.crdownload': '下载残留', '转场/快速嗖/说明.txt': '不是音频'}
        for rel in cases:
            self.put(rel)
        found = dict(self.run_checkup()['不该放的'])
        self.assertEqual({rel: next(w for w in cases.values() if w in found[rel]) for rel in found}, cases)

    def test_identical_files_are_grouped_even_when_one_is_still_in_the_inbox(self):
        self.put('环境/水/湖水 01.m4a', b'same sound')
        self.put('环境/水/湖水 02.m4a', b'same sound')
        self.put('待整理/湖水.m4a', b'same sound')
        self.put('环境/水/湖水 03.m4a', b'same size!')               # 大小一样、内容不一样
        report = self.run_checkup()
        self.assertEqual(report['重复'], [['待整理/湖水.m4a', '环境/水/湖水 01.m4a', '环境/水/湖水 02.m4a']])
        self.assertIn('待整理/湖水.m4a  =  环境/水/湖水 01.m4a', checkup.render(self.lib, report))

    def test_formats_other_than_aac_are_only_a_reminder(self):
        self.put('环境/水/湖水.wav')
        self.put('环境/水/大码率.mp3')
        self.put('环境/水/小码率.mp3')
        self.put('环境/水/带封面.mp3', b'x' * 1_000_000)               # 文件大是因为带了封面，声音本身 64kbps
        rates = {'大码率.mp3': 400, '小码率.mp3': 160, '带封面.mp3': 64}
        report = self.run_checkup(rates)
        self.assertEqual(dict(report['格式']), {'环境/水/湖水.wav': 'WAV，不是 AAC', '环境/水/大码率.mp3': 'MP3 400kbps，超过 200kbps'},
                         '码率按声音本身算，带大封面的小码率 MP3 不提醒')
        self.assertEqual([report[k] for k in checkup.PROBLEMS], [[], [], [], []], '格式只提醒，不算没通过')
        self.assertEqual(dict(self.run_checkup({**rates, '小码率.mp3': None})['格式'])['环境/水/小码率.mp3'], '读不出声音，可能坏了')

    def test_it_only_reports_and_the_exit_code_says_whether_it_passed(self):
        self.put('嗖.m4a')
        before = sorted(p.relative_to(self.lib) for p in self.lib.rglob('*'))
        self.assertEqual(checkup.main(['checkup.py', str(self.lib)]), 1)
        self.assertEqual(sorted(p.relative_to(self.lib) for p in self.lib.rglob('*')), before, '一个文件都不动')
        (self.lib / '嗖.m4a').unlink()
        self.put('转场/快速嗖/嗖.m4a')
        self.assertEqual(checkup.main(['checkup.py', str(self.lib)]), 0)
        self.assertEqual(checkup.main(['checkup.py', str(self.lib / '没有这个')]), 2)

    def test_long_lists_are_cut_short(self):
        for i in range(checkup.SHOWN + 5):
            self.put(f'嗖{i}.m4a')
        text = checkup.render(self.lib, self.run_checkup())
        self.assertIn(f'✗ 位置：{checkup.SHOWN + 5} 处', text)
        self.assertIn('……还有 5 处', text)


if __name__ == '__main__':
    unittest.main()
