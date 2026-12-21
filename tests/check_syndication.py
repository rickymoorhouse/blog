import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from syndication import dashboard_date, load, reader_url
from standard_inventory import compare, digest


class DashboardTests(unittest.TestCase):
    def test_publication_dates(self):
        headers = ["title: Undated", "date: 2026-05-01\n---",
                   "Date: 2026-05-01T03:00:00+02:00",
                   "date: 2020-01-01\npublishDate: 2026-05-01T01:30:00Z"]
        dates = [dashboard_date(header) for header in headers]
        self.assertEqual(sorted(dates, reverse=True), dates[::-1])
        self.assertEqual(dates[1][1], "2026-05-01")
        self.assertEqual(dashboard_date("date: invalid")[1], "Undated")


class ReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.sources = [("blog/post.md", None, "")]
        self.pages = {digest("blog/post.md"): {"url": "/blog/example/"}}
        self.remote = {"id": {"canonicalUrl": "https://rickymoorhouse.uk/blog/example"}}
        self.records = {"blog/post.md": {"destinations": {"standard-site": {"uri": "id"}}}}

    def test_microblogs_are_not_missing_standard_site_deliveries(self):
        key = "microblog/note.md"
        pages = {digest(key): {"url": "/microblog/note/"}}
        checks, _ = compare([(key, None, "")], {}, pages, {})
        self.assertEqual(checks[key][0], "Not applicable")

    def test_talks_keep_historical_ids_without_becoming_restore_candidates(self):
        key = "talks/event.md"
        records = {key: self.records["blog/post.md"]}
        for remote in ({}, self.remote, None):
            checks, unmatched = compare([(key, "id", "")], records, {}, remote)
            self.assertEqual(checks[key], ("Not applicable", "id"))
            self.assertFalse(unmatched)

    def test_presence(self):
        for records, remote, expected in [
            (self.records, self.remote, "Verified"),
            (self.records, {}, "Missing remotely"),
            ({}, self.remote, "Unrecorded"),
            ({}, {}, "Unpublished"),
            (self.records, None, "Unknown"),
        ]:
            checks, unmatched = compare(self.sources, records, self.pages, remote)
            self.assertEqual(checks["blog/post.md"][0], expected)
            self.assertFalse(unmatched)

    def test_ambiguous_or_external_candidates(self):
        duplicate = dict(self.remote, other={"path": "/blog/example/"})
        checks, unmatched = compare(self.sources, {}, self.pages, duplicate)
        self.assertEqual(checks["blog/post.md"][0], "Check map")
        self.assertEqual(unmatched, {"id", "other"})
        foreign = {"id": {"canonicalUrl": "https://example.org/blog/example/"}}
        checks, unmatched = compare(self.sources, {}, self.pages, foreign)
        self.assertEqual(checks["blog/post.md"][0], "Unpublished")
        self.assertEqual(unmatched, {"id"})

    def test_missing_production_inventory_cannot_prove_absence(self):
        checks, unmatched = compare(self.sources, {}, None, self.remote)
        self.assertEqual(checks["blog/post.md"][0], "Unknown")
        self.assertEqual(unmatched, {"id"})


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
