"""封面池（server/cover_pool.py，工单-003）：直接调它，不起服务。每新建一个 CoverPool，就等于服务重启了一次。要用 macOS 自带的 sips。"""
import contextlib
import io
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

from tests.images import make_png

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'server'))
import cover_pool  # noqa: E402
from cover_pool import CoverPool  # noqa: E402

COLORS = [(200, 30, 40), (30, 160, 90), (40, 80, 220), (230, 200, 20), (120, 40, 160)]


def sides(img: Path) -> list[int]:
    out = subprocess.run([cover_pool.SIPS, '-g', 'pixelWidth', '-g', 'pixelHeight', str(img)], capture_output=True, text=True).stdout
    return [int(n) for n in re.findall(r'pixel(?:Width|Height): (\d+)', out)]


@unittest.skipUnless(Path(cover_pool.SIPS).is_file(), '要用 macOS 自带的 sips')
class CoverPoolTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='hisound-pool-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.folder = self.tmp / '封面'
        self.store = self.tmp / 'data' / 'cover-pool'

    def pool(self, seed=0):
        return CoverPool(self.folder, self.store, random.Random(seed))

    def add(self, name, color, size=4):
        return make_png(self.folder / name, COLORS[color], size)

    def copies(self):
        return sorted(self.store.glob('*.jpg'))

    def test_without_folder_gives_nothing_and_writes_nothing(self):
        self.add('a.png', 0)
        p = CoverPool(None, self.store)
        self.assertIsNone(p.cover_for('甲'))
        self.assertFalse(p.can_cover('甲'))
        p.warm(['甲'])
        self.assertFalse(self.store.exists())

    def test_empty_or_missing_folder_gives_nothing(self):
        self.folder.mkdir()
        (self.folder / 'desktop.ini').write_text('[.ShellClassInfo]')
        missing = CoverPool(self.tmp / '没有这个文件夹', self.store)
        for p in (self.pool(), missing):
            self.assertFalse(p.can_cover('甲'), '给不出图就要说没有，界面才会画占位图而不是空白格')
            self.assertIsNone(p.cover_for('甲'))

    def test_can_cover_tells_without_assigning(self):
        self.add('a.png', 0)
        p = self.pool()
        self.assertTrue(p.can_cover('甲'))
        self.assertFalse(self.store.exists(), '只是问一句，不该现分')
        jia = p.cover_for('甲')
        shutil.rmtree(self.folder)
        p = self.pool(1)
        self.assertTrue(p.can_cover('甲'), '分好的副本还在，文件夹没了也照样有封面')
        self.assertEqual(p.cover_for('甲'), jia)
        self.assertFalse(p.can_cover('乙'), '没分过的歌，文件夹没了就给不出')

    def test_assigns_a_jpeg_copy_and_keeps_it_after_restart(self):
        for i in range(3):
            self.add(f'图{i}.png', i)
        first = self.pool(1).cover_for('甲')
        self.assertEqual(first.parent, self.store)
        before = first.read_bytes()
        self.assertEqual(before[:2], b'\xff\xd8', '副本是 JPEG')
        for seed in range(2, 6):                                  # 换几种随机数重启，仍是同一张
            self.assertEqual(self.pool(seed).cover_for('甲'), first)
        self.assertEqual(first.read_bytes(), before)

    def test_moving_renaming_deleting_or_adding_pool_images_changes_nothing(self):
        self.add('a.png', 0)
        self.add('b.png', 1)
        p = self.pool()
        jia, yi = p.cover_for('甲'), p.cover_for('乙')
        self.assertNotEqual(jia, yi)
        saved = {jia: jia.read_bytes(), yi: yi.read_bytes()}
        (self.folder / '中国').mkdir()
        (self.folder / 'a.png').rename(self.folder / '中国' / '改了名.png')
        (self.folder / 'b.png').rename(self.folder / 'b2.png')
        self.add('c.png', 2)
        p = self.pool(7)
        self.assertEqual((p.cover_for('甲'), p.cover_for('乙')), (jia, yi))
        self.assertNotIn(p.cover_for('丙'), (jia, yi), '挪过、改过名的图仍算分出去了，新歌要分到新加的那张')
        shutil.rmtree(self.folder)                                # 原图全删
        p = self.pool(8)
        self.assertEqual((p.cover_for('甲'), p.cover_for('乙')), (jia, yi))
        for f, data in saved.items():
            self.assertEqual(f.read_bytes(), data)

    def test_no_repeats_until_used_up_then_least_used(self):
        for i in range(3):
            self.add(f'{i}.png', i)
        p = self.pool()
        firsts = [p.cover_for(f'歌{i}') for i in range(3)]
        self.assertEqual(len(set(firsts)), 3, '图够的时候每首都不一样')
        seconds = [p.cover_for(f'歌{i}') for i in range(3, 6)]
        self.assertEqual(sorted(seconds), sorted(firsts), '分完以后从用得最少的里抽：每张正好再用一次')

    def test_same_picture_under_two_names_counts_once(self):
        self.add('原图.png', 0)
        shutil.copy(self.folder / '原图.png', self.folder / '原图 副本.png')
        self.add('另一张.png', 1)
        p = self.pool()
        self.assertNotEqual(p.cover_for('甲'), p.cover_for('乙'), '内容一样的两个文件只算一张图')

    def test_broken_hidden_and_non_image_files_are_never_handed_out(self):
        self.add('好.png', 0)
        self.add('.藏起来.png', 1)
        self.add('.cache/里面.png', 2)
        (self.folder / '坏.png').write_bytes(b'not an image')
        (self.folder / 'desktop.ini').write_text('[.ShellClassInfo]')
        (self.folder / '说明.txt').write_text('x')
        p = self.pool()
        jia = p.cover_for('甲')
        self.assertEqual(p.cover_for('乙'), jia, '能用的只有「好.png」，第二首只能和第一首共用它')
        self.assertEqual(self.copies(), [jia])

    def test_broken_record_file_is_left_alone(self):
        self.add('a.png', 0)
        self.store.mkdir(parents=True)
        record = self.store / 'assigned.json'
        record.write_text('{坏了', encoding='utf-8')
        with contextlib.redirect_stderr(io.StringIO()):
            p = self.pool()
            self.assertIsNone(p.cover_for('甲'), '记录读不出来不能当成空的：那样每首歌都会重新分')
            self.assertFalse(p.can_cover('甲'))
        self.assertEqual(record.read_text(encoding='utf-8'), '{坏了')

    def test_lost_copy_is_redone_from_the_same_picture(self):
        for i in range(3):
            self.add(f'{i}.png', i)
        jia = self.pool().cover_for('甲')
        jia.unlink()
        self.assertEqual(self.pool(9).cover_for('甲'), jia, '副本的名字就是图的指纹：同名即同一张图')
        self.assertTrue(jia.is_file())

    def test_simultaneous_requests_get_one_cover(self):
        for i in range(5):
            self.add(f'{i}.png', i)
        p = self.pool()
        got = []
        threads = [threading.Thread(target=lambda: got.append(p.cover_for('甲'))) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(len(set(got)), 1)
        self.assertEqual(len(self.copies()), 1)

    def test_look_only_does_not_assign(self):
        self.add('a.png', 0)
        p = self.pool()
        self.assertIsNone(p.cover_for('甲', assign=False))
        self.assertFalse(self.store.exists(), '只看不分')
        jia = p.cover_for('甲')
        self.assertEqual(self.pool(1).cover_for('甲', assign=False), jia)

    def test_release_puts_the_picture_back_for_new_songs(self):
        self.add('a.png', 0)
        self.add('b.png', 1)
        p = self.pool()
        jia, yi = p.cover_for('甲'), p.cover_for('乙')
        p.release('甲')                                           # 甲被删了
        self.assertFalse(jia.exists(), '没有别的歌用这张，副本跟着删')
        self.assertEqual(self.pool(1).cover_for('丙'), jia, '放回池里的那张没人用，新歌先分到它')
        self.assertEqual(self.pool(2).cover_for('乙'), yi)

    def test_release_keeps_a_copy_another_song_still_uses(self):
        self.add('only.png', 0)
        p = self.pool()
        jia, yi = p.cover_for('甲'), p.cover_for('乙')
        self.assertEqual(jia, yi, '池里只有一张，两首共用')
        p.release('甲')
        self.assertTrue(yi.is_file())
        self.assertEqual(self.pool(3).cover_for('乙'), yi)
        p.release('从没分过的歌')                                 # 不报错

    def test_big_pictures_shrink_and_small_ones_are_not_enlarged(self):
        self.add('大.png', 0, size=1200)
        self.add('小.png', 1)
        p = self.pool()
        self.assertEqual(sorted(sides(p.cover_for(s)) for s in ('甲', '乙')), [[4, 4], [1024, 1024]])

    def test_warm_assigns_every_song(self):
        for i in range(3):
            self.add(f'{i}.png', i)
        self.pool().warm(['甲', '乙', '丙'])
        made = self.copies()
        self.assertEqual(len(made), 3)
        p = self.pool(4)
        self.assertEqual(sorted(p.cover_for(s) for s in ('甲', '乙', '丙')), made, '重启后直接用分好的，不再新分')


@unittest.skipUnless(Path(cover_pool.SIPS).is_file(), '要用 macOS 自带的 sips')
class ChangeCoverTest(unittest.TestCase):
    """详情框里换封面（工单-018）：换一张、用自己的图、点保存才换、没用上的副本下次启动时清掉。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='hisound-pool-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.folder = self.tmp / '封面'
        self.store = self.tmp / 'data' / 'cover-pool'
        for i in range(4):
            make_png(self.folder / f'{i}.png', COLORS[i])

    def pool(self, seed=0, folder=True):
        return CoverPool(self.folder if folder else None, self.store, random.Random(seed))

    def test_shuffle_never_offers_the_current_or_an_already_seen_picture(self):
        p = self.pool()
        current = p.cover_for('甲').stem
        seen = []
        for _ in range(3):                                        # 池里 4 张：除了现在这张，正好还有 3 张没看过
            fp = p.candidate('甲', seen)
            self.assertNotIn(fp, [current, *seen])
            self.assertIsNotNone(p.image(fp), '挑出来的图先存好副本，框里才能预览')
            seen.append(fp)
        again = p.candidate('甲', seen)
        self.assertNotIn(again, (current, seen[-1]), '都看过了：只避开现在这张和刚看的那张')
        self.assertEqual(p.cover_for('甲').stem, current, '只是看看，没点保存不换')

    def test_shuffle_needs_the_pool_and_another_picture(self):
        self.assertIsNone(self.pool(folder=False).candidate('甲'), '没开封面池就没有「换一张」')
        shutil.rmtree(self.folder)
        make_png(self.folder / 'only.png', COLORS[0])
        p = self.pool()
        p.cover_for('甲')
        self.assertIsNone(p.candidate('甲'), '池里只有现在这一张')

    def test_chosen_cover_stays_after_restart_and_with_the_pool_off(self):
        p = self.pool()
        fp = p.candidate('甲')
        self.assertTrue(p.choose('甲', fp))
        for q in (self.pool(5), self.pool(6, folder=False)):
            self.assertEqual(q.cover_for('甲'), p.image(fp))
            self.assertTrue(q.can_cover('甲'))
            self.assertEqual(q.key('甲'), fp)
        self.pool().cover_for('乙')
        off = self.pool(folder=False)
        self.assertIsNone(off.cover_for('乙'), '没换过的歌，关了封面池照旧用歌曲自带的')
        self.assertFalse(off.can_cover('乙'))
        self.assertEqual(off.key('乙'), '')

    def test_own_picture_works_with_the_pool_off(self):
        p = self.pool(folder=False)
        fp = p.adopt(make_png(self.tmp / '我的图.png', (9, 9, 9), size=1500).read_bytes())
        self.assertEqual(sides(p.image(fp)), [1024, 1024], '存成副本时大图缩小')
        self.assertTrue(p.choose('乙', fp))
        self.assertEqual(self.pool(2, folder=False).cover_for('乙'), p.image(fp))
        self.assertIsNone(p.adopt(b'not an image'), '不是图片就不收')
        self.assertFalse(p.choose('乙', 'f' * 20), '没有这张图的副本，不换')
        self.assertFalse(p.choose('乙', '../assigned'), '编号不对，不换')

    def test_unused_copies_are_cleared_on_the_next_start(self):
        p = self.pool()
        kept = p.cover_for('甲')
        offered = p.image(p.candidate('甲'))
        own = p.image(p.adopt(make_png(self.tmp / '我的图.png', (9, 9, 9)).read_bytes()))
        self.pool(1).prune()
        self.assertTrue(kept.is_file())
        self.assertFalse(offered.exists(), '看过没选的副本清掉')
        self.assertFalse(own.exists())
        self.assertEqual(sorted(self.store.glob('*.jpg')), [kept])


if __name__ == '__main__':
    unittest.main()
