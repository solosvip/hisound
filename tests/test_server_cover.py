"""换封面的接口（工单-018）：用临时曲库真的起服务，用 HTTP 去问。只用标准库；要用 macOS 自带的 sips（封面池存副本用它）。"""
import http.client
import json
import unittest

from tests.images import make_png
from tests.test_server import RunningServer

MAX_IMAGE = 30 * 1024 * 1024
WRITES = ('/api/cover/shuffle', '/api/cover/upload', '/api/cover/set')


class CoverCalls(RunningServer):
    def post(self, path, body, headers=None):
        code, _, data = self.call('POST', path, body, {'Origin': self.origin} if headers is None else headers)
        return code, json.loads(data) if data.startswith(b'{') else data

    def upload(self, data, headers=None):
        """像浏览器那样把图片原样传上去。"""
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=10)
        c.request('POST', '/api/cover/upload', body=data, headers={'Origin': self.origin, 'Content-Type': 'image/png'} if headers is None else headers)
        r = c.getresponse()
        body = r.read()
        c.close()
        return r.status, json.loads(body) if body.startswith(b'{') else body

    def listed(self, song_id):
        return {s['id']: s for s in json.loads(self.call('GET', '/api/songs')[2])['songs']}[song_id]

    def own_png(self, name, rgb):
        return make_png(self.tmp / '上传' / name, rgb).read_bytes()

    def copy(self, fp):
        return (self.tmp / 'data' / 'cover-pool' / f'{fp}.jpg').read_bytes()


class CoverChangeServerTest(CoverCalls):
    @classmethod
    def prepare(cls):
        pool = cls.tmp / '封面池'
        for i, rgb in enumerate(((200, 30, 40), (30, 160, 90), (40, 80, 220))):
            make_png(pool / f'{i}.png', rgb)
        (cls.tmp / 'data').mkdir()
        (cls.tmp / 'data' / 'settings.json').write_text(json.dumps({'coverPool': str(pool)}), encoding='utf-8')

    def test_shuffle_previews_and_only_saving_changes_the_cover(self):
        own = (self.lib / '甲' / '封面.jpg').read_bytes()
        before = self.call('GET', '/cover/甲')[2]
        self.assertEqual(self.call('GET', '/thumb/甲')[0], 200)
        thumbs = self.tmp / 'data' / 'cache' / 'thumbs'
        old_thumbs = set(thumbs.glob('*.jpg'))
        code, res = self.post('/api/cover/shuffle', {'id': '甲', 'seen': []})
        self.assertEqual(code, 200, res)
        fp = res['image']
        code, h, preview = self.call('GET', f'/cover-image/{fp}')
        self.assertEqual((code, h['Content-Type'], preview), (200, 'image/jpeg', self.copy(fp)))
        self.assertNotEqual(preview, before, '换一张不会换回现在这张')
        self.assertEqual(self.call('GET', '/cover/甲')[2], before, '只是预览，没保存不换')

        code, res = self.post('/api/cover/set', {'id': '甲', 'image': fp})
        self.assertEqual((code, res['song']['coverKey']), (200, fp), res)
        self.assertEqual(self.listed('甲')['coverKey'], fp, '列表接口带着这张的编号：界面靠它换掉旧的缩略图')
        self.assertEqual(self.call('GET', '/cover/甲')[2], self.copy(fp))
        self.assertFalse(old_thumbs & set(thumbs.glob('*.jpg')), '换了封面，旧那张的缩略图删掉，删歌时不会漏下')
        self.assertEqual(self.call('GET', '/thumb/甲')[0], 200)
        self.assertEqual((self.lib / '甲' / '封面.jpg').read_bytes(), own, '曲库里的封面一个字节都不改')

    def test_own_picture_is_uploaded_then_saved(self):
        code, res = self.upload(self.own_png('我的.png', (9, 99, 199)))
        self.assertEqual(code, 200, res)
        self.assertEqual(self.post('/api/cover/set', {'id': '乙', 'image': res['image']})[0], 200)
        self.assertEqual(self.call('GET', '/cover/乙')[2], self.copy(res['image']))

    def test_not_an_image_or_too_big_is_refused(self):
        code, res = self.upload(b'just text')
        self.assertEqual(code, 415)
        self.assertIn('不是图片', res['error'])
        code, res = self.upload(None, {'Origin': self.origin, 'Content-Length': str(MAX_IMAGE + 1)})   # 只发请求头：服务不读正文就回
        self.assertEqual(code, 413)
        self.assertIn('30 MB', res['error'])
        self.assertEqual(self.upload(b'')[0], 413, '没收到图片')

    def test_only_the_local_page_can_change_covers(self):
        assigned = self.tmp / 'data' / 'cover-pool' / 'assigned.json'
        for sid in ('甲', '乙'):                                   # 先让两首都分好（启动后的预分可能还没跑完），之后分配记录不该再变
            self.call('GET', f'/cover/{sid}')
        before = assigned.read_bytes()
        bad = ({}, {'Origin': 'http://evil.example'}, {'Origin': self.origin, 'Host': 'evil.example:80'})
        for headers in bad:
            with self.subTest(headers=headers):
                self.assertEqual(self.upload(self.own_png('坏.png', (1, 2, 3)), headers)[0], 403)
                for path in WRITES[0], WRITES[2]:
                    self.assertEqual(self.post(path, {'id': '甲', 'image': 'f' * 20}, headers)[0], 403)
        self.assertEqual(assigned.read_bytes(), before)

    def test_unknown_song_or_picture_is_refused(self):
        self.assertEqual(self.post('/api/cover/shuffle', {'id': '../甲'})[0], 404)
        code, res = self.post('/api/cover/set', {'id': '甲', 'image': '../assigned'})
        self.assertEqual(code, 409)
        self.assertIn('找不到', res['error'])
        self.assertEqual(self.call('GET', '/cover-image/../assigned.json')[0], 404)
        self.assertEqual(self.call('GET', '/cover-image/' + 'f' * 20)[0], 404)


class ChosenCoverWithoutPoolServerTest(CoverCalls):
    """没开封面池：没有「换一张」，但自己的图照样能换，换了就显示。"""

    def test_own_picture_works_and_shuffle_says_why_not(self):
        code, res = self.post('/api/cover/shuffle', {'id': '乙'})
        self.assertEqual(code, 409)
        self.assertIn('没开封面池', res['error'])
        self.assertFalse(self.listed('乙')['hasCover'])
        code, res = self.upload(self.own_png('我的.png', (9, 99, 199)))
        self.assertEqual(code, 200, res)
        self.assertEqual(self.post('/api/cover/set', {'id': '乙', 'image': res['image']})[0], 200)
        song = self.listed('乙')
        self.assertEqual((song['hasCover'], song['coverKey']), (True, res['image']))
        self.assertEqual(self.call('GET', '/cover/乙')[2], self.copy(res['image']))


if __name__ == '__main__':
    unittest.main()
