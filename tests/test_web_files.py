"""界面文件（server/web_files.py，工单-005）：只给 web/ 里认得的几类文件，别的一律不给。"""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent / 'server'))
from web_files import find  # noqa: E402


class FindTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='hisound-web-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.root = self.tmp / 'web'
        (self.root / 'app').mkdir(parents=True)
        for name in ('tokens.css', 'app/main.js', 'app/logo.svg', 'app/a.png', 'app.html', 'app/notes.py', 'app/.secret.js'):
            (self.root / name).write_text('x', encoding='utf-8')
        (self.tmp / 'outside.js').write_text('x', encoding='utf-8')

    def test_gives_styles_scripts_and_icons_with_their_types(self):
        self.assertEqual(find(self.root, '/tokens.css'), (self.root / 'tokens.css', 'text/css; charset=utf-8'))
        self.assertEqual(find(self.root, '/app/main.js'), (self.root / 'app/main.js', 'text/javascript; charset=utf-8'))
        self.assertEqual(find(self.root, '/app/logo.svg')[1], 'image/svg+xml')
        self.assertEqual(find(self.root, '/app/a.png')[1], 'image/png')

    def test_other_kinds_hidden_and_missing_files_are_not_given(self):
        for path in ('/app.html', '/app/notes.py', '/app/.secret.js', '/app/none.js', '/app', '/', ''):
            with self.subTest(path=path):
                self.assertIsNone(find(self.root, path))

    def test_cannot_step_out_of_the_web_folder(self):
        for path in ('/../outside.js', '/app/../../outside.js', '/app/./main.js', '//app/main.js', '/app//main.js', '/app\\..\\..\\outside.js'):
            with self.subTest(path=path):
                self.assertIsNone(find(self.root, path))

    def test_symlinks_are_not_followed(self):
        (self.root / 'app' / 'link.js').symlink_to(self.tmp / 'outside.js')
        (self.root / 'linked').symlink_to(self.tmp, target_is_directory=True)
        self.assertIsNone(find(self.root, '/app/link.js'))
        self.assertIsNone(find(self.root, '/linked/outside.js'))


if __name__ == '__main__':
    unittest.main()
