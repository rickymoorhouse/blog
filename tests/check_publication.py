"""Production inventory and delivery checks with a simulated HTTP origin."""
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import publication_state as pub
import syndication


class PublicationTests(unittest.TestCase):
    def setUp(self):
        self.key = "blog/2026/test.md"
        self.text = "---\ntitle: Test\ndate: 2020-01-01\n---\nHello"
        self.item = SimpleNamespace(path="content/" + self.key, body="Hello", reading=None,
                                    url="https://example.invalid/", event_id="read")
        self.files = {self.item.path: self.text}
        self.entry = {"url": "/blog/2020/test/", "version": pub.source(self.text)[1]}
        self.pages = {pub.digest(self.key): self.entry}
        self.fetch = self.enterContext(patch.object(pub, "fetch"))

    def test_states(self):
        def state(text, pages=self.pages, seen=()):
            return pub.state(self.key, text, pages, seen)
        self.assertEqual(state(self.text), "Live")
        self.assertEqual(state(self.text + "!"), "Changed")
        self.assertEqual(state(self.text.replace("title:", "atUri: example\nblueskyHash: abc\ntitle:")), "Live")
        self.assertEqual(state(self.text.replace("title:", "draft: true\ntitle:"), None), "Draft")
        self.assertEqual(state(self.text.replace("title:", "publishDate: 2999-12-01\ntitle:")), "Scheduled")
        self.assertEqual(state(self.text, None), "Unknown")
        self.assertEqual(state(self.text, {}), "Unpublished")
        with tempfile.TemporaryDirectory() as tmp, patch.object(pub, "HISTORY", Path(tmp) / "history.json"):
            pub.history(self.pages)
            self.assertEqual(state(self.text, {}, pub.history(None)), "Missing")
            self.assertEqual(state(self.text, None, pub.history(None)), "Unknown")

    def test_dashboard_uses_deployed_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "content" / self.key
            path.parent.mkdir(parents=True)
            path.write_text(self.text)
            self.enterContext(patch.object(syndication, "ROOT", root))
            self.enterContext(patch.object(pub, "HISTORY", root / "history.json"))
            self.enterContext(patch.object(syndication.bluesky_inventory, "scan", return_value={}))
            self.enterContext(patch.object(syndication.standard_inventory, "scan", return_value={}))
            self.enterContext(patch.object(syndication, "inventory", return_value=[(self.key, None, "")]))
            self.enterContext(patch.object(syndication, "load", return_value={}))
            self.enterContext(patch("builtins.print"))
            for expected in ("Live", "Changed", "Missing", "Unknown"):
                if expected == "Changed":
                    path.write_text(self.text + "!")
                if expected == "Missing":
                    self.pages = {pub.digest("other"): self.entry}
                self.fetch.return_value = (404 if expected == "Unknown" else 200,
                                           json.dumps({"schema": 1, "pages": self.pages}).encode())
                syndication.status()
                html = (root / ".preview/syndication.html").read_text()
                self.assertIn(f'data-state="{expected}"', html)
                self.assertIn(f">{expected} 1</button>", html)

    def test_invalid_inventory(self):
        for result in [(404, b""), (200, b"bad"), (200, b'{"schema":1,"pages":{}}')]:
            self.fetch.return_value = result
            self.assertIsNone(pub.deployed())
        self.fetch.side_effect = TimeoutError
        self.assertIsNone(pub.deployed())

    def test_only_matching_html_is_live(self):
        def check():
            return pub.check_item(self.item, self.files, self.pages)
        marker = '<meta name="publication-version" content="{}">'
        self.fetch.return_value = 404, b""
        self.assertEqual(check(), "Missing")
        self.fetch.return_value = 200, b"<html>soft 404</html>"
        self.assertEqual(check(), "Unknown")
        self.fetch.return_value = 200, marker.format("0" * 64).encode()
        self.assertEqual(check(), "Changed")
        self.fetch.return_value = 200, marker.format(self.entry["version"]).encode()
        self.assertEqual(check(), "Live")
        self.assertEqual(self.item.url, pub.SITE + self.entry["url"])
        self.fetch.side_effect = TimeoutError
        self.assertEqual(check(), "Unknown")

    def test_reading_requires_the_correct_event_and_note(self):
        work, event = {"title": "Book"}, {"year": 2020, "book": "book"}
        self.item.reading = (work, event)
        annual = {"url": "/reading/2020/", "version": "f" * 64,
                  "reads": {pub.digest("read"): pub.reading_version(work, event)}}
        self.pages[pub.digest("reading/2020.md")] = annual
        def check():
            return pub.check_item(self.item, self.files, self.pages)
        with patch.object(pub, "verify", return_value="Live") as verify:
            self.assertEqual(check(), "Live")
            self.assertEqual(verify.call_count, 2)
            self.files[self.item.path] += "!"
            self.assertEqual(check(), "Changed")
            self.item.body = ""
            self.assertEqual(check(), "Live")
            event["rating"] = 5
            self.assertEqual(check(), "Changed")


if __name__ == "__main__":
    unittest.main()
