"""Offline featured-photo publishing checks."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from atproto_client.models.blob_ref import BlobRef
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import bluesky_photo as bp


class FeaturedTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.key = "photos/test/index.md"
        self.path = root / "content" / self.key
        self.path.parent.mkdir(parents=True)
        self.path.write_text("---\nTitle: Café\nfeatured: b.jpg\n---\n")
        for name, size in [("a.jpg", (16, 20)), ("b.jpg", (24, 32))]:
            Image.new("RGB", size).save(self.path.parent / name)
        self.remote = {}
        self.agent = Mock()
        self.agent.me.did = bp.post.DID
        self.repo = self.agent.com.atproto.repo
        self.repo.upload_blob.side_effect = lambda data: Mock(blob=BlobRef.model_validate(bp.post.cover_blob(data)))
        self.repo.create_record.side_effect = self.create
        self.mock(bp.pub, "ROOT", new=root)
        self.mock(bp.pub, "deployed", return_value={bp.pub.digest(self.key): {"url": "/photos/test/"}})
        self.mock(bp.pub, "state", return_value="Live")
        self.mock(bp.pub, "verify", return_value="Live")
        self.mock(bp.post, "public_records", return_value=self.remote)
        self.mock(bp, "verify_sources", return_value=bp.pub.SITE + "/photos/test/")
        self.login = self.mock(bp.post, "sign_in", return_value=self.agent)
        self.confirm = self.mock(bp.click, "confirm", return_value=True)

    def mock(self, obj, name, **kwargs):
        p = patch.object(obj, name, **kwargs)
        self.addCleanup(p.stop)
        return p.start()

    def create(self, params):
        uri = f'at://{bp.post.DID}/{bp.sky.COLLECTION}/{params["rkey"]}'
        self.remote[uri] = {"value": params["record"]}
        return Mock(uri=uri)

    def publish(self, dry=False, alt="Blue sky"):
        return bp.run(self.key, None, [alt], dry, {}, lambda: {})

    def test_featured_only(self):
        receipt = self.publish()
        record = self.remote[receipt["uri"]]["value"]
        self.assertEqual(receipt["source"], "b.jpg")
        self.assertIn(bp.pub.SITE + "/photos/test/", record["text"])
        image, = record["embed"]["images"]
        self.assertEqual(image["aspectRatio"], {"width": 24, "height": 32})
        self.assertEqual(image["alt"], "Blue sky")
        self.repo.upload_blob.assert_called_once()
        bp.pending_path(self.key).unlink()
        with self.assertRaises(ValueError):
            self.publish()
        self.repo.create_record.assert_called_once()

    def test_recover_typed_record(self):
        receipt = self.publish()
        record = self.remote[receipt["uri"]]["value"]
        facet = record["facets"][0]
        facet["$type"] = "app.bsky.richtext.facet"
        facet["index"]["$type"] = "app.bsky.richtext.facet#byteSlice"
        image = record["embed"]["images"][0]
        image["$type"] = "app.bsky.embed.images#image"
        image["aspectRatio"]["$type"] = "app.bsky.embed.defs#aspectRatio"
        self.assertEqual(self.publish(), receipt)
        image["alt"] = "Edited"
        with self.assertRaises(ValueError):
            self.publish()
        self.repo.create_record.assert_called_once()

    def test_guards(self):
        self.publish(True)
        html = bp.pending_path(self.key).with_name("test.html").read_text()
        self.assertNotIn("a.jpg", html)
        self.assertIn('data-service="bluesky"', html)
        with self.assertRaises(ValueError):
            self.publish(alt="")
        self.confirm.return_value = False
        self.publish()
        with self.assertRaises(ValueError):
            bp.run(self.key, ["a.jpg"], None, True, {}, lambda: {})
        self.path.write_text("---\ntitle: No cover\n---\n")
        with self.assertRaisesRegex(ValueError, "featured"):
            self.publish()
        self.login.assert_not_called()

    def test_collage(self):
        self.path.write_text("---\ntitle: Year\nfeatured: b.jpg\ncollage: [a.jpg, b.jpg, c.jpg]\n---\n")
        page = self.mock(bp.pub, "checked_page")
        fetch = self.mock(bp.pub, "fetch")
        for html in (b"", b'<meta property="og:image" content="https://other.invalid/photos/test/a_hu_1.jpg">',
                     b'<meta property="og:image" content="/images/social-share.png">'):
            page.return_value = ("Live", html)
            with self.assertRaises(ValueError):
                self.publish()
        fetch.assert_not_called()
        page.return_value = ("Live", b'<meta content="/photos/test/a_hu_123.jpg" property="og:image">')
        fetch.return_value = (200, (self.path.parent / "a.jpg").read_bytes())
        receipt = self.publish()
        self.assertEqual(receipt["source"], "/photos/test/a_hu_123.jpg")
        image, = self.remote[receipt["uri"]]["value"]["embed"]["images"]
        self.assertEqual(image["aspectRatio"], {"width": 16, "height": 20})
        self.repo.upload_blob.assert_called_once()
        self.assertEqual(fetch.call_count, 2)

    def test_lost_response(self):
        def timeout(params):
            self.create(params)
            raise TimeoutError
        self.repo.create_record.side_effect = timeout
        with self.assertRaises(bp.click.ClickException):
            self.publish()
        self.assertIn(self.publish()["uri"], self.remote)
        self.repo.create_record.assert_called_once()
        self.repo.upload_blob.assert_called_once()


if __name__ == "__main__":
    unittest.main()
