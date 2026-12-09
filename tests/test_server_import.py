"""添加音乐的接口（工单-019、020）：用临时曲库真的起服务，用 HTTP 去问。认歌用查表的假识别（不联网），
剪映缓存换成临时文件夹（本机设置 jianyingMusic）。"""
import base64
import hashlib
import http.client
import json
import shutil
import time
import unittest
from urllib.parse import quote

from tests.test_server import RunningServer

PNG = b'\x89PNG\r\n\x1a\n' + b'0' * 32
WRITES = ('/api/import/upload?name=a.mp3', '/api/import/jianying', '/api/import/add', '/api/import/clear')


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class ImportServerTest(RunningServer):
    @classmethod
    def prepare(cls):
        (cls.tmp / 'data').mkdir()
        cls.jianying = cls.tmp / '剪映缓存'
        cls.jianying.mkdir()
        (cls.jianying / '9f8e7d6c5b4a.mp3').write_bytes(b'jianying-song')
        shutil.copy(cls.lib / '甲' / 'a.m4a', cls.jianying / 'same.m4a')            # 曲库里已经有的「甲」，换了个名字
        (cls.tmp / 'data' / 'settings.json').write_text(json.dumps({'jianyingMusic': str(cls.jianying)}))
        table = {sha(b'dropped-song'): {'title': '晚风', 'artist': '林间小屋', 'album': '远行', 'cover': base64.b64encode(PNG).decode(), 'dur': 200},
                 sha(b'jianying-song'): {'title': '山海', 'artist': '林夕岚', 'dur': 180}}
        (cls.tmp / 'fake-shazam.json').write_text(json.dumps(table, ensure_ascii=False))

    def setUp(self):
        self.post('/api/import/clear', {})

    def post(self, path, body, headers=None):
        code, _, data = self.call('POST', path, body, {'Origin': self.origin} if headers is None else headers)
        return code, json.loads(data) if data.startswith(b'{') else data

    def upload(self, name, data, headers=None):
        """像浏览器那样把文件原样传上去，文件名在地址里。"""
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=10)
        c.request('POST', f'/api/import/upload?name={quote(name)}', body=data,
                  headers={'Origin': self.origin, 'Content-Type': 'application/octet-stream'} if headers is None else headers)
        r = c.getresponse()
        body = r.read()
        c.close()
        return r.status, json.loads(body) if body.startswith(b'{') else body

    def settled(self):
        deadline = time.monotonic() + 10
        while True:
            jobs = json.loads(self.call('GET', '/api/import')[2])['jobs']
            if not any(j['state'] in ('waiting', 'identifying') for j in jobs):
                return jobs
            self.assertLess(time.monotonic(), deadline, f'10 秒没认完：{jobs}')
            time.sleep(0.05)

    def listed(self):
        return {s['id']: s for s in json.loads(self.call('GET', '/api/songs')[2])['songs']}

    def test_writes_need_this_page_as_origin_and_this_host(self):
        for path in WRITES:
            for headers in ({}, {'Origin': 'http://evil.example'}, {'Origin': self.origin, 'Host': 'evil.example'}):
                with self.subTest(path=path, headers=headers):
                    code = self.upload('a.mp3', b'x', headers)[0] if 'upload' in path else self.post(path, {}, headers)[0]
                    self.assertEqual(code, 403)
        self.assertEqual(json.loads(self.call('GET', '/api/import')[2])['jobs'], [])

    def test_drop_a_file_it_is_identified_and_added_to_the_library(self):
        code, res = self.upload('下载的歌.mp3', b'dropped-song')
        self.assertEqual((code, res['job']['state'], res['job']['name']), (200, 'waiting', '下载的歌.mp3'))
        [job] = self.settled()
        self.assertEqual((job['state'], job['title'], job['artist'], job['hasCover']), ('found', '晚风', '林间小屋', True))
        code, headers, data = self.call('GET', f'/api/import/cover/{job["id"]}')
        self.assertEqual((code, headers['Content-Type'], data), (200, 'image/png', PNG))
        code, _, data = self.call('GET', f'/api/import/audio/{job["id"]}')
        self.assertEqual((code, data), (200, b'dropped-song'), '加进去之前能试听')
        code, res = self.post('/api/import/add', {'items': [{'id': job['id']}]})
        self.assertEqual((code, res['added'], res['notes']), (200, ['晚风'], {}))
        song = self.listed()['晚风']
        self.assertEqual((song['artist'], song['album'], song['src'], song['hasCover']), ('林间小屋', '远行', 'Shazam', True))
        how = json.loads(self.call('GET', '/api/details/晚风')[2])['how']
        self.assertIn('在 hiSound 里添加', how)
        self.assertEqual(self.call('GET', f'/api/import/audio/{job["id"]}')[0], 404, '加进曲库后不再从待添加里放')

    def test_not_audio_or_too_big_is_refused_right_away(self):
        code, res = self.upload('说明.txt', b'hello')
        self.assertEqual(code, 409)
        self.assertIn('不是音频文件', res['error'])
        too_big = {'Origin': self.origin, 'Content-Length': str(1024 ** 3 + 1)}         # 只发请求头：服务不读内容就回
        code, res = self.upload('大.mp3', None, too_big)
        self.assertEqual((code, res['error']), (409, '文件太大了，最多 1 GB'))
        self.assertEqual(json.loads(self.call('GET', '/api/import')[2])['jobs'], [])

    def test_jianying_lists_new_songs_and_unknown_ones_take_what_you_typed(self):
        code, res = self.post('/api/import/jianying', {})
        self.assertEqual((code, res['found'], [j['name'] for j in res['jobs']]), (200, 1, ['9f8e7d6c5b4a.mp3']),
                         '曲库里已经有的「甲」不列')
        self.upload('不知道.mp3', b'unknown-song')
        found, unknown = self.settled()
        self.assertEqual((found['title'], unknown['state']), ('山海', 'unknown'))
        code, res = self.post('/api/import/add', {'items': [{'id': found['id']}, {'id': unknown['id'], 'title': '雨后', 'artist': '我'}]})
        self.assertEqual((code, sorted(res['added'])), (200, ['山海', '雨后']))
        self.assertTrue((self.jianying / '9f8e7d6c5b4a.mp3').is_file(), '剪映缓存里的原文件不动')
        songs = self.listed()
        self.assertEqual((songs['雨后']['artist'], songs['雨后']['src']), ('我', '手动确认'))
        self.assertEqual(self.post('/api/import/jianying', {})[1]['found'], 0, '加过的不再列')

    def test_adding_nothing_that_is_waiting_says_why(self):
        code, res = self.post('/api/import/add', {'items': [{'id': 'nope'}]})
        self.assertEqual((code, res['added']), (409, []))
        self.assertEqual(res['error'], '这一首不在待添加里了')


if __name__ == '__main__':
    unittest.main()
