"""新音效转格式（scripts/sfx/convert.py，规格-06、工单-030）：哪些要转、哪些不用转、哪些不管；转出来核对不过就换高一档，
最高档也不行就留原文件；转好了才换上、原文件才进废纸篓；旁边有同名的不覆盖。编码和测量用假的，不用 ffmpeg；
最后一条用真的 ffmpeg 转一个（检查机上没装 ffmpeg 时跳过，和波形测试一样）。"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'server'))
sys.path.insert(0, str(ROOT / 'scripts' / 'sfx'))
import convert  # noqa: E402

LOUD = {'dur': 2.0, 'lufs': -20.0, 'peak': -3.0, 'errors': []}


def has_aac_at():
    if not shutil.which('ffmpeg') or not shutil.which('ffprobe'):
        return False
    return 'aac_at' in subprocess.run(['ffmpeg', '-hide_banner', '-encoders'], capture_output=True, text=True).stdout


class ConvertTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix='hisound-convert-'))
        self.addCleanup(shutil.rmtree, self.dir)
        self.trashed = []

    def put(self, name, size=1000):
        f = self.dir / name
        f.write_bytes(b'x' * size)
        return f

    def info(self, codec='pcm_s16le', kbps=1411, rate=44100, ch=2, dur=1.0):
        return {'codec': codec, 'rate': rate, 'ch': ch, 'dur': dur, 'kbps': kbps}

    def test_what_gets_converted_kept_or_left_alone(self):
        cases = [
            ('嗖.wav', 176_400, self.info(), 'convert'),
            ('小.mp3', 16_000, self.info('mp3', 128), 'keep'),            # 128kbps 的 MP3 不重压
            ('大.mp3', 40_000, self.info('mp3', 320), 'convert'),         # 320kbps 的重压
            ('带封面.mp3', 1_000_000, self.info('mp3', 64), 'keep'),      # 文件大是因为带了封面：按声音本身的码率算
            ('已经好了.m4a', 40_000, self.info('aac', 320), 'keep'),      # AAC 的 .m4a 码率再高也不重压
            ('无损.m4a', 100_000, self.info('alac', 900), 'convert'),
            ('片头.mp4', 50_000, self.info('aac', 128), 'convert'),       # 视频取出声音
            ('没声音.mov', 50_000, None, 'skip'),
            ('坏了.wav', 100, None, 'skip'),
            ('说明.txt', 100, None, 'skip'),
        ]
        for name, size, info, act in cases:
            with self.subTest(name=name):
                self.assertEqual(convert.decide(self.put(name, size), info)['act'], act)
        self.assertEqual(convert.decide(self.put('片头.mp4'), self.info('aac', 128))['why'], '视频：取出声音')
        self.assertEqual(convert.decide(self.put('没声音.mov'), None)['why'], '视频里没有声音')

    def test_sample_rates_and_channels_follow_the_standard(self):
        self.assertEqual([convert.out_rate(r) for r in (96000, 48000, 44100, 22050, 37800, 7000)], [48000, None, None, None, 44100, 8000])
        self.assertIsNone(convert.pan_for(2))
        self.assertEqual(convert.pan_for(6), 'aformat=channel_layouts=stereo')
        self.assertEqual(convert.pan_for(4), 'pan=stereo|c0=1.0*c0+0.7071*c2|c1=1.0*c1+0.7071*c3', '四声道：同侧前路 + 0.707×后路')
        d = convert.decide(self.put('环绕.wav', 800_000), self.info(rate=96000, ch=4))
        self.assertEqual((d['rate'], d['pan']), (48000, convert.pan_for(4)))

    def test_four_channels_that_would_clip_are_turned_down_to_minus_one_db(self):
        f = self.put('环绕.wav', 800_000)
        loud = convert.plan_one(f, probe=lambda _: self.info(ch=4), measure=lambda *_: {**LOUD, 'peak': 2.0})
        self.assertEqual(loud['pan'], convert.pan_for(4, 10 ** (-3.0 / 20)), '合成后峰值 +2dB：整体压低 3dB')
        quiet = convert.plan_one(f, probe=lambda _: self.info(ch=4), measure=lambda *_: {**LOUD, 'peak': -6.0})
        self.assertEqual(quiet['pan'], convert.pan_for(4))

    def fake(self, gaps, encode_ok=True, drift=0.0, lufs=-20.0):
        """假的编码和测量：gaps 是每一档转出来和原来的响度差（按 q5、q2、q0）。"""
        def encode(src, d, q, out):
            if encode_ok:
                out.write_bytes(q.encode())
            return encode_ok

        def measure(f, pre=None):
            if not f.name.endswith('.converting'):
                return {**LOUD, 'lufs': lufs}
            q = f.read_text()
            gap = gaps[convert.QUALITIES.index(q)]
            if lufs is None:
                return {**LOUD, 'lufs': None, 'peak': LOUD['peak'] - gap, 'dur': 2.0 + drift}
            return {**LOUD, 'lufs': lufs - gap, 'dur': 2.0 + drift}
        return {'encode': encode, 'measure': measure, 'trash': self.trashed.append}

    def plan(self):
        return {'act': 'convert', 'rate': None, 'pan': None, 'ch': 2}

    def test_the_first_quality_that_sounds_the_same_is_used_and_the_original_goes_to_the_trash(self):
        f = self.put('嗖.wav')
        os.utime(f, (1_700_000_000, 1_700_000_000))
        r = convert.convert_one(f, self.plan(), **self.fake([0.1, 0.1, 0.1]))
        self.assertEqual((r['result'], r['q'], r['to']), ('converted', '5', '嗖.m4a'))
        self.assertEqual(self.trashed, [f])
        self.assertEqual(int((self.dir / '嗖.m4a').stat().st_mtime), 1_700_000_000, '保留原来的修改时间')
        self.assertEqual([p.name for p in self.dir.iterdir() if p.name.startswith('.')], [], '临时文件不留')

    def test_bright_sounds_step_up_to_a_higher_quality(self):
        r = convert.convert_one(self.put('钹.wav'), self.plan(), **self.fake([0.6, 0.2, 0.1]))
        self.assertEqual((r['result'], r['q']), ('converted', '2'))
        self.assertEqual((self.dir / '钹.m4a').read_text(), '2')

    def test_the_highest_quality_is_used_when_it_is_within_one_db(self):
        r = convert.convert_one(self.put('金属.wav'), self.plan(), **self.fake([2.0, 1.5, 0.8]))
        self.assertEqual((r['result'], r['q']), ('converted', '0'))

    def test_the_original_is_kept_when_even_the_highest_quality_sounds_different(self):
        for name, fake in [('吱嘎.wav', self.fake([3.0, 2.5, 2.0])), ('编不出.wav', self.fake([0, 0, 0], encode_ok=False)),
                           ('变长了.wav', self.fake([0, 0, 0], drift=0.2))]:
            with self.subTest(name=name):
                f = self.put(name)
                r = convert.convert_one(f, self.plan(), **fake)
                self.assertEqual(r['result'], 'kept')
                self.assertTrue(f.is_file())
                self.assertFalse(f.with_suffix('.m4a').exists())
        self.assertEqual(self.trashed, [], '原文件都没进废纸篓')
        self.assertEqual([p.name for p in self.dir.iterdir() if p.name.startswith('.')], [], '临时文件不留')

    def test_near_silent_sounds_are_compared_by_peak(self):
        self.assertEqual(convert.convert_one(self.put('底噪.wav'), self.plan(), **self.fake([0.8, 0.8, 0.8], lufs=None))['q'], '5')
        self.assertEqual(convert.convert_one(self.put('底噪2.wav'), self.plan(), **self.fake([2.0, 2.0, 1.4], lufs=None))['q'], '0')

    def test_an_m4a_next_to_it_is_not_overwritten(self):
        self.put('嗖.m4a', 7)
        r = convert.convert_one(self.put('嗖.wav'), self.plan(), **self.fake([0.1, 0.1, 0.1]))
        self.assertEqual(r['to'], '嗖（wav）.m4a')
        self.assertEqual((self.dir / '嗖.m4a').read_bytes(), b'x' * 7)

    def test_without_do_nothing_changes(self):
        lib = self.dir / 'lib'
        (lib / '待整理').mkdir(parents=True)
        (lib / '待整理' / '说明.txt').write_text('readme')
        self.assertEqual(convert.main(['convert.py', str(lib)]), 0)
        self.assertEqual(convert.main(['convert.py']), 2)
        self.assertEqual([p.name for p in (lib / '待整理').iterdir()], ['说明.txt'])

    @unittest.skipUnless(has_aac_at(), '需要带 aac_at 的 ffmpeg（检查机上没装，跳过）')
    def test_a_real_conversion_comes_out_as_stereo_aac_at_48khz_with_the_same_length(self):
        src = self.dir / '真的.wav'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=frequency=440:duration=1.5:sample_rate=96000',
                        '-af', 'pan=quad|c0=c0|c1=c0|c2=c0|c3=c0', '-c:a', 'pcm_s16le', str(src)], check=True)
        d = convert.plan_one(src)
        self.assertEqual((d['act'], d['rate']), ('convert', 48000))
        r = convert.convert_one(src, d, trash=self.trashed.append)
        self.assertEqual(r['result'], 'converted')
        out = convert.probe(self.dir / '真的.m4a')
        self.assertEqual((out['codec'], out['rate'], out['ch']), ('aac', 48000, 2))
        self.assertAlmostEqual(out['dur'], 1.5, delta=0.05)


if __name__ == '__main__':
    unittest.main()
