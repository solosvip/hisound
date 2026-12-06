"""行数和行宽规则：纯函数的边界，加上在临时仓库里两种取改动的口径（暂存区、对比基准提交）。

防的问题：大文件悄悄变长、新文件一口气超过上限、把代码压进一行绕过行数规则；
同时不能误拦：原有长行没动、网址和长编码串、文档和第三方代码、没暂存的改动。
"""
import os
import shutil
import unittest

import guard_config
from file_lines import (Change, collect_changes, count_lines, describe_change, exempt_paths, files_over_limit,
                        find_violations, new_files_over_soft_line, resolve_base)
from .helpers import TempRepo, fixed_guard_config, fixed_guard_raw, make_temp_dir
from line_width import find_wide_lines, is_too_wide, line_width, parse_added_lines

CONFIG = fixed_guard_config()


def wide(n, unit='word '):
    """造一行正好 n 个字符的代码；默认用带空格的单词填，免得被当成「拆不开的长编码串」放过"""
    body = (unit * n)[:n - len("x = ''")]
    return f"x = '{body}'"


class PureRulesTest(unittest.TestCase):
    def test_count_lines_matches_the_editor(self):
        self.assertEqual(count_lines(b''), 0)
        self.assertEqual(count_lines(b'a'), 1)
        self.assertEqual(count_lines(b'a\n'), 1)
        self.assertEqual(count_lines(b'a\nb'), 2)
        self.assertEqual(count_lines(b'a\r\nb\r\n'), 2)

    def test_line_count_rules(self):
        cases = [
            (None, 901, '超过 900 行上限'), (None, 900, None), (None, 600, None), (600, 601, '只许变短'), (600, 599, None),
            (950, 949, None), (950, 951, '超过 900 行上限'), (100, 600, None), (100, 950, '超过 900 行上限'), (500, 501, None),
        ]
        for before, after, reason in cases:
            with self.subTest(before=before, after=after):
                found = find_violations([Change('src/a.py', None, before, after)], CONFIG)
                if reason is None:
                    self.assertEqual(found, [])
                else:
                    self.assertEqual(len(found), 1)
                    self.assertIn(reason, found[0].reason)

    def test_new_file_over_soft_line_is_only_a_reminder(self):
        changes = [Change('a.py', None, None, 600), Change('b.py', None, 100, 600), Change('c.py', None, None, 400)]
        self.assertEqual([c.path for c in new_files_over_soft_line(changes, CONFIG)], ['a.py'])

    def test_describe_change(self):
        self.assertEqual(describe_change(Change('src/b.py', None, None, 120)), 'src/b.py（新文件）：120 行')
        self.assertEqual(describe_change(Change('src/c.py', 'src/old.py', 600, 610)), 'src/c.py（由 src/old.py 改名）：600 → 610 行')

    def test_width_counts_characters_not_bytes(self):
        self.assertFalse(is_too_wide(wide(160), 160))
        self.assertTrue(is_too_wide(wide(161), 160))
        self.assertFalse(is_too_wide(wide(160, '字'), 160), '160 个汉字不算超（按字符算，不按字节算）')
        self.assertTrue(is_too_wide(wide(161, '字'), 160))
        self.assertEqual(line_width(wide(160) + '\r'), 160, 'Windows 换行的 \\r 不算')

    def test_unsplittable_strings_are_exempt(self):
        self.assertFalse(is_too_wide(f"url = 'https://example.com/{'a' * 200}'", 160))
        self.assertFalse(is_too_wide(f"digest = '{'f0' * 60}'", 160))
        self.assertFalse(is_too_wide(f"img = 'data:image/png;base64,{'Q' * 200}'", 160))

    def test_parse_added_lines(self):
        diff = '\n'.join([
            'diff --git a/src/x.py b/src/x.py', '--- a/src/x.py', '+++ b/src/x.py', '@@ -0,0 +1,3 @@',
            '+++counter', '++++ 不是文件头', '+third',
            'diff --git a/gone.py b/gone.py', '--- a/gone.py', '+++ /dev/null', '@@ -1 +0,0 @@', '-old',
            'diff --git "a/sp ace\\tx.py" "b/sp ace\\tx.py"', '--- "a/sp ace\\tx.py"', '+++ "b/sp ace\\tx.py"', '@@ -5,0 +6 @@', '+added',
        ])
        self.assertEqual(parse_added_lines(diff), [
            ('src/x.py', 1, '++counter'), ('src/x.py', 2, '+++ 不是文件头'), ('src/x.py', 3, 'third'), ('sp ace\tx.py', 6, 'added'),
        ])

    def test_path_classification(self):
        self.assertTrue(CONFIG.is_source('src/a.py'))
        self.assertTrue(CONFIG.is_ui('web/page.css'))
        self.assertFalse(CONFIG.is_ui('src/a.py'))
        for path in ['docs/说明.md', 'node_modules/pkg/index.js', 'web/node_modules/x.js', '项目测试文件/试验.py', 'Makefile']:
            with self.subTest(path=path):
                self.assertFalse(CONFIG.is_source(path))
        raw = fixed_guard_raw()
        raw['skip_paths']['值'] = ['vendor/', 'src/generated/*.js', 'build.sh']
        custom = guard_config.from_dict(raw)
        for path in ['vendor/lib/a.py', 'src/generated/deep/x.js', 'build.sh']:
            with self.subTest(path=path):
                self.assertFalse(custom.is_source(path), '登记为不查的路径不算行数')
        self.assertTrue(custom.is_source('src/generated.py'))


