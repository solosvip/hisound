"""音效库规范和整理（server/sfx_standard.py、scripts/sfx/organize.py，规格-06、工单-025）：
起名规则拦得住常见的坏名字；整理表查得出漏的、重的、分类不对的；计划里同名的按原顺序加序号、内容一样的只留一个；
真挪时先写整理记录再挪，挪完旧文件夹删掉，能照记录挪回去；计划有问题时一个文件都不动。全在临时文件夹里做。"""
import csv
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'server'))
sys.path.insert(0, str(ROOT / 'scripts' / 'sfx'))
import organize  # noqa: E402
from sfx_standard import INBOX, TAXONOMY, category_rank, name_problems  # noqa: E402


class NameRuleTest(unittest.TestCase):
    def test_good_names_pass(self):
        for name, big in [('湖水 拍岸 近处', '环境'), ('金属链条 掉落', '打击'), ('AK47 单发', '拟声'), ('笑声', '综艺'),
                          ('Blind Ambition 30秒版', '配乐'), ('Thunder Struck', '配乐'), ("Jardin D'Amour", '配乐'), ('Lo-Fi Morning', '配乐'),
                          ('Lucky 13', '配乐'), ('V6引擎点火', '交通')]:
            self.assertEqual(name_problems(name, big), [], name)

    def test_bad_names_are_caught(self):
        for name, big, word in [('笑声 16', '综艺', '序号'), ('嗖 常规 fcp2', '转场', '店铺'), ('湖水 拍岸 Hi', '环境', '版本'),
                                ('湖水 V1', '环境', '版本'), ('鸟鸣 4.0', '环境', '版本'), ('嗖.m4a', '转场', '扩展名'),
                                ('会议室、交谈', '环境', '字符'), ('嗖_快速', '转场', '字符'), ('Wave Lap', '环境', '中文'),
                                ('一' * 21, '环境', '超过'), ('A' * 33, '配乐', '超过'), ('嗖  快速', '转场', '空格'), ('', '转场', '空')]:
            problems = name_problems(name, big)
            self.assertTrue(any(word in p for p in problems), f'{name!r} 应该因为「{word}」不合规则，实际：{problems}')

    def test_categories_sort_by_the_table_then_unknown_then_inbox(self):
        bigs = ['配乐', '自定义', INBOX, '转场', '动物']
        self.assertEqual(sorted(bigs, key=category_rank), ['转场', '动物', '配乐', '自定义', INBOX])
        smalls = ['动作', '另加的', '紧张追逐']
        self.assertEqual(sorted(smalls, key=lambda s: category_rank('配乐', s)), ['紧张追逐', '动作', '另加的'])
        self.assertEqual(list(TAXONOMY)[0], '转场')


def row(src, big, small, name, unsure=False):
    return {'原位置': src, '大类': big, '小类': small, '名字': name, '依据': '文件名', '拿不准': unsure, '备注': ''}


class CheckTableTest(unittest.TestCase):
    def test_reports_repeats_unknown_categories_bad_names_and_gaps(self):
        rows = [row('a/1.wav', '转场', '快速嗖', '嗖 快速'), row('a/1.wav', '转场', '快速嗖', '嗖 快速'),
                row('a/2.wav', '转场', '不存在', '嗖'), row('a/3.wav', '综艺', '笑声', '笑声 3'),
                {'原位置': 'a/4.wav', '大类': '综艺'}, {**row('a/5.wav', '综艺', '笑声', '笑声'), '拿不准': 'no'}]
        found = organize.check_rows(rows, listed=['a/1.wav', 'a/2.wav', 'a/3.wav', 'a/5.wav', 'a/6.wav'])
        text = '\n'.join(f'{w}：{p}' for w, p in found)
        for expect in ['两次', '不在分类表里', '序号', '少了', 'true 或 false', 'a/6.wav：清单里有、整理表里没有', 'a/4.wav：清单里没有']:
            self.assertIn(expect, text)

    def test_clean_table_has_no_problems(self):
        rows = [row('a/1.wav', '转场', '快速嗖', '嗖 快速'), row('a/2.wav', '配乐', '动作', 'Thunder Struck')]
        self.assertEqual(organize.check_rows(rows, listed=['a/1.wav', 'a/2.wav']), [])

    def test_reads_every_jsonl_and_flags_broken_lines(self):
        tmp = Path(tempfile.mkdtemp(prefix='hisound-table-'))
        self.addCleanup(shutil.rmtree, tmp)
        (tmp / '批次-01.jsonl').write_text(json.dumps(row('x.wav', '转场', '上升', '上升 长'), ensure_ascii=False) + '\n不是 JSON\n', encoding='utf-8')
        rows = organize.read_rows(tmp)
        self.assertEqual(len(rows), 2)
        self.assertIn(('批次-01.jsonl:2', '这一行不是 JSON'), organize.check_rows(rows))


