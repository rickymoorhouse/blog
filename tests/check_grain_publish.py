"""Exercise confirmation and recovery without network access."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
from atproto_client.models.blob_ref import BlobRef
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import grain_publish as gp
import photo_delivery as delivery


class PublishTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / ".preview/grain").mkdir(parents=True)
        path = root / "example.jpg"
        Image.new("RGB", (20, 30)).save(path)
        self.photo = delivery.Photo(path.name, "source", delivery.export(path), "A test image")
        self.key = "photos/test/index.md"
        self.url = "https://rickymoorhouse.uk/photos/test/"
        self.proposal = ("Create gallery", [], [self.photo], "Test", "Café\n" + self.url, self.url)
        self.agent = Mock()
        self.agent.me.did = gp.DID
        self.repo = self.agent.com.atproto.repo
        self.repo.upload_blob.return_value.blob = BlobRef.model_validate(gp.cover_blob(self.photo.data))
        self.remote = {}
        self.repo.apply_writes.side_effect = self.apply
        self.mock(gp.pub, "ROOT", new=root)
        self.preview = self.mock(gp, "preview", return_value=self.proposal)
        self.login = self.mock(gp, "sign_in", return_value=self.agent)
        self.confirm = self.mock(gp.click, "confirm", return_value=True)
        self.verify = self.mock(gp, "verify_sources", return_value=self.url)
        self.mock(gp.grain, "collection", side_effect=lambda name: self.remote.get("social.grain." + name, {}))

    def mock(self, obj, name, **kwargs):
        p = patch.object(obj, name, **kwargs)
        self.addCleanup(p.stop)
        return p.start()

    def apply(self, request):
        payload = request.model_dump(by_alias=True, exclude_none=True)
        self.assertEqual(payload["repo"], gp.DID)
        self.assertEqual(len(payload["writes"]), 1 + 2 * len(self.preview.return_value[2]))
        for write in payload["writes"]:
            self.assertEqual(write["$type"], "com.atproto.repo.applyWrites#create")
            nsid = write["collection"]
            uri = f'at://{gp.DID}/{nsid}/{write["rkey"]}'
            self.assertNotIn(uri, self.remote.setdefault(nsid, {}))
            self.remote[nsid][uri] = write["value"]

    def publish(self, dry=False):
        return gp.run(self.key, [self.photo.name], None, dry, {}, lambda: {})

    def test_preview_and_decline(self):
        self.publish(True)
        self.confirm.assert_not_called()
        self.confirm.return_value = False
        self.publish()
        self.login.assert_not_called()
        self.repo.upload_blob.assert_not_called()
        self.assertFalse(gp.pending_path(self.key).exists())

    def test_blocked(self):
        for action, notes, photos in [("Review", [], [self.photo]), ("Create gallery", ["Missing alt"], [self.photo]),
                                     ("Create gallery", [], [self.photo] * 2)]:
            self.preview.return_value = (action, notes, photos, *self.proposal[3:])
            with self.assertRaises(ValueError):
                self.publish()
        self.confirm.assert_not_called()

    def test_recheck(self):
        self.agent.me.did = "wrong"
        with self.assertRaises(ValueError):
            self.publish()
        self.agent.me.did = gp.DID
        self.verify.return_value = "changed"
        with self.assertRaises(ValueError):
            self.publish()
        self.repo.upload_blob.assert_not_called()

    def test_delivery(self):
        receipt = self.publish()
        gallery = self.remote[gp.GALLERY][receipt["uri"]]
        index = gallery["facets"][0]["index"]
        self.assertEqual(gallery["description"].encode()[index["byteStart"]:index["byteEnd"]].decode(), self.url)
        item = receipt["items"][0]
        photo = self.remote[gp.PHOTO][item["photoUri"]]
        self.assertEqual(photo["aspectRatio"], {"width": 20, "height": 30})
        self.assertEqual(photo["alt"], self.photo.alt)
        self.assertEqual(self.remote[gp.ITEM][item["itemUri"]]["gallery"], receipt["uri"])
        self.assertNotIn("location", gallery)

    def test_ordered_gallery(self):
        photos = [delivery.Photo(f"{n}.jpg", str(n), self.photo.data, f"Photo {n}")
                  for n in [3, 1, 4, 2, 0]]
        self.preview.return_value = (*self.proposal[:2], photos, *self.proposal[3:])
        receipt = self.publish()
        self.verify.assert_called_once_with(self.key, photos)
        self.repo.apply_writes.assert_called_once()
        for rank, (photo, item) in enumerate(zip(photos, receipt["items"], strict=True)):
            self.assertEqual(item["source"], photo.name)
            self.assertEqual(self.remote[gp.PHOTO][item["photoUri"]]["alt"], photo.alt)
            link = self.remote[gp.ITEM][item["itemUri"]]
            self.assertEqual((link["gallery"], link["item"], link["position"]),
                             (receipt["uri"], item["photoUri"], rank))
        self.remote[gp.ITEM].popitem()
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            self.publish()
        self.repo.apply_writes.assert_called_once()

    def test_lost_response(self):
        second = delivery.Photo("second.jpg", "second", self.photo.data, "Another photo")
        self.preview.return_value = (*self.proposal[:2], [second, self.photo], *self.proposal[3:])

        def timeout(request):
            self.apply(request)
            raise TimeoutError
        self.repo.apply_writes.side_effect = timeout
        with self.assertRaises(gp.click.ClickException):
            self.publish()
        self.assertTrue(self.publish()["uri"] in self.remote[gp.GALLERY])
        self.assertEqual(self.repo.upload_blob.call_count, 2)
        self.repo.apply_writes.assert_called_once()


if __name__ == "__main__":
    unittest.main()