class RepoChangesTest(unittest.TestCase):
    def setUp(self):
        self.temp = make_temp_dir('guard-file-rules-')
        self.repo = TempRepo(os.path.join(self.temp, 'repo'), kit=False, files={'src/a.py': 600, 'src/small.py': 100})
        self.repo.put('src/old.py', ['# 第一行', wide(300), '# 第三行'])
        self.repo.git('add', '-A')
        self.repo.git('commit', '-q', '-m', '老代码里本来就有长行')
        self.base = self.repo.git('rev-parse', 'HEAD').strip()

    def tearDown(self):
        shutil.rmtree(self.temp, ignore_errors=True)

    def staged(self):
        return find_violations(collect_changes(self.repo.dir, staged=True, config=CONFIG), CONFIG)

    def test_staged_rename_compares_with_the_original(self):
        self.repo.git('mv', 'src/a.py', 'src/b.py')
        with open(os.path.join(self.repo.dir, 'src/b.py'), 'a', encoding='utf-8') as handle:
            handle.write('# 追加\n' * 50)
        self.repo.git('add', 'src/b.py')
        found = self.staged()
        self.assertEqual(len(found), 1)
        self.assertEqual(describe_change(found[0].change), 'src/b.py（由 src/a.py 改名）：600 → 650 行')

    def test_only_staged_changes_count(self):
        self.repo.write('src/small.py', 950)
        self.assertEqual(self.staged(), [], '没暂存的改动不归提交前检查管')
        self.repo.git('add', 'src/small.py')
        self.assertEqual([v.change.path for v in self.staged()], ['src/small.py'])
        self.repo.git('rm', '-q', 'src/a.py')
        paths = [c.path for c in collect_changes(self.repo.dir, staged=True, config=CONFIG)]
        self.assertNotIn('src/a.py', paths, '删掉的文件不算')

    def test_first_commit_staged_uses_the_empty_tree(self):
        empty = TempRepo(os.path.join(self.temp, 'empty'), kit=False, commit=False, files={'src/new.py': 901})
        empty.git('add', '-A')
        found = find_violations(collect_changes(empty.dir, staged=True, config=CONFIG), CONFIG)
        self.assertEqual([describe_change(v.change) for v in found], ['src/new.py（新文件）：901 行'])

    def test_base_mode_includes_untracked_new_files(self):
        self.repo.write('src/a.py', 640)
        self.repo.write('src/brand_new.py', 901)
        self.repo.write('docs/长文档.md', 2000)
        found = {v.change.path: v.reason for v in find_violations(collect_changes(self.repo.dir, base=self.base, config=CONFIG), CONFIG)}
        self.assertEqual(sorted(found), ['src/a.py', 'src/brand_new.py'])

    def test_hard_line_without_base(self):
        self.repo.write('src/huge.py', 901)
        self.assertEqual([c.path for c in files_over_limit(self.repo.dir, CONFIG)], ['src/huge.py'])

    def test_resolve_base(self):
        self.assertEqual(resolve_base(self.repo.dir, ''), '')
        self.assertEqual(resolve_base(self.repo.dir, '0' * 40), '', '新分支第一次推送时 GitHub 给的全 0')
        self.assertEqual(resolve_base(self.repo.dir, self.base), self.base)
        with self.assertRaises(ValueError):
            resolve_base(self.repo.dir, 'f' * 40)

    def test_exempt_commits(self):
        self.repo.write('src/a.py', 700)
        self.repo.git('add', '-A')
        self.repo.git('commit', '-q', '-m', '对照表变长\n\n行数例外：生成的对照表（用户已同意）')
        self.repo.write('src/small.py', 120)
        self.repo.git('add', '-A')
        self.repo.git('commit', '-q', '-m', '普通提交')
        exempt = exempt_paths(self.repo.dir, self.base)
        self.assertEqual(sorted(exempt), ['src/a.py'])
        self.assertIn('对照表变长', exempt['src/a.py'])

    def test_width_staged(self):
        self.repo.put('src/short.py', ['# 只有短行'])
        self.repo.put('src/long.py', [wide(200)])
        self.repo.git('add', 'src/short.py')
        self.assertEqual(find_wide_lines(self.repo.dir, staged=True, config=CONFIG), [], '没暂存的长行不算进这次提交')
        self.repo.git('add', 'src/long.py')
        found = find_wide_lines(self.repo.dir, staged=True, config=CONFIG)
        self.assertEqual([(w.path, w.line, w.width) for w in found], [('src/long.py', 1, 200)])

    def test_width_old_long_line_untouched_passes(self):
        self.repo.put('src/old.py', ['# 第一行改了', wide(300), '# 第三行'])
        self.repo.git('add', '-A')
        self.assertEqual(find_wide_lines(self.repo.dir, staged=True, config=CONFIG), [], '老长行没动，放过')
        self.repo.put('src/old.py', ['# 第一行', wide(299), '# 第三行'])
        self.repo.git('add', '-A')
        found = find_wide_lines(self.repo.dir, staged=True, config=CONFIG)
        self.assertEqual([(w.path, w.line) for w in found], [('src/old.py', 2)], '改到老长行就得排短')

    def test_width_base_mode_looks_at_the_final_result(self):
        self.repo.put('src/squashed.py', ['A = 1', wide(1301)])
        self.repo.put('notes.md', [wide(400)])
        self.repo.git('add', '-A')
        self.repo.git('commit', '-q', '-m', '压成一行')
        found = find_wide_lines(self.repo.dir, base=self.base, config=CONFIG)
        self.assertEqual([(w.path, w.line, w.width) for w in found], [('src/squashed.py', 2, 1301)], '非源码文件不查')
        self.repo.put('src/squashed.py', ['A = 1', wide(80), wide(80)])
        self.repo.git('add', '-A')
        self.repo.git('commit', '-q', '-m', '重新分行')
        self.assertEqual(find_wide_lines(self.repo.dir, base=self.base, config=CONFIG), [], '中间压过行、后来排好了，看最终结果')
        self.repo.put('src/untracked.py', [wide(170)])
        found = find_wide_lines(self.repo.dir, base=self.base, config=CONFIG)
        self.assertEqual([(w.path, w.line) for w in found], [('src/untracked.py', 1)], '还没加进 git 的新文件也查')


if __name__ == '__main__':
    unittest.main()