class OrganizeTest(unittest.TestCase):
    def setUp(self):
        self.lib = Path(tempfile.mkdtemp(prefix='hisound-organize-')) / '音效'
        self.addCleanup(shutil.rmtree, self.lib.parent)
        self.trashed = []

    def put(self, rel, content=None):
        f = self.lib / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes((content or rel).encode('utf-8'))
        return f

    def trash(self, f):
        self.trashed.append(f.relative_to(self.lib).as_posix())
        f.unlink()

    def test_same_names_get_numbers_in_original_order_and_single_names_stay_bare(self):
        for n in ['笑声10.wav', '笑声2.wav', 'LAUGH1.WAV']:
            self.put(f'7-综艺/4-笑声/{n}')
        self.put('1-转场/快速whoosh/常规woosh8 (fcp2).m4a')
        rows = [row(f'7-综艺/4-笑声/{n}', '综艺', '笑声', '笑声') for n in ['笑声10.wav', '笑声2.wav', 'LAUGH1.WAV']]
        rows.append(row('1-转场/快速whoosh/常规woosh8 (fcp2).m4a', '转场', '快速嗖', '嗖 常规'))
        plan = organize.make_plan(self.lib, rows)
        to = {m['from'].split('/')[-1]: m['to'] for m in plan['moves']}
        self.assertEqual(to['LAUGH1.WAV'], '综艺/笑声/笑声 01.wav')
        self.assertEqual(to['笑声2.wav'], '综艺/笑声/笑声 02.wav')
        self.assertEqual(to['笑声10.wav'], '综艺/笑声/笑声 03.wav')
        self.assertEqual(to['常规woosh8 (fcp2).m4a'], '转场/快速嗖/嗖 常规.m4a')
        self.assertEqual(plan['moves'][0]['to'], '转场/快速嗖/嗖 常规.m4a', '计划按分类表的顺序排')

    def test_identical_files_keep_one_copy_from_the_more_specific_folder(self):
        self.put('环境/海浪声/海鸥.wav', 'same')
        for i in range(3):
            self.put(f'环境/海浪声/浪{i}.wav')
        self.put('动物/海鸥/海鸥飞.wav', 'same')
        rows = [row('环境/海浪声/海鸥.wav', '环境', '水', '海边 海鸥'), row('动物/海鸥/海鸥飞.wav', '动物', '鸟', '海鸥 飞过')]
        rows += [row(f'环境/海浪声/浪{i}.wav', '环境', '水', '海浪') for i in range(3)]
        plan = organize.make_plan(self.lib, rows)
        self.assertEqual(plan['duplicates'], [{'remove': '环境/海浪声/海鸥.wav', 'same_as': '动物/海鸥/海鸥飞.wav'}])
        self.assertNotIn('环境/海浪声/海鸥.wav', [m['from'] for m in plan['moves']])

    def test_new_arrivals_number_after_what_is_already_there(self):
        self.put('综艺/笑声/笑声 01.wav')
        self.put('综艺/笑声/笑声 02.wav')
        self.put(f'{INBOX}/haha.wav')
        plan = organize.make_plan(self.lib, [row(f'{INBOX}/haha.wav', '综艺', '笑声', '笑声')])
        self.assertEqual(plan['moves'][0]['to'], '综艺/笑声/笑声 03.wav')

    def test_apply_writes_the_record_moves_files_trashes_duplicates_and_removes_empty_folders_then_undo_restores(self):
        self.put('1-转场/快速whoosh/常规woosh8 (fcp2).m4a')
        self.put('7-综艺/4-笑声/LAUGH1.wav', 'dup')
        self.put('7-综艺/1-口播/哈哈.wav', 'dup')
        (self.lib / '7-综艺' / '.DS_Store').write_text('x')
        rows = [row('1-转场/快速whoosh/常规woosh8 (fcp2).m4a', '转场', '快速嗖', '嗖 常规'),
                row('7-综艺/4-笑声/LAUGH1.wav', '综艺', '笑声', '笑声'), row('7-综艺/1-口播/哈哈.wav', '综艺', '口播点缀', '哈哈 笑')]
        plan = organize.make_plan(self.lib, rows)
        result = organize.apply_plan(self.lib, plan, source='测试', today='2026-12-10', trash=self.trash)
        self.assertEqual(result['moved'], 2)
        self.assertEqual(len(self.trashed), 1)
        self.assertTrue((self.lib / '转场/快速嗖/嗖 常规.m4a').is_file())
        self.assertFalse((self.lib / '1-转场').exists())
        self.assertFalse((self.lib / '7-综艺').exists(), '只剩 .DS_Store 的旧文件夹也删掉')
        raw = (self.lib / organize.RECORD).read_bytes()
        self.assertTrue(raw.startswith(b'\xef\xbb\xbf'), '整理记录带 BOM，「表格」打开中文不乱')
        with open(self.lib / organize.RECORD, encoding='utf-8-sig', newline='') as fh:
            record = list(csv.DictReader(fh))
        self.assertEqual({r['原文件名'] for r in record}, {'常规woosh8 (fcp2).m4a', Path(plan['moves'][1]['from']).name})
        self.assertTrue(all(r['整理日期'] == '2026-12-10' and r['来源'] == '测试' for r in record))
        back = organize.undo(self.lib, '2026-12-10')
        self.assertEqual(back['moved_back'], 2)
        self.assertTrue((self.lib / '1-转场/快速whoosh/常规woosh8 (fcp2).m4a').is_file())
        self.assertFalse((self.lib / '转场').exists())
        self.assertEqual(organize.read_record(self.lib), [])

    def test_a_bad_plan_moves_nothing(self):
        self.put('a/1.wav')
        self.put('转场/快速嗖/嗖.wav', 'already here')
        plan = {'moves': [{'from': 'a/1.wav', 'to': '转场/快速嗖/嗖.wav'}, {'from': 'a/gone.wav', 'to': '转场/上升/上升.wav'}], 'duplicates': []}
        with self.assertRaises(ValueError) as caught:
            organize.apply_plan(self.lib, plan, source='测试', trash=self.trash)
        self.assertIn('原文件不在', str(caught.exception))
        self.assertIn('已经有文件', str(caught.exception))
        self.assertTrue((self.lib / 'a/1.wav').is_file())
        self.assertFalse((self.lib / organize.RECORD).exists())


