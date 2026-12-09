"""测试文件里不许有重名的类或函数。

Python 里后定义的同名类、同名方法会悄悄盖掉前一个，被盖掉的测试不跑也不报错。
2026-12-08 发现 tests/test_server.py 里两个类都叫 StartupTest，「DNS 慢时启动不卡」那条测试因此一直没跑。
"""
import ast
import unittest
from collections import Counter
from pathlib import Path

TESTS = Path(__file__).resolve().parent


def shadowed(source: str) -> list[str]:
    """一份源码里被同名定义盖掉的名字：模块顶层的类和函数，以及每个类里的方法。"""
    found = []

    def dup(body, where):
        names = Counter(n.name for n in body if isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)))
        found.extend(f'{where}{name}' for name, k in names.items() if k > 1)

    tree = ast.parse(source)
    dup(tree.body, '')
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            dup(node.body, f'{node.name}.')
    return found


class ShadowedTest(unittest.TestCase):
    def test_detects_duplicate_class_and_method(self):
        src = 'class A:\n  def t(self): pass\n  def t(self): pass\nclass A: pass\n'
        self.assertEqual(sorted(shadowed(src)), ['A', 'A.t'])

    def test_no_test_file_has_duplicates(self):
        for f in sorted(TESTS.rglob('*.py')):
            with self.subTest(file=str(f.relative_to(TESTS))):
                self.assertEqual(shadowed(f.read_text(encoding='utf-8')), [], '同名的定义会把前一个盖掉，被盖掉的测试不会跑')


if __name__ == '__main__':
    unittest.main()
