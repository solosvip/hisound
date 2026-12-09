"""认歌（server/recognizer.py，工单-019）：不联网。取指纹换成假的，发请求换成按顺序回话的假「网」，时间换成假钟，
测的是：认出来带回什么、没认出来、被限速等多久、被拒和断网怎么说、两次请求至少隔 5 秒。"""
import hashlib
import io
import json
import os
import struct
import sys
import tempfile
import unittest
import urllib.error
import zlib
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'server'))
import recognizer  # noqa: E402
from recognizer import FakeShazam, RecognizeError, Refused, Shazam, check_signature, cover_kind, parse_track  # noqa: E402

PNG = b'\x89PNG\r\n\x1a\n' + b'0' * 32
FOUND = {'matches': [{'id': '1'}], 'track': {
    'key': '4242', 'title': '晚风', 'subtitle': '林间小屋', 'url': 'https://www.shazam.com/track/4242/wan-feng',
    'genres': {'primary': '流行'}, 'images': {'coverarthq': 'https://img.example/cover.png'},
    'sections': [{'type': 'SONG', 'metadata': [{'title': 'Album', 'text': '远行'}, {'title': 'Released', 'text': '2021'},
                                               {'title': 'Label', 'text': '某唱片'}]}]}}


def signature(body: bytes = b'x' * 16) -> bytes:
    """一段像 shazam 命令写出来的指纹：开头 8025feca，第 4～8 字节是后面内容的校验码，第 8～12 字节是长度减 48。"""
    sig = bytearray(bytes.fromhex('8025feca') + b'\0' * 44 + body)
    struct.pack_into('<I', sig, 8, len(body))
    struct.pack_into('<I', sig, 4, zlib.crc32(bytes(sig[8:])))
    return bytes(sig)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def http_error(code, retry_after=None):
    return urllib.error.HTTPError('https://amp.shazam.com/', code, 'x', {'Retry-After': retry_after} if retry_after else {}, None)


class FakeNet:
    """按顺序回话：每一项是要回的内容（dict 回 JSON、bytes 原样回）或要抛的错。记下问了哪些地址。"""

    def __init__(self, *answers):
        self.answers, self.asked = list(answers), []

    def __call__(self, request, timeout=None):
        self.asked.append(request.full_url)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return io.BytesIO(json.dumps(answer).encode() if isinstance(answer, dict) else answer)


class FakeClock:
    def __init__(self):
        self.now, self.slept = 1000.0, []

    def sleep(self, seconds):
        self.slept.append(round(seconds, 2))
        self.now += seconds

    def __call__(self):
        return self.now


def shazam(net, clock=None):
    clock = clock or FakeClock()
    s = Shazam(opener=net, sleep=clock.sleep, clock=clock)
    s._signature = lambda path, offset, sample: signature()       # 不跑 macOS 的 shazam 命令
    return s, clock


class SignatureTest(unittest.TestCase):
    def test_takes_the_signature_out_of_the_file_and_checks_it(self):
        sig = signature()
        self.assertEqual(check_signature(b'header' + sig), sig)

    def test_a_damaged_or_missing_signature_is_refused(self):
        sig = bytearray(signature())
        sig[-1] ^= 1
        for raw in (bytes(sig), signature()[:-1], b'nothing here'):
            with self.subTest(raw=raw[:12]), self.assertRaisesRegex(RecognizeError, '指纹不完整'):
                check_signature(raw)


class ParseTest(unittest.TestCase):
    def test_a_match_brings_title_artist_album_and_more(self):
        self.assertEqual(parse_track(FOUND), {
            'title': '晚风', 'artist': '林间小屋', 'album': '远行', 'date': '2021', 'label': '某唱片', 'genre': '流行',
            'url': 'https://www.shazam.com/track/4242/wan-feng', 'key': '4242', 'cover_url': 'https://img.example/cover.png'})

    def test_no_match_is_none(self):
        for result in ({'matches': []}, {'matches': [{}], 'track': {}}, {'matches': [{}], 'track': {'key': '1'}}):
            with self.subTest(result=result):
                self.assertIsNone(parse_track(result))

    def test_a_song_page_not_on_shazam_is_replaced_by_its_own_page(self):
        track = dict(FOUND['track'], url='https://evil.example/')
        self.assertEqual(parse_track({'matches': [{}], 'track': track})['url'], 'https://www.shazam.com/track/4242')

    def test_cover_kinds(self):
        self.assertEqual(cover_kind(b'\xff\xd8\xff\xe0'), '.jpg')
        self.assertEqual(cover_kind(PNG), '.png')
        self.assertEqual(cover_kind(b'RIFF1234WEBPVP8'), '.webp')
        self.assertIsNone(cover_kind(b'<html>'))


