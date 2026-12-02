"""Phone pushes read NTFY_TOPIC from the environment and skip when it is blank."""
import os
import subprocess
import sys
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CHECK = textwrap.dedent(
    """
    import sys, types
    from unittest.mock import patch
    import config, scanner, live_scanner, wheel_scanner

    topic = (os.environ.get("NTFY_TOPIC") or "").strip()
    assert config.NTFY_TOPIC == topic, config.NTFY_TOPIC
    assert scanner.NTFY_TOPIC == topic
    assert live_scanner.NTFY_TOPIC == topic
    assert wheel_scanner.NTFY_TOPIC == topic

    calls = []

    def capture(req, timeout=10):
        calls.append(req.full_url)
        class Response:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
        return Response()

    sig = {
        "trend": "BULLISH", "ticker": "X", "tier": "STRONG", "score": 80,
        "price": 5.0, "chg": 1.0, "rsi": 30, "rel_vol": 2.0, "atr_pct": 1.0,
        "contract_type": "CALL", "strike": 6.0, "est_cost": 0.2,
        "entry_ask": 0.2, "change_pct": 1.0, "day_low": 4.5, "day_high": 5.2,
        "day_pos": 0.5, "expiry": "2026-12-01",
    }
    with patch("urllib.request.urlopen", capture):
        scanner.push_signal(sig)
        scanner.push_summary([], 0)
        scanner.push_summary([{"ticker": "X", "score": 80}], 1)
        live_scanner.push_signal(sig)
        live_scanner.push_summary([], 0)
        live_scanner.push_summary([{"ticker": "X", "score": 80}], 1)
        wheel_scanner.push("t", "b")

    fake = types.ModuleType("requests")
    posts = []
    def post(url, *args, **kwargs):
        posts.append(url)
    fake.post = post
    sys.modules["requests"] = fake
    import chatty_scanner
    assert chatty_scanner.NTFY_TOPIC == topic
    chatty_scanner.send_notification("t", "b")

    expected = f"https://ntfy.sh/{topic}" if topic else ""
    urls = calls + posts
    print("CALLS", len(urls))
    if topic:
        assert urls and all(url == expected for url in urls), urls
    else:
        assert urls == [], urls
    """
)
# The child script uses os.environ; import it inside the child via the header below.
CHECK = "import os\n" + CHECK


class NtfyTopicTests(unittest.TestCase):
    def _run(self, value):
        env = os.environ.copy()
        env.pop("NTFY_TOPIC", None)
        if value is not None:
            env["NTFY_TOPIC"] = value
        return subprocess.run(
            [sys.executable, "-c", CHECK],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_tracked_sources_have_no_default_topic(self):
        patterns = (
            'os.environ.get("NTFY_TOPIC",',
            "os.environ.get('NTFY_TOPIC',",
            "get('NTFY_TOPIC',",
            'get("NTFY_TOPIC",',
        )
        offenders = []
        for path in ROOT.rglob("*"):
            if not path.is_file() or ".git" in path.parts:
                continue
            if path.resolve() == Path(__file__).resolve():
                continue
            if path.suffix not in {".py", ".yml", ".yaml", ".js", ".md", ".html", ".json"}:
                continue
            text = path.read_text(errors="ignore")
            if any(pattern in text for pattern in patterns):
                offenders.append(str(path))
        self.assertEqual(offenders, [])

    def test_unset_skips_without_request(self):
        result = self._run(None)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn("No NTFY_TOPIC set; skipping push", result.stdout)
        self.assertIn("CALLS 0", result.stdout)

    def test_blank_and_whitespace_skip(self):
        for value in ("", "   ", "\n"):
            result = self._run(value)
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            self.assertIn("CALLS 0", result.stdout)

    def test_topic_comes_from_environment(self):
        result = self._run("  unit-test-topic  ")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn("CALLS 8", result.stdout)
        self.assertNotIn("skipping push", result.stdout)


if __name__ == "__main__":
    unittest.main()
