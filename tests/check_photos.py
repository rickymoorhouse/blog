"""Offline checks for the photo dashboard and build inventory."""
from datetime import date
from hashlib import sha256
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import grain
import photo_preview
import publication_state as pub
import syndication


class PhotoTests(unittest.TestCase):
    key = "photos/example/index.md"
    text = "---\nTitle: London\ndate: 2020-01-01\n---\nBody"

    def test_publication(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(pub, "ROOT", Path(tmp)):
            path = Path(tmp) / "content" / self.key
            path.parent.mkdir(parents=True)
            image = path.with_name("a.JPG")
            image.write_bytes(b"first")
            files = pub.photo_files(path)
            html = b'<a class=glightbox href=/content/photos/example/a.JPG><img src=preview.webp></a>'
            images = pub.rendered_images(path, html, Path(tmp), files)
            version = pub.photo_version(pub.source(self.text)[1], files)
            pages = {pub.digest(self.key): dict(version=version, images=images)}
            self.assertEqual(pub.state(self.key, self.text, {}), "Unknown")
            self.assertEqual(pub.state(self.key, self.text, pages), "Live")
            receipt = self.text.replace("Title:", "bsky: example\nTitle:")
            self.assertEqual(pub.state(self.key, receipt, pages), "Live")
            self.assertEqual(pub.state(self.key, self.text + "!", pages), "Changed")
            extra = image.with_name("b.jpeg")
            extra.write_bytes(b"second")
            self.assertEqual(pub.state(self.key, self.text, pages), "Changed")
            extra.unlink()
            image.write_bytes(b"changed")
            self.assertEqual(pub.state(self.key, self.text, pages), "Changed")
            with self.assertRaises(ValueError):
                pub.rendered_images(path, html, Path(tmp), files)
            image.unlink()
            self.assertEqual(pub.state(self.key, self.text, pages), "Changed")

    def test_external(self):
        text = "---\nLink: https://instagram.com/example\n---\n"
        self.assertEqual(pub.state("photos/link.md", text, None), "External")

    def setUp(self):
        self.hash = sha256(b"a").hexdigest()
        self.item = dict(itemUri="i", photoUri="p", position=0, blobCid="export")
        self.gallery = dict(uri="g", title="Photos from London", date=date(2020, 1, 2),
                            links=set(), items=[self.item])
        self.local = grain.local_photo(self.key, dict(title="London", date="2020-01-01"),
                                       {"a.jpg": self.hash, "b.jpg": pub.digest("b")}, {},
                                       {pub.digest(self.key): dict(url="/photos/london/")})

    def test_suggestions(self):
        for kind in ("title", "link", "bytes", "none"):
            self.gallery.update(title="London" if kind == "title" else "Other",
                                links={self.local["url"]} if kind == "link" else set())
            self.item["blobCid"] = grain.cid(self.hash) if kind == "bytes" else "other"
            report, extras = grain.reconcile({self.key: self.local}, {"g": self.gallery})
            self.assertEqual(report[self.key][0], "Local only" if kind == "none" else "Review")
            self.assertEqual(bool(extras), kind == "none")
            self.assertEqual(self.local["receipt"], {})

    def test_approved_subset(self):
        self.local["receipt"] = dict(uri="g", items=[dict(self.item, source="a.jpg", sourceHash=self.hash)])
        self.assertEqual(grain.compare(self.local, self.gallery)[0], "Changed")
        with patch.dict(self.local["receipt"], backlinkRequired=False), patch.dict(self.local, url=None):
            self.assertEqual(grain.compare(self.local, self.gallery), ("Matched", "1 of 2 photos · No backlink"))
            with patch.dict(self.item, position=2):
                self.assertEqual(grain.compare(self.local, self.gallery)[0], "Changed")
        self.gallery["links"].add(self.local["url"])
        self.assertEqual(grain.compare(self.local, self.gallery)[0], "Matched")
        for field in self.item:
            with patch.dict(self.item, {field: 9}):
                self.assertEqual(grain.compare(self.local, self.gallery)[0], "Changed")
        report, _ = grain.reconcile({self.key: self.local}, {})
        self.assertEqual(report[self.key][0], "Review")

    def test_comparison_uses_gallery_order_and_loads_on_demand(self):
        records = [
            {"g": dict(title="London & nearby", createdAt="2020-01-02")},
            {p: {"photo": {"ref": {"$link": p}}} for p in ("first", "second")},
            {"i2": dict(item="second", gallery="g", position=1),
             "i1": dict(item="first", gallery="g", position=0)},
        ]
        with patch.object(grain, "collection", side_effect=records), \
                patch.object(grain, "repository_server", return_value="https://pds.example"):
            gallery = grain.galleries()["g"]
        html = syndication.comparison(gallery, self.key, self.local)
        self.assertLess(html.index("cid=first"), html.index("cid=second"))
        self.assertIn("London &amp; nearby", html)
        self.assertIn("a.jpg", html)
        self.assertIn('data-src="https://pds.example/xrpc/com.atproto.sync.getBlob?', html)
        self.assertNotIn(" src=", html)
        self.assertNotIn("file://", syndication.comparison(gallery))

    def test_preview(self):
        with self.assertRaises(ValueError):
            photo_preview.selection(self.local, [])
        for invalid in (["a.jpg", "a.jpg"], ["../other.jpg"]):
            with self.assertRaises(ValueError):
                photo_preview.selection(self.local, invalid)
        self.assertEqual(photo_preview.plan(self.local, {}, ["a.jpg"]), "Create gallery")
        self.local["receipt"] = dict(uri="g", backlinkRequired=False,
                                     items=[dict(self.item, source="a.jpg", sourceHash=self.hash)])
        self.assertEqual(photo_preview.selection(self.local, None), ["a.jpg"])
        remote = {"g": self.gallery}
        self.assertTrue(photo_preview.plan(self.local, remote, ["a.jpg"]).startswith("Skip"))
        self.assertTrue(photo_preview.plan(self.local, remote, ["b.jpg", "a.jpg"]).startswith("Review"))

    def test_export(self):
        from io import BytesIO
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "original.jpg"
            image = Image.new("RGB", (200, 100))
            exif = image.getexif()
            exif[274] = 6
            exif[270] = "Private"
            image.save(path, exif=exif)
            before = path.read_bytes()
            data = photo_preview.export(path)
            with Image.open(BytesIO(data)) as result:
                self.assertEqual(result.size, (100, 200))
                self.assertFalse(result.getexif())
            self.assertEqual(before, path.read_bytes())
            self.assertLessEqual(len(data), 1_000_000)

    def test_incomplete_scan(self):
        sources = [(self.key, None, "")]
        with patch.object(grain, "collection", side_effect=[{}, {}, {"item": {"item": "gone"}}]), \
                patch.object(Path, "read_text", return_value=self.text), \
                patch.object(pub, "photo_files", return_value={}):
            _, report, extras = syndication.photo_report(sources, {}, {})
            self.assertEqual(report[self.key][0], "Unknown")
            self.assertFalse(extras)


if __name__ == "__main__":
    unittest.main()
