"""由 DESIGN.md 生成令牌文件（scripts/design/build_tokens.py）。

防的问题：令牌文件少了变量、引用指错了令牌，界面会静默变样（变量没定义时浏览器不报错，只是那一项失效）；
所以生成器看不懂的写法必须报错，--check 必须能发现令牌文件和 DESIGN.md 对不上。
"""
import contextlib
import io
import shutil
import tempfile
import unittest
from pathlib import Path

import build_tokens
from build_tokens import DesignError, build_variables, render

TABLES = """
## Elevation & Depth

| 令牌 | 值 | 用在哪 |
| --- | --- | --- |
| `shadow-control` | `0 1px 2px rgba(24, 24, 27, 0.24)` | 主按钮 |

## Motion

| 令牌 | 值 | 用在哪 |
| --- | --- | --- |
| `motion-state-change` | `0.16s cubic-bezier(0.2, 0.8, 0.2, 1)` | 悬停 |
"""

FRONT = """---
version: alpha
name: 测试
colors:
  primary: "#d4400a"
  on-primary: "#ffffff"
  scrim: "rgba(24, 24, 27, 0.48)"
typography:
  body-sm:
    fontFamily: "-apple-system, 'PingFang SC', sans-serif"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 16px
  title-md:
    fontFamily: "-apple-system, sans-serif"
    fontSize: 13px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: -0.01em
spacing:
  md: 12px
  control-height: 32px
rounded:
  full: 999px
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
    typography: "{typography.title-md}"
    rounded: "{rounded.full}"
    height: "{spacing.control-height}"
    width: 88px
---
"""


def variables(text):
    return dict(item for _, items in build_variables(text) for item in items)


class BuildTest(unittest.TestCase):
    def test_every_kind_of_token_becomes_a_variable(self):
        v = variables(FRONT + TABLES)
        self.assertEqual(v['color-primary'], '#d4400a')
        self.assertEqual(v['color-scrim'], 'rgba(24, 24, 27, 0.48)')
        self.assertEqual(v['font-body-sm'], "400 12px/16px -apple-system, 'PingFang SC', sans-serif")
        self.assertEqual(v['letter-spacing-body-sm'], 'normal')  # 没写字距就是 normal
        self.assertEqual(v['letter-spacing-title-md'], '-0.01em')
        self.assertEqual(v['spacing-control-height'], '32px')
        self.assertEqual(v['rounded-full'], '999px')
        self.assertEqual(v['shadow-control'], '0 1px 2px rgba(24, 24, 27, 0.24)')
        self.assertEqual(v['motion-state-change'], '0.16s cubic-bezier(0.2, 0.8, 0.2, 1)')

    def test_component_props_point_at_their_tokens(self):
        v = variables(FRONT + TABLES)
        self.assertEqual(v['button-primary-background'], 'var(--color-primary)')
        self.assertEqual(v['button-primary-color'], 'var(--color-on-primary)')
        self.assertEqual(v['button-primary-font'], 'var(--font-title-md)')
        self.assertEqual(v['button-primary-letter-spacing'], 'var(--letter-spacing-title-md)')
        self.assertEqual(v['button-primary-rounded'], 'var(--rounded-full)')
        self.assertEqual(v['button-primary-height'], 'var(--spacing-control-height)')
        self.assertEqual(v['button-primary-width'], '88px')

    def test_rendered_file_is_one_root_block_with_the_do_not_edit_header(self):
        css = render(build_variables(FRONT + TABLES))
        self.assertTrue(css.startswith(build_tokens.HEADER + '\n:root {\n'))
        self.assertIn('  --color-primary: #d4400a;\n', css)
        self.assertTrue(css.endswith('}\n'))


class LoudFailureTest(unittest.TestCase):
    """看不懂的写法一律报错，不悄悄跳过。"""

    def assert_rejected(self, text, words):
        with self.assertRaises(DesignError) as caught:
            build_variables(text)
        self.assertIn(words, str(caught.exception))

    def test_reference_to_a_missing_token(self):
        self.assert_rejected(FRONT.replace('{colors.on-primary}', '{colors.on-primery}') + TABLES, 'colors.on-primery 不存在')

    def test_unknown_component_prop(self):
        self.assert_rejected(FRONT.replace('    width: 88px', '    margin: 4px') + TABLES, '不认识这一项')

    def test_color_must_be_hex_or_rgba(self):
        self.assert_rejected(FRONT.replace('"#d4400a"', 'orange') + TABLES, '#RRGGBB')

    def test_size_needs_a_unit(self):
        self.assert_rejected(FRONT.replace('  md: 12px', '  md: 12') + TABLES, '要带单位')

    def test_typography_needs_all_four_parts(self):
        self.assert_rejected(FRONT.replace('    lineHeight: 16px\n', '', 1) + TABLES, '缺 lineHeight')

    def test_a_key_written_twice(self):
        self.assert_rejected(FRONT.replace('  md: 12px', '  md: 12px\n  md: 16px') + TABLES, 'md 写了两遍')

    def test_two_tokens_that_would_make_the_same_variable(self):
        # 零件 shadow 的宽 → --shadow-width，和阴影表里的 shadow-width 撞名
        text = FRONT.replace('components:\n', 'components:\n  shadow:\n    width: 4px\n', 1)
        self.assert_rejected(text + TABLES.replace('`shadow-control`', '`shadow-width`'), '--shadow-width 重名')

    def test_shadow_and_motion_tables_are_required(self):
        self.assert_rejected(FRONT + TABLES.split('## Motion')[0], '找不到「## Motion」')

    def test_table_token_names_must_match_their_section(self):
        self.assert_rejected(FRONT + TABLES.replace('`motion-state-change`', '`ease-state-change`'), '要以 motion- 开头')


class CheckModeTest(unittest.TestCase):
    """--check 是检查入口用的：令牌文件和 DESIGN.md 对不上就退出码 1。"""

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        self.design = self.dir / 'DESIGN.md'
        self.out = self.dir / 'tokens.css'
        self.design.write_text(FRONT + TABLES, encoding='utf-8')

    def run_main(self, *extra):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return build_tokens.main(['--design', str(self.design), '--out', str(self.out), *extra])

    def test_generate_then_check_passes(self):
        self.assertEqual(self.run_main(), 0)
        self.assertEqual(self.run_main('--check'), 0)

    def test_check_fails_after_design_changes(self):
        self.run_main()
        self.design.write_text((FRONT + TABLES).replace('#d4400a', '#d4400b'), encoding='utf-8')
        self.assertEqual(self.run_main('--check'), 1)

    def test_check_fails_after_hand_edit_of_the_tokens_file(self):
        self.run_main()
        self.out.write_text(self.out.read_text(encoding='utf-8').replace('12px', '14px'), encoding='utf-8')
        self.assertEqual(self.run_main('--check'), 1)

    def test_check_fails_when_the_tokens_file_is_missing(self):
        self.assertEqual(self.run_main('--check'), 1)
        self.assertFalse(self.out.exists())  # 只比对，不写文件

    def test_broken_design_exits_1_without_writing(self):
        self.design.write_text(FRONT.replace('{colors.primary}', '{colors.nope}') + TABLES, encoding='utf-8')
        self.assertEqual(self.run_main(), 1)
        self.assertFalse(self.out.exists())


if __name__ == '__main__':
    unittest.main()
