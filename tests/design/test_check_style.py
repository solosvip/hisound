"""样式里不许写死颜色和尺寸（scripts/design/check_style.py）。

防的问题：页面或零件里直接写 #fff、13px，改 DESIGN.md 时这一处不跟着变，界面一点点走样，没人发现；
同时不能误拦：1px 细线、阴影参数、按位数算宽的 1ch、注释里的字。
"""
import unittest

from check_style import check_css, component_vars, spacing_values

TOKENS = """/* 由 DESIGN.md 生成 */
:root {
  /* 颜色 */
  --color-primary: #d4400a;
  --color-on-primary: #ffffff;
  /* 字 */
  --font-body-sm: 400 12px/16px sans-serif;
  --letter-spacing-body-sm: normal;
  /* 间距和尺寸 */
  --spacing-md: 12px;
  --spacing-waveform-show-min: 560px;
  /* 零件：每个零件的每一项 */
  --tag-background: var(--color-primary);
  --tag-color: var(--color-on-primary);
  --tag-font: var(--font-body-sm);
  --tag-letter-spacing: var(--letter-spacing-body-sm);
  --chip-background: var(--color-primary);
  --chip-height: var(--spacing-md);
}
"""
QUERY = spacing_values(TOKENS)


def messages(css):
    return [msg for _, msg in check_css(css, QUERY)]


class LiteralTest(unittest.TestCase):
    def test_hard_coded_colors_are_reported(self):
        for value in ['#fff', '#d4400a', 'rgb(0 0 0)', 'rgba(0, 0, 0, .5)', 'hsl(0 0% 0%)', 'oklch(.5 .1 30)', 'white', 'Red']:
            with self.subTest(value=value):
                self.assertEqual(len(messages(f'.a {{ color: {value}; }}')), 1)

    def test_hard_coded_sizes_are_reported(self):
        for value in ['13px', '-4px', '.5rem', '1.5em', '2ch', '10pt']:
            with self.subTest(value=value):
                self.assertEqual(len(messages(f'.a {{ margin: {value}; }}')), 1)

    def test_allowed_values_pass(self):
        css = """.a { color: var(--color-primary); background: transparent; border: 1px solid currentColor; margin: -1px 0 0;
          width: calc(var(--spacing-md) * 2); height: 100%; opacity: .5; flex: 1 1 0;
          box-shadow: 0 1px 2px var(--color-primary), inset 0 0 0 3px var(--color-primary); }
          .b { width: round(up, calc(var(--digits, 2) * 1ch), var(--spacing-md)); font: var(--font-body-sm); letter-spacing: normal; }"""
        self.assertEqual(messages(css), [])

    def test_box_shadow_still_may_not_hard_code_colors(self):
        self.assertEqual(len(messages('.a { box-shadow: 0 1px 2px #000; }')), 1)

    def test_custom_properties_may_not_hide_literals(self):
        self.assertEqual(len(messages('.a { --gap: 12px; --ink: #000; }')), 2)

    def test_font_properties_must_use_tokens(self):
        for decl in ['font: 600 13px/20px sans-serif', 'font-weight: 600', 'line-height: 1.5', 'font-family: serif']:
            with self.subTest(decl=decl):
                self.assertTrue(any('字的令牌' in m for m in messages(f'.a {{ {decl}; }}')))

    def test_comments_are_ignored_and_line_numbers_stay_right(self):
        css = '/* 例：#fff、13px\n   都只是说明 */\n.a {\n  color: var(--color-primary);\n  margin: 13px;\n}\n'
        self.assertEqual(check_css(css, QUERY), [(5, 'margin 里写死了尺寸 13px，改用 var(--spacing-…) 等令牌')])


class ContainerQueryTest(unittest.TestCase):
    """@container、@media 里写不了变量，只好写数：这个数必须等于某个间距令牌，令牌改了才查得出来没跟上。"""

    def test_query_px_equal_to_a_spacing_token_passes(self):
        self.assertEqual(messages('@container list-item (min-width: 560px) { .w { display: block; } }'), [])

    def test_query_px_without_a_token_is_reported(self):
        self.assertEqual(len(messages('@container list-item (min-width: 600px) { .w { display: block; } }')), 1)
        self.assertEqual(len(messages('@media (max-width: 1024px) { .w { display: none; } }')), 1)


class UnusedComponentVarsTest(unittest.TestCase):
    def test_lists_what_styles_should_use(self):
        # tag 写了字色，它的底色只是给官方工具算对比度的，不算；字距是 normal 的也不算
        self.assertEqual(component_vars(TOKENS), ['tag-color', 'tag-font', 'chip-background', 'chip-height'])


if __name__ == '__main__':
    unittest.main()
