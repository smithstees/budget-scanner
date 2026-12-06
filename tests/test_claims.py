"""User-facing pages and alerts do not keep the retired claims."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BANNED = (
    '80-200',
    '80–200',
    'Take HALF',
    'sell half',
    'etOffset',
    'Real time data',
    'real time data',
    'day?.open',
    'day?.close',
)


class ClaimTests(unittest.TestCase):
    def test_banned_claims_are_gone(self):
        offenders = []
        for path in ROOT.rglob('*'):
            if not path.is_file() or '.git' in path.parts or 'tests' in path.parts:
                continue
            if path.suffix not in {'.py', '.html', '.md', '.js', '.yml'}:
                continue
            text = path.read_text(errors='ignore')
            for phrase in BANNED:
                if phrase in text:
                    offenders.append(f'{path.relative_to(ROOT)}: {phrase}')
        self.assertEqual(offenders, [])

    def test_duplicate_pages_redirect_to_the_root_scanner(self):
        app = (ROOT / 'app.html').read_text()
        docs = (ROOT / 'docs' / 'index.html').read_text()
        self.assertIn('url=index.html', app)
        self.assertIn('url=../index.html', docs)
        canonical = (ROOT / 'index.html').read_text()
        self.assertIn('Sell the whole contract if it is up 50% from your entry, or down 60%', canonical)
        self.assertIn("timeZone: 'America/New_York'", canonical)


if __name__ == '__main__':
    unittest.main()
