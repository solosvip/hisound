"""音效库的接口（工单-021、026、029）：用临时曲库和临时音效库（本机设置 sfxLibrary）真的起服务，用 HTTP 去问。
音效的列表（带分类表）、试听（能只要一段）、波形、星标和歌共用一张表、永久删除只删那一个文件、换音效库；写接口照样只认这一页。"""
import json
import shutil
import unittest
from pathlib import Path
from urllib.parse import quote

from tests.test_server import RunningServer
from tests.test_sfx_library import make_wav


class SfxServerTest(RunningServer):
    @classmethod
    def prepare(cls):
        cls.sfx = cls.tmp / '我的音效'
        make_wav(cls.sfx / '转场' / '嗖.wav', 0.8)
        make_wav(cls.sfx / '叮.wav', 1.2)
        (cls.tmp / 'data').mkdir()
        (cls.tmp / 'data' / 'settings.json').write_text(json.dumps({'sfxLibrary': str(cls.sfx)}))

    def effects(self):
        code, _, data = self.call('GET', '/api/sfx')
        self.assertEqual(code, 200)
        return json.loads(data)

    def fx(self, name):
        return next(e for e in self.effects()['effects'] if e['name'] == name)

    def test_lists_the_effects_with_their_category_and_length(self):
        got = self.effects()
        self.assertEqual((got['folder'].endswith('/我的音效'), got['exists']), (True, True))     # 在家目录里的写成 ~ 开头
        self.assertEqual(sorted((e['name'], e['category'], e['sub'], e['dur'], e['file']) for e in got['effects']),
                         [('叮', '未分类', '', 1.2, '叮.wav'), ('嗖', '转场', '', 0.8, '嗖.wav')])
        self.assertTrue(all(not k.startswith('_') for e in got['effects'] for k in e), '不把本机路径交给页面')
        self.assertEqual((list(got['order'])[0], got['order']['拟声'][6], got['inbox']), ('转场', '工具', '待整理'), '分类表给页面排左边栏')

    def test_an_effect_plays_from_any_point(self):
        fx = self.fx('嗖')
        whole = (self.sfx / '转场' / '嗖.wav').read_bytes()
        code, headers, data = self.call('GET', f'/audio/{fx["id"]}')
        self.assertEqual((code, headers['Content-Type'], data), (200, 'audio/wav', whole))
        code, headers, data = self.call('GET', f'/audio/{fx["id"]}', headers={'Range': 'bytes=10-19'})
        self.assertEqual((code, headers['Content-Range'], data), (206, f'bytes 10-19/{len(whole)}', whole[10:20]))
        self.assertEqual(self.call('GET', '/audio/fx-0000000000000000')[0], 404)

    @unittest.skipUnless(shutil.which('ffmpeg'), '需要 ffmpeg（波形由它解码；GitHub 的检查机上没装，和歌的波形测试一样跳过）')
    def test_an_effect_has_a_waveform(self):
        code, _, data = self.call('GET', f'/api/peaks/{self.fx("叮")["id"]}')
        peaks = json.loads(data)
        self.assertEqual((code, len(peaks)), (200, 120))

    def test_stars_on_effects_are_kept_with_the_songs_stars(self):
        fx = self.fx('叮')
        code, _, data = self.call('POST', '/api/star', {'ids': [fx['id'], '甲'], 'on': True}, {'Origin': self.origin})
        self.assertEqual(code, 200)
        self.assertEqual(sorted(json.loads(data)['stars']), sorted([fx['id'], '甲']))
        self.assertIn(fx['id'], json.loads(self.call('GET', '/api/songs')[2])['stars'], '刷新页面后星标还在')
        self.call('POST', '/api/star', {'ids': [fx['id'], '甲'], 'on': False}, {'Origin': self.origin})

    def test_writes_on_effects_need_this_page_as_origin(self):
        fx = self.fx('叮')
        for path in ('/api/star', '/api/reveal', '/api/delete'):
            for headers in ({}, {'Origin': 'http://evil.example'}, {'Origin': self.origin, 'Host': 'evil.example'}):
                with self.subTest(path=path, headers=headers):
                    self.assertEqual(self.call('POST', path, {'ids': [fx['id']], 'on': True}, headers)[0], 403)

    def test_details_are_only_for_songs(self):
        self.assertEqual(self.call('POST', '/api/details', {'ids': [self.fx('叮')['id']], 'title': 'x'}, {'Origin': self.origin})[0], 404)
        self.assertTrue((self.sfx / '叮.wav').is_file())

    def test_deleting_an_effect_removes_just_that_file_its_star_and_says_so_in_the_log(self):
        make_wav(self.sfx / '转场' / '要删的.wav', 0.3)
        fx = self.fx('要删的')
        self.call('POST', '/api/star', {'ids': [fx['id']], 'on': True}, {'Origin': self.origin})
        code, _, data = self.call('POST', '/api/delete', {'ids': [fx['id']]}, {'Origin': self.origin})
        self.assertEqual((code, json.loads(data)['deleted']), (200, [fx['id']]))
        self.assertFalse((self.sfx / '转场' / '要删的.wav').exists())
        self.assertTrue((self.sfx / '转场' / '嗖.wav').is_file(), '同一类的别的音效不动')
        self.assertNotIn('要删的', [e['name'] for e in self.effects()['effects']])
        self.assertNotIn(fx['id'], json.loads(self.call('GET', '/api/songs')[2])['stars'])
        self.assertIn('｜音效｜要删的｜转场/要删的.wav', (self.tmp / 'data' / 'deleted.log').read_text(encoding='utf-8'))

    def test_an_effect_that_is_not_there_is_called_an_effect(self):
        code, _, data = self.call('POST', '/api/star', {'ids': ['fx-0000000000000000'], 'on': True}, {'Origin': self.origin})
        self.assertEqual((code, json.loads(data)['error']), (404, '音效库里没有这个音效'))

    def test_the_app_can_ask_where_the_original_files_are(self):
        """Mac App 把歌、音效拖出窗口时拖的是曲库里的原文件（规格-05）：给编号，回完整路径；认不得的编号不回。只认本机这个地址。"""
        fx = self.fx('嗖')
        code, _, data = self.call('GET', f'/api/originals?id={quote("甲")}&id={fx["id"]}&id={quote("没有这首")}')
        paths = {i: str(Path(p).resolve()) for i, p in json.loads(data)['paths'].items()}
        self.assertEqual((code, paths), (200, {'甲': str((self.lib / '甲' / 'a.m4a').resolve()), fx['id']: str((self.sfx / '转场' / '嗖.wav').resolve())}))
        self.assertEqual(Path(json.loads(data)['library']).resolve(), self.lib.resolve(), '也说曲库在哪（App 接上终端里开的服务时用）')
        self.assertEqual(self.call('GET', f'/api/originals?id={quote("甲")}', headers={'Host': f'evil.example:{self.port}'})[0], 403)

    def test_waveforms_are_looked_up_among_effects_too(self):
        self.assertEqual(self.call('GET', '/api/peaks/fx-0000000000000000')[0], 404)
        self.assertNotEqual(self.call('GET', f'/api/peaks/{self.fx("嗖")["id"]}')[0], 404, '找得到这个音效（没有 ffmpeg 时解不出波形，但不是找不到）')


    def test_the_settings_dialog_can_switch_to_another_effects_folder_and_back(self):
        other = self.tmp / '别的音效'
        make_wav(other / '打击' / '咚.wav', 0.3)
        for bad in ({'folder': str(self.tmp / '没有这个')}, {'folder': 'relative/path'}, {'folder': str(self.lib)}, {}):
            with self.subTest(bad=bad):
                self.assertEqual(self.call('POST', '/api/sfx/folder', bad, {'Origin': self.origin})[0], 400)
        self.assertEqual(self.call('POST', '/api/sfx/folder', {'folder': str(other)}, {'Origin': 'http://evil.example'})[0], 403)
        code, _, data = self.call('POST', '/api/sfx/folder', {'folder': str(other)}, {'Origin': self.origin})
        self.assertEqual((code, json.loads(data)['folder'].endswith('/别的音效')), (200, True))
        self.assertEqual([e['name'] for e in self.effects()['effects']], ['咚'], '马上换过去，不用重启')
        saved = json.loads((self.tmp / 'data' / 'settings.json').read_text(encoding='utf-8'))
        self.assertTrue(saved['sfxLibrary'].endswith('/别的音效'), '记进本机设置，下次启动还是它')
        self.call('POST', '/api/sfx/folder', {'folder': str(self.sfx)}, {'Origin': self.origin})
        self.assertIn('嗖', [e['name'] for e in self.effects()['effects']])
        self.assertTrue((other / '打击' / '咚.wav').is_file(), '两个文件夹里的东西都不动')

    def test_revealing_the_effects_folder_needs_this_page_as_origin(self):
        self.assertEqual(self.call('POST', '/api/sfx/reveal-folder', {}, {'Origin': 'http://evil.example'})[0], 403)


class NoSfxFolderTest(RunningServer):
    def test_without_the_folder_the_list_is_empty_and_nothing_is_created(self):
        code, _, data = self.call('GET', '/api/sfx')
        got = json.loads(data)
        self.assertEqual((code, got['exists'], got['effects']), (200, False, []))
        self.assertTrue(got['folder'].endswith('/音效'), '默认是曲库旁边的「音效」（规格-06）')
        self.assertFalse((self.tmp / '音效').exists())
        self.assertEqual(json.loads(self.call('GET', '/api/settings')[2])['sfxLibrary'], got['folder'], '设置框也写这个位置')


if __name__ == '__main__':
    unittest.main()
