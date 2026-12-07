"""文档登记、规则文件检查，以及护栏的接线（配置文件写得对、git 钩子可执行）。

防的问题：随手另起长期文档、项目里混进 CLAUDE.md 让 AGENTS.md 失效、AGENTS.md 写超 32KB 被 Codex 截掉；
guard.json 少了一项或少了说明、git 钩子没有可执行权限（git 会悄悄跳过它）。
"""
import json
import os
import unittest

import guard_config
from doc_rules import AGENTS_LIMIT, rule_file_problems, unregistered_docs
from .helpers import KIT_ROOT, fixed_guard_config

CONFIG = fixed_guard_config()


class DocMapTest(unittest.TestCase):
    def test_registered_documents_pass(self):
        paths = [
            'README.md', 'AGENTS.md', 'CONTEXT.md', 'DESIGN.md', 'todolist.md', 'docs/adr/0001-选型.md',
            'docs/agents/钩子登记册.md', 'docs/agents/钩子触发日志.log', 'docs/规格与工单/001-登录.md', 'docs/验收/2026-12-01.pdf',
            'docs/事故档案.md', 'docs/安全清单.md', '.github/pull_request_template.md',
        ]
        self.assertEqual(unregistered_docs(paths, CONFIG), [])

    def test_unregistered_documents_are_red(self):
        for path in ['notes.md', 'server/README.md', 'docs/草稿.md', 'docs/adr/0001.txt', '说明.docx', 'docs/计划.pdf']:
            with self.subTest(path=path):
                problems = unregistered_docs([path], CONFIG)
                self.assertEqual(len(problems), 1)
                self.assertIn('AGENTS.md D 段文档地图登记', problems[0])
                self.assertIn('scripts/guard/guard.json', problems[0])

    def test_things_that_are_not_documents(self):
        paths = ['requirements.txt', 'server/requirements-dev.txt', 'CMakeLists.txt', 'web/robots.txt', 'src/a.py',
                 'node_modules/pkg/README.md', '项目测试文件/工单-1/记录.md', 'LICENSE']
        self.assertEqual(unregistered_docs(paths, CONFIG), [])


class RuleFilesTest(unittest.TestCase):
    def test_claude_files_are_red(self):
        for path in ['CLAUDE.md', '.claude/CLAUDE.md', 'CLAUDE.local.md', 'web/CLAUDE.md', 'claude.md']:
            with self.subTest(path=path):
                problems = rule_file_problems([path], lambda _: 0)
                self.assertEqual(len(problems), 1)
                self.assertIn('AGENTS.md', problems[0])

    def test_agents_md_total_size(self):
        sizes = {'AGENTS.md': AGENTS_LIMIT - 100, 'web/AGENTS.md': 100}
        self.assertEqual(rule_file_problems(list(sizes), sizes.get), [], '正好 32KB 不算超')
        sizes['web/AGENTS.md'] = 101
        problems = rule_file_problems(list(sizes), sizes.get)
        self.assertEqual(len(problems), 1)
        self.assertIn('32KB', problems[0])
        self.assertIn('web/AGENTS.md', problems[0])


class KitWiringTest(unittest.TestCase):
    def test_every_config_item_has_a_plain_explanation(self):
        raw = guard_config.default_raw()
        for key, item in raw.items():
            if key == '说明':
                continue
            with self.subTest(key=key):
                self.assertIn('说明', item, '每一项都要写清是什么，给不写代码的维护者看')
                self.assertIn('值', item)
        self.assertEqual(CONFIG.line_limit, 900)
        self.assertEqual(CONFIG.shrink_only_from, 500)
        self.assertEqual(CONFIG.line_width, 160)

    def test_git_hooks_are_executable(self):
        for name in ['pre-commit', 'prepare-commit-msg', 'pre-push']:
            with self.subTest(hook=name):
                path = KIT_ROOT / '.githooks' / name
                self.assertTrue(os.stat(path).st_mode & 0o100, f'.githooks/{name} 必须可执行，否则 git 会悄悄跳过它')
                self.assertIn('scripts/guard/git_hook.py', path.read_text(encoding='utf-8'))

    def test_trigger_log_stays_out_of_git(self):
        ignore = (KIT_ROOT / 'docs' / 'agents' / '.gitignore').read_text(encoding='utf-8')
        self.assertIn('钩子触发日志.log', ignore.split('\n'), '触发日志每次拦下都会变，不能进 git')

    def test_session_hooks_are_wired(self):
        claude = json.loads((KIT_ROOT / '.claude' / 'settings.json').read_text(encoding='utf-8'))
        codex = json.loads((KIT_ROOT / '.codex' / 'hooks.json').read_text(encoding='utf-8'))
        for name, config in [('Claude Code', claude), ('Codex', codex)]:
            commands = [hook['command'] for entry in config['hooks']['PreToolUse'] if entry.get('matcher') == 'Bash'
                        for hook in entry['hooks'] if hook.get('type') == 'command']
            for script in ['scripts/guard/hook_commit_review.py', 'scripts/guard/hook_main_guard.py']:
                with self.subTest(tool=name, script=script):
                    self.assertTrue(any(script in command for command in commands))
        self.assertTrue(all('$CLAUDE_PROJECT_DIR' in hook['command'] for entry in claude['hooks']['PreToolUse'] for hook in entry['hooks']))
        self.assertNotIn('SessionStart', codex['hooks'], 'Codex 只接 PreToolUse')


if __name__ == '__main__':
    unittest.main()