class PreviewTest(unittest.TestCase):
    def test_preview_lists_every_move_and_duplicate_with_the_ids_hisound_plays(self):
        import preview
        from sfx_library import content_id, sfx_id
        plan = {'moves': [{'from': '7-综艺/LAUGH1.wav', 'to': '综艺/笑声/笑声 01.wav', '拿不准': True, '备注': '没有信息</script>'}],
                'duplicates': [{'remove': '7-综艺/哈哈.wav', 'same_as': '7-综艺/LAUGH1.wav'}]}
        data = preview.page_data(plan)
        self.assertEqual([(i['big'], i['small'], i['name']) for i in data['items']], [('综艺', '笑声', '笑声 01'), (preview.DUPES, '', '哈哈')])
        self.assertEqual(data['items'][0]['id'], sfx_id('7-综艺/LAUGH1.wav'), '没给音效库：按位置算编号')
        lib = Path(tempfile.mkdtemp(prefix='hisound-preview-'))
        self.addCleanup(shutil.rmtree, lib)
        for rel in ('7-综艺/LAUGH1.wav', '7-综艺/哈哈.wav'):
            (lib / rel).parent.mkdir(parents=True, exist_ok=True)
            (lib / rel).write_bytes(rel.encode())
        first = preview.page_data(plan, lib)['items'][0]
        self.assertEqual((first['id'], first['alt']), (content_id(lib / '7-综艺/LAUGH1.wav'), sfx_id('7-综艺/LAUGH1.wav')),
                         '给了音效库：和新版服务一样按内容算，旧版服务用按位置算的那个')
        html = preview.render(plan, 'http://127.0.0.1:4391')
        self.assertEqual(html.count('</script>'), 1, '数据里的 </script> 不会提前结束脚本')
        self.assertIn('"http://127.0.0.1:4391"', html)


if __name__ == '__main__':
    unittest.main()
