import copy
from html import unescape
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from build import BASE, case_path, featured_grid, gallery, outputs, render_card
from validate import posted, validate


class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = json.loads((ROOT / 'cases.json').read_text(encoding='utf-8'))

    def setUp(self):
        # Exercise contributions independently of the order and covers in the real catalog.
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / 'media').mkdir()
        self.data = dict(title='Example', source='X', total=2, cases=[],
                         releasePost='https://x.com/OpenAI/status/2131466959531442389',
                         metricsFetchedAtBeijing='2026-12-12 18:20')
        for key in ('2131471102853722370', '2131690528005619864'):
            preview = f'media/{key}.jpg'
            # The offline check only reads the JPEG boundary markers.
            (self.root / preview).write_bytes(bytes.fromhex('ffd8 ffd9'))
            self.data['cases'].append(dict(
                id=key, authorName='Example', authorUsername='example',
                url=f'https://x.com/example/status/{key}', category='网页/产品', mediaType='图片',
                createdAtBeijing=posted(key).strftime('%Y-%m-%d %H:%M CST'), isGrayTest=False,
                addedAt='2026-12-12', summaryZh='作品', summaryEn='Project',
                likes=1, views=2, reposts=0, bookmarks=0, preview=preview, previewRights='unverified'))
        self.first = self.data['cases'][0]

    def test_current_catalog(self):
        validate(self.catalog)

    def test_announcement_time(self):
        self.assertEqual(posted('2131466959531442389').isoformat(), '2026-12-12T03:11:38.550000+08:00')

    def test_count_and_duplicates(self):
        self.data['cases'].append(copy.deepcopy(self.first))
        with self.assertRaisesRegex(ValueError, 'total'):
            validate(self.data, self.root)
        self.data['total'] += 1
        with self.assertRaisesRegex(ValueError, 'duplicate ID'):
            validate(self.data, self.root)

    def test_invalid_fields(self):
        for key, value in [
            ('createdAtBeijing', '2026-12-10 03:00 CST'), ('isGrayTest', not self.first['isGrayTest']),
            ('category', 'misc'), ('url', 'https://x.com/fake/status/' + self.first['id']),
            ('likes', True), ('views', -1), ('summaryEn', ' '), ('id', int(self.first['id'])),
            ('demoUrl', 'javascript:alert(1)'), ('sourceCodeUrl', 'https://user:secret@example.com/'),
            ('addedAt', '2026-02-30'), ('preview', '../avatar.jpg'), ('tags', ['html', 'html']),
        ]:
            with self.subTest(key=key):
                item = copy.deepcopy(self.data)
                item['cases'][0][key] = value
                with self.assertRaises(ValueError):
                    validate(item, self.root)

    def test_attribution(self):
        self.first.update(prompt='A public prompt', resourceSource=None)
        with self.assertRaisesRegex(ValueError, 'attribution'):
            validate(self.data, self.root)
        self.first.update(resourceSource=self.first['url'], previewRights='permitted', rightsSource=None)
        with self.assertRaisesRegex(ValueError, 'permission reference'):
            validate(self.data, self.root)

    def test_link_only(self):
        (self.root / self.first['preview']).unlink()
        self.first.update(preview=None, previewRights='none')
        validate(self.data, self.root)
        result = render_card(self.first, False)
        self.assertIn('assets/favicon.svg', result)
        self.assertNotIn('src="None"', result)

    def test_incremental_snapshot(self):
        self.data['metricsFetchedAtBeijing'] = '2026-12-12 16:00'
        with self.assertRaisesRegex(ValueError, 'newer than snapshot'):
            validate(self.data, self.root)
        self.data['cases'][1]['metricsFetchedAtBeijing'] = '2026-12-12 18:20'
        validate(self.data, self.root)
        for en in (True, False):
            page = gallery(self.data, en)
            self.assertIn('2026-12-12 16:00 – 2026-12-12 18:20 UTC+8', page)
            for time in ('16:00', '18:20'):
                self.assertIn(f'2026-12-12 {time} UTC+8</p>', page)
        self.data['cases'][1]['metricsFetchedAtBeijing'] = '2026-12-12 17:59'
        with self.assertRaisesRegex(ValueError, 'newer than snapshot'):
            validate(self.data, self.root)

    def test_prompt_preserves_whitespace(self):
        self.first['prompt'] = ' A & B\n   \n  <code>\r\n'
        for en in (True, False):
            card = render_card(self.first, en)
            self.assertIn('Prompt' if en else '提示词', card)
            code = card.split('<pre><code>')[1].split('</code></pre>')[0]
            self.assertEqual(unescape(code), self.first['prompt'])

    def test_escaping(self):
        attack = '</pre><script>alert("test")</script>'
        self.first.update(summaryZh=attack, summaryEn=attack, prompt=attack, sourceCodeUrl='https://example.org/')
        for en in (False, True):
            card = render_card(self.first, en)
            self.assertNotIn('<script>', card)
            self.assertIn('&lt;script&gt;', card)
            self.assertIn('href="https://example.org/"', card)

    def test_featured_covers(self):
        def pick(order):
            return {'order': order, 'titleZh': f'封面 {order}', 'titleEn': f'Cover {order}'}

        a, b = self.data['cases'][:2]
        a.update(featured=pick(2), demoUrl='https://example.org/demo')
        b.update(featured=pick(1))
        for en in (False, True):
            grid = featured_grid([a, b], en)
            self.assertLess(grid.index(b['preview']), grid.index(a['preview']))
            self.assertIn('alt="Cover 1"' if en else 'alt="封面 1"', grid)
            self.assertIn(f'href="{BASE + case_path(a, en)}"><img', grid)
            self.assertIn(f'href="{a["url"]}">@', grid)
            self.assertIn('href="https://example.org/demo"', grid)
        self.assertEqual(featured_grid([], False), '')

    def test_featured_validation(self):
        a, b = self.data['cases'][:2]
        a['featured'] = b['featured'] = {'order': 1, 'titleZh': '图', 'titleEn': 'Art'}
        with self.assertRaisesRegex(ValueError, 'duplicate featured order'):
            validate(self.data, self.root)
        a.update(preview=None, previewRights='none')
        with self.assertRaisesRegex(ValueError, 'needs a cover'):
            validate(self.data, self.root)

    def test_both_languages_and_assets(self):
        for name, page in outputs(self.catalog).items():
            self.assertEqual((ROOT / name).read_bytes(), page.encode('utf-8'))
            if name in ('index.html', 'en.html'):
                self.assertEqual(page.count('<article class="card"'), self.catalog['total'])
                for c in self.catalog['cases']:
                    self.assertIn('href="' + c['url'] + '"', page)
            if name.startswith('README'):
                self.assertNotIn('<details>', page)
                gallery = BASE + ('en.html' if name == 'README.en.md' else '')
                self.assertNotIn('#cat=', page)
                self.assertNotIn('## 探索分类', page)
                self.assertNotIn('## Explore by category', page)
                self.assertIn(f']({gallery})', page)
                for c in self.catalog['cases']:
                    if 'featured' in c:
                        target = BASE + case_path(c, name == 'README.en.md')
                        self.assertIn(f'href="{target}"><img src="{c["preview"]}"', page)
                        self.assertIn(f'href="{c["url"]}">@', page)
                    else:
                        self.assertNotIn(c['url'], page)
        for name in ('style.css', 'app.js', 'common.js', 'favicon.svg', 'share.png'):
            self.assertGreater((ROOT / 'assets' / name).stat().st_size, 0)


if __name__ == '__main__':
    unittest.main()
