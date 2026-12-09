"""情绪接口（工单-008）：用临时曲库真的起服务，用 HTTP 去问。只用标准库。"""
import json
import unittest

from tests.test_server import RunningServer


class MoodServerTest(RunningServer):
    def act(self, body, headers=None):
        code, _, data = self.call('POST', '/api/moods', body, {'Origin': self.origin} if headers is None else headers)
        return code, json.loads(data) if data.startswith(b'{') else data

    def listing(self):
        return json.loads(self.call('GET', '/api/songs')[2])

    def test_moods_come_with_the_library(self):
        code, res = self.act({'action': 'create', 'name': '治愈'})
        self.assertEqual(code, 200)
        mid = res['mood']['id']
        self.act({'action': 'put', 'mood': mid, 'ids': ['甲']})
        lib = self.listing()
        self.assertIn({'id': mid, 'name': '治愈', 'color': res['mood']['color']}, lib['moods'])
        by_id = {s['id']: s for s in lib['songs']}
        self.assertEqual((by_id['甲']['moods'], by_id['乙']['moods']), ([mid], []))
        self.act({'action': 'remove', 'mood': mid})

    def test_rename_take_and_remove(self):
        mid = self.act({'action': 'create', 'name': '热血'})[1]['mood']['id']
        self.act({'action': 'put', 'mood': mid, 'ids': ['甲', '乙']})
        self.assertEqual(self.act({'action': 'rename', 'mood': mid, 'name': '燃'})[0], 200)
        code, res = self.act({'action': 'take', 'mood': mid, 'ids': ['乙']})
        self.assertEqual((code, res['songs'].get('乙'), res['songs'].get('甲')), (200, None, [mid]))
        self.assertIn('燃', [m['name'] for m in self.listing()['moods']])
        self.act({'action': 'remove', 'mood': mid})
        self.assertNotIn(mid, [m['id'] for m in self.listing()['moods']])
        self.assertEqual({s['id']: s['moods'] for s in self.listing()['songs']}['甲'], [])

    def test_kept_in_hisound_data_not_in_the_library(self):
        mid = self.act({'action': 'create', 'name': '悬疑'})[1]['mood']['id']
        self.act({'action': 'put', 'mood': mid, 'ids': ['甲']})
        saved = json.loads((self.tmp / 'data' / 'moods.json').read_text(encoding='utf-8'))
        self.assertEqual(saved['songs']['甲'], [mid])
        self.assertNotIn('情绪', (self.lib / '甲' / '歌曲详情.json').read_text(encoding='utf-8'), '曲库的详情不动')
        self.act({'action': 'remove', 'mood': mid})

    def test_only_the_local_page_can_change_moods(self):
        for headers in ({}, {'Origin': 'http://evil.example'}, {'Origin': self.origin, 'Host': 'evil.example'}):
            with self.subTest(headers=headers):
                self.assertEqual(self.act({'action': 'create', 'name': '坏'}, headers)[0], 403)
        self.assertNotIn('坏', [m['name'] for m in self.listing()['moods']])

    def test_duplicate_name_is_refused_with_a_reason(self):
        mid = self.act({'action': 'create', 'name': '欢快'})[1]['mood']['id']
        self.assertEqual(self.act({'action': 'create', 'name': '欢快'}), (409, {'ok': False, 'error': '已经有叫「欢快」的情绪了'}))
        self.act({'action': 'remove', 'mood': mid})

    def test_deleting_a_song_takes_it_out_of_its_moods(self):
        d = self.lib / '要删的歌'
        d.mkdir()
        (d / 'x.m4a').write_bytes(b'2' * 1024)
        (d / '歌曲详情.json').write_text(json.dumps({'歌名': '要删的歌', '音频文件': 'x.m4a'}, ensure_ascii=False), encoding='utf-8')
        mid = self.act({'action': 'create', 'name': '待删'})[1]['mood']['id']
        self.act({'action': 'put', 'mood': mid, 'ids': ['要删的歌', '甲']})
        self.assertEqual(self.call('POST', '/api/delete', {'ids': ['要删的歌']}, {'Origin': self.origin})[0], 200)
        saved = json.loads((self.tmp / 'data' / 'moods.json').read_text(encoding='utf-8'))
        self.assertEqual((saved['songs'].get('要删的歌'), saved['songs'].get('甲')), (None, [mid]))
        self.act({'action': 'remove', 'mood': mid})


if __name__ == '__main__':
    unittest.main()
