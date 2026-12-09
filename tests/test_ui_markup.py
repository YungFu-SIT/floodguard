from html.parser import HTMLParser
from pathlib import Path
import re
import unittest

UI = Path(__file__).resolve().parents[1] / 'ui'


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.assets = []
        self.labels = []
        self.stack = []
        self.errors = []

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if 'id' in attrs: self.ids.append(attrs['id'])
        for field in ('src', 'href'):
            if attrs.get(field, '').startswith('/assets/'):
                self.assets.append(attrs[field].split('/')[-1])
        if tag == 'label' and 'for' in attrs: self.labels.append(attrs['for'])
        if tag not in ('area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'):
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if not self.stack or self.stack.pop() != tag: self.errors.append(tag)


class MarkupTests(unittest.TestCase):
    def test_all_pages_have_valid_structure_and_linked_controls(self):
        for page, script in [('index.html', 'operator.js'), ('public.html', 'public.js'), ('login.html', 'login.js')]:
            with self.subTest(page=page):
                parser = PageParser()
                parser.feed((UI / page).read_text(encoding='utf-8'))
                self.assertFalse(parser.errors)
                self.assertFalse(parser.stack)
                self.assertEqual(len(parser.ids), len(set(parser.ids)))
                self.assertTrue(set(parser.labels) <= set(parser.ids))
                for asset in parser.assets: self.assertTrue((UI / asset).is_file(), asset)
                scripts = [script] + ([] if script == 'login.js' else ['routes.js'])
                for filename in scripts:
                    references = re.findall(r"byId\('([^']+)'\)", (UI / filename).read_text(encoding='utf-8'))
                    self.assertFalse(set(references) - set(parser.ids), filename)


if __name__ == '__main__':
    unittest.main()
