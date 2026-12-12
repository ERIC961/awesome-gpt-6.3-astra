"""Offline release checks. Do not follow contributed links during PR validation."""
import copy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from build import BASE, case_path, outputs, comparison
from check_links import check, permitted
from validate import duplicate_hints, validate


class ReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((ROOT / 'cases.json').read_text(encoding='utf-8'))
        cls.files = outputs(cls.data)

    def test_project_pages(self):
        urls = {n.text for n in ElementTree.fromstring(self.files['sitemap.xml']).findall('.//{*}loc')}
        self.assertEqual(len(urls), self.data['total'] * 2 + 2)
        for c in self.data['cases']:
            for en in (True, False):
                path = case_path(c, en)
                page = self.files[path if en else path + 'index.html']
                self.assertIn(BASE + path, urls)
                self.assertIn(f'rel="canonical" href="{BASE + path}"', page)
                self.assertIn(BASE + case_path(c, not en), page)
                self.assertIn(f'href="{c["url"]}"', page)
                self.assertIn(f'data-url="{BASE + path}"', page)
                self.assertIn(f'href="{path}"', self.files['en.html' if en else 'index.html'])
                if c.get('video'):
                    self.assertNotIn('<video', page)
                    self.assertIn('data-src="https://video.twimg.com/', page)

    def test_invalid_metadata(self):
        for key, value in [('slug', '../escape'), ('video', {'url': 'https://example.org/no.mp4',
                            'seconds': 12, 'source': 'https://example.org/'}),
                           ('promptSource', 'https://user:pwd@example.org/'),
                           ('comparison', [{'model': 'One'}, {'model': 'one'}])]:
            with self.subTest(key=key):
                data = copy.deepcopy(self.data)
                row = data['cases'][0]
                row[key] = value
                if key == 'comparison':
                    row['category'] = '对比'
                with self.assertRaises(ValueError):
                    validate(data)

    def test_costs_and_missing_values(self):
        c = {'comparison': [{'model': 'A&B', 'usdCents': 205, 'minutes': 7}, {'model': 'B'}]}
        table = comparison(c, False)
        for v in ('A&amp;B', '$2.05', '7 分钟', '>—<'):
            self.assertIn(v, table)

    def test_repeated_demo(self):
        rows = [{'id': '1', 'demoUrl': 'https://example.org/show/'},
                {'id': '2', 'demoUrl': 'https://example.org/show'}]
        self.assertEqual(len(list(duplicate_hints(rows))), 1)

    def test_link_policy(self):
        for url in ['http://github.com/', 'https://localhost/', 'https://127.0.0.1/',
                    'https://github.com@invalid.test/', 'https://github.com:9090/',
                    'https://github.com.other.test/']:
            self.assertFalse(permitted(url))
            self.assertEqual(check(url, 'demoUrl'), 'unlisted')
        with patch('check_links.socket.getaddrinfo', return_value=[('', '', '', '', ('127.0.0.1', 443))]):
            self.assertEqual(check('https://github.com/', 'sourceCodeUrl'), 'restricted')
