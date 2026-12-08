"""官方工具报告的判定（scripts/design/lint_design.py 的 judge）。

防的问题：官方工具把对比度不够算成「警告」、退出码仍是 0；只看退出码，字看不清的配色会悄悄通过检查。
"""
import unittest

from lint_design import judge

INFO = {'severity': 'info', 'message': 'Design system defines 46 colors.', 'rule': 'token-summary'}


class JudgeTest(unittest.TestCase):
    def test_only_infos_pass(self):
        self.assertEqual(judge({'findings': [INFO], 'summary': {'errors': 0, 'warnings': 0, 'infos': 1}}), (True, []))

    def test_a_contrast_warning_fails(self):
        warning = {'severity': 'warning', 'path': 'components.cover', 'message': 'contrast ratio 4.32:1 is below 4.5:1', 'rule': 'contrast-ratio'}
        ok, lines = judge({'findings': [INFO, warning]})
        self.assertFalse(ok)
        self.assertEqual(lines, ['警告｜components.cover：contrast ratio 4.32:1 is below 4.5:1'])

    def test_an_error_fails(self):
        error = {'severity': 'error', 'path': 'components.a', 'message': 'Reference {colors.nope} does not resolve to any defined token.'}
        ok, lines = judge({'findings': [error]})
        self.assertFalse(ok)
        self.assertTrue(lines[0].startswith('错误｜components.a'))


if __name__ == '__main__':
    unittest.main()
