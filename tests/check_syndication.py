import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from syndication import load, reader_url


class StandardReaderTest(unittest.TestCase):
    def test_example(self):
        uri = "at://did:plc:r53zv4vpzeihop3aliwyejlu/site.standard.document/3n4uxg3fhaa2b"
        self.assertEqual(reader_url(uri), "https://standard-reader.app/a/did:plc:r53zv4vpzeihop3aliwyejlu/3n4uxg3fhaa2b")

    def test_wrong_collection(self):
        with self.assertRaises(ValueError):
            reader_url("at://did:plc:example/app.bsky.feed.post/123")

    def test_mapped_urls(self):
        for key, entry in load().items():
            doc = entry["destinations"].get("standard-site")
            if doc:
                self.assertEqual(reader_url(doc["uri"]), doc["url"], key)


if __name__ == "__main__":
    unittest.main()
