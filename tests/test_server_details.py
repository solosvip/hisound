"""改详情的接口（工单-017）：用临时曲库真的起服务，用 HTTP 去问。只用标准库。"""
import json
import unittest

from tests.test_server import RunningServer


class DetailsServerTest(RunningServer):
    def post(self, path, body, headers=None):
        code, _, data = self.call('POST', path, body, {'Origin': self.origin} if headers is None else headers)
        return code, json.loads(data) if data.startswith(b'{') else data

    def listed(self, song_id):
        return {s['id']: s for s in json.loads(self.call('GET', '/api/songs')[2])['songs']}[song_id]

    def info(self):
        return (self.lib / '甲' / '歌曲详情.json').read_bytes()

    def test_edit_shows_up_at_once_and_restore_brings_back_the_original(self):
        original = self.info()
        code, res = self.post('/api/details', {'id': '甲', 'title': ' 甲（现场版） ', 'artist': '新歌手', 'album': ''})
        self.assertEqual(code, 200, res)
        self.assertEqual((res['song']['title'], res['song']['artist'], res['song']['album'], res['edited']), ('甲（现场版）', '新歌手', '', True))
        self.assertEqual((self.listed('甲')['title'], self.listed('甲')['artist']), ('甲（现场版）', '新歌手'), '列表接口马上是新的')
        detail = json.loads(self.call('GET', '/api/details/甲')[2])
        self.assertEqual(detail, {'edited': True, 'how': 'Shazam'})
        self.assertNotIn('how', self.listed('甲'), '识别依据原文只在详情接口里给')

        code, res = self.post('/api/details/restore', {'id': '甲'})
        self.assertEqual((code, res['song']['title'], res['edited']), (200, '甲', False))
        self.assertEqual(self.info(), original, '恢复成原样，一个字节都不差')
        self.assertEqual(self.listed('甲')['title'], '甲')

    def test_only_the_local_page_can_edit_or_restore(self):
        original = self.info()
        for path in ('/api/details', '/api/details/restore'):
            for headers in ({}, {'Origin': 'http://evil.example'}, {'Origin': self.origin, 'Host': 'evil.example:80'}):
                with self.subTest(path=path, headers=headers):
                    code, _ = self.post(path, {'id': '甲', 'title': '被改了'}, headers)
                    self.assertEqual(code, 403)
        self.assertEqual(self.info(), original)

    def test_empty_title_is_refused_with_a_reason(self):
        original = self.info()
        code, res = self.post('/api/details', {'id': '甲', 'title': '   '})
        self.assertEqual(code, 409)
        self.assertIn('歌名', res['error'])
        self.assertEqual(self.info(), original)

    def test_restore_without_an_edit_is_refused(self):
        code, res = self.post('/api/details/restore', {'id': '乙'})
        self.assertEqual(code, 409)
        self.assertIn('没改过', res['error'])

    def test_source_falls_back_to_a_plain_description(self):
        self.assertEqual(json.loads(self.call('GET', '/api/details/乙')[2])['how'], 'Shazam 声音指纹', '乙的详情没写识别方式')

    def test_unknown_song_is_404(self):
        self.assertEqual(self.post('/api/details', {'id': '../甲', 'title': '新'})[0], 404)
        self.assertEqual(self.call('GET', '/api/details/没有这首')[0], 404)


class DeleteEditedSongTest(RunningServer):
    def test_deleting_a_song_removes_its_backups(self):
        headers = {'Origin': self.origin}
        self.assertEqual(self.call('POST', '/api/details', {'id': '乙', 'title': '乙二'}, headers)[0], 200)
        backups = self.tmp / 'data' / 'backups' / '乙'
        self.assertTrue(any(backups.glob('*.json')), '改之前存了备份')
        self.assertEqual(self.call('POST', '/api/delete', {'ids': ['乙']}, headers)[0], 200)
        self.assertFalse(backups.exists(), '真删除：备份一起删掉')


if __name__ == '__main__':
    unittest.main()
