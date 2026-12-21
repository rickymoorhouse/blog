"""Offline Bluesky reconciliation against simulated public records."""
import sys
from pathlib import Path
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import bluesky_inventory as sky


class BlueskyTests(unittest.TestCase):
    key = "blog/post.md"
    uri = sky.PREFIX + "test"
    url = sky.pub.SITE + "/post/"
    doc = f"at://{sky.DID}/site.standard.document/test"

    def setUp(self):
        self.sources = [(self.key, None, "")]
        self.pages = {sky.pub.digest(self.key): {"url": "/post/"}}
        self.records = {}
        self.checks = {self.key: ("Verified", self.doc)}

    def compare(self, remote):
        return sky.compare(self.sources, self.records, self.pages, self.checks, remote)[self.key][0]

    def test_evidence(self):
        card = {"external": {"uri": self.url, "associatedRefs": [{"uri": self.doc}]}}
        for post in (dict(embed=card), dict(embed={"media": card}),
                     dict(embed={"external": {"associatedRefs": [{"uri": self.doc}]}}),
                     dict(facets=[{"features": [{"uri": self.url + "?ref=test"}]}]),
                     dict(text=f"See ({self.url}).")):
            post.setdefault("text", "")
            self.assertEqual(self.compare({self.uri: sky.references(post)}), "Unrecorded")
        self.assertEqual(self.records, {})
        fake = sky.references({"text": "https://example.org/post/"})
        self.assertEqual(self.compare({self.uri: fake}), "Local only")

    def test_ambiguity(self):
        post = sky.references({"text": self.url})
        self.assertEqual(self.compare({self.uri: post, self.uri+"2": post}), "Review")
        reply = sky.references({"text": self.url, "reply": {}})
        self.assertEqual(self.compare({self.uri: reply}), "Review")
        self.sources.append(("blog/other.md", None, ""))
        self.pages[sky.pub.digest("blog/other.md")] = {"url": "/post/"}
        self.checks["blog/other.md"] = ("Unpublished", None)
        self.assertEqual(self.compare({self.uri: post}), "Review")

    def test_saved(self):
        self.records[self.key] = {"destinations": {"bluesky": {"uri": self.uri}}}
        self.assertEqual(self.compare({}), "Missing remotely")
        self.assertEqual(self.compare(None), "Unknown")
        post = sky.references({"text": self.url})
        self.assertEqual(self.compare({self.uri: post}), "Matched")
        self.assertEqual(self.compare({self.uri+"2": post}), "Review")
        self.records["other"] = self.records[self.key]
        self.assertEqual(self.compare({self.uri: post}), "Review")

    def test_excluded_reply_does_not_hide_new_conflicts(self):
        reply_uri = sky.PREFIX + "reply"
        self.records[self.key] = {"destinations": {"bluesky": {
            "uri": self.uri, "excludedReplies": [reply_uri]}}}
        root = sky.references({"text": self.url})
        reply = sky.references({"text": self.url, "reply": {}})
        remote = {self.uri: root, reply_uri: reply}
        self.assertEqual(self.compare(remote), "Matched")
        self.assertEqual(self.compare({**remote, sky.PREFIX + "other": reply}), "Review")
        self.assertEqual(self.compare({reply_uri: reply}), "Review")
        self.assertEqual(self.compare({self.uri: root, reply_uri: root}), "Review")

    def test_incomplete_scan(self):
        with patch.object(sky, "public_records", side_effect=OSError("offline")):
            self.assertIsNone(sky.scan())
        with patch.object(sky, "public_records", return_value={self.uri: {"value": {}}}):
            self.assertIsNone(sky.scan())


if __name__ == "__main__":
    unittest.main()