class ShazamTest(unittest.TestCase):
    def test_found_brings_the_cover_and_how_it_was_found(self):
        net = FakeNet(FOUND, PNG)
        s, _ = shazam(net)
        track = s.recognize(Path('a.mp3'), 200)
        self.assertEqual((track['title'], track['artist'], track['album']), ('晚风', '林间小屋', '远行'))
        self.assertEqual(track['cover'], (PNG, '.png'))
        self.assertEqual(track['attempt'], {'起点秒数': 94.0, '片段秒数': 12, '歌曲编号': '4242', '歌名': '晚风', '歌手': '林间小屋'},
                         '取中间 12 秒')
        self.assertTrue(net.asked[0].startswith('https://amp.shazam.com/discovery/v5/'))
        self.assertEqual(net.asked[1], 'https://img.example/cover.png')

    def test_not_found_is_none_and_asks_nothing_more(self):
        net = FakeNet({'matches': []})
        s, _ = shazam(net)
        self.assertIsNone(s.recognize(Path('a.mp3'), 30))
        self.assertEqual(len(net.asked), 1)

    def test_a_cover_that_cannot_be_downloaded_or_is_not_an_image_just_means_no_cover(self):
        for answer in (urllib.error.URLError('down'), b'<html>not an image</html>'):
            with self.subTest(answer=answer):
                s, _ = shazam(FakeNet(FOUND, answer))
                self.assertIsNone(s.recognize(Path('a.mp3'), 30)['cover'])

    def test_requests_are_at_least_five_seconds_apart(self):
        net = FakeNet({'matches': []}, {'matches': []})
        s, clock = shazam(net)
        s.recognize(Path('a.mp3'), 30)
        clock.now += 1
        s.recognize(Path('b.mp3'), 30)
        self.assertEqual(clock.slept, [0, 4.0])

    def test_rate_limited_waits_as_told_then_tries_again(self):
        net = FakeNet(http_error(429, '90'), {'matches': []})
        s, clock = shazam(net)
        self.assertIsNone(s.recognize(Path('a.mp3'), 30))
        self.assertIn(90.0, clock.slept, '按它说的等 90 秒')
        self.assertEqual(len(net.asked), 2)

    def test_rate_limited_three_times_or_asked_to_wait_too_long_is_refused(self):
        for answers in ([http_error(429)] * 3, [http_error(429, '3600')]):
            with self.subTest(n=len(answers)):
                s, _ = shazam(FakeNet(*answers))
                with self.assertRaises(Refused):
                    s.recognize(Path('a.mp3'), 30)

    def test_forbidden_is_refused_other_errors_say_why(self):
        s, _ = shazam(FakeNet(http_error(403)))
        with self.assertRaisesRegex(Refused, '拒绝'):
            s.recognize(Path('a.mp3'), 30)
        s, _ = shazam(FakeNet(http_error(500)))
        with self.assertRaisesRegex(RecognizeError, '500'):
            s.recognize(Path('a.mp3'), 30)
        s, _ = shazam(FakeNet(urllib.error.URLError('no network')))
        with self.assertRaisesRegex(RecognizeError, '连不上识别服务'):
            s.recognize(Path('a.mp3'), 30)

    def test_without_the_shazam_command_it_says_so(self):
        with mock.patch.object(recognizer, 'SHAZAM_CLI', '/nonexistent/shazam'):
            with self.assertRaisesRegex(RecognizeError, 'shazam 命令'):
                Shazam(opener=FakeNet())._signature(Path('a.mp3'), 0, 12)


class FakeShazamTest(unittest.TestCase):
    def test_tests_use_the_table_not_the_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            song, other, refused = Path(tmp, 'a.mp3'), Path(tmp, 'b.mp3'), Path(tmp, 'c.mp3')
            song.write_bytes(b'song')
            other.write_bytes(b'other')
            refused.write_bytes(b'refused')
            table = Path(tmp, 'table.json')
            table.write_text(json.dumps({digest(song): {'title': '晚风', 'artist': '林间小屋', 'dur': 61}, digest(refused): 'refuse'}))
            with mock.patch.dict(os.environ, {'HISOUND_FAKE_SHAZAM': str(table)}):
                fake = recognizer.pick()
            self.assertIsInstance(fake, FakeShazam)
            self.assertEqual(fake.duration(song), 61)
            self.assertEqual(fake.recognize(song, 61)['title'], '晚风')
            self.assertIsNone(fake.recognize(other, 180))
            with self.assertRaises(Refused):
                fake.recognize(refused, 180)
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertIsInstance(recognizer.pick(), Shazam)


if __name__ == '__main__':
    unittest.main()
