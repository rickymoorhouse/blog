"""Exercise the Bunny mirror without credentials or network access."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import bunny_mirror as mirror


class MirrorTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for path in ("index.html", "feed.json", ".well-known/following.opml",
                     "pagefind/pagefind.js", "downloads/unlinked.pdf"):
            output = self.root / path
            output.parent.mkdir(exist_ok=True)
            output.write_bytes(b"test")
        self.manifest = b'{"schema":1,"pages":{"id":{}}}'
        (self.root / "publication.json").write_bytes(self.manifest)
        self.files = mirror.local_files(self.root)
        self.files["nested/old photo.jpg"] = 42
        self.files["never-in-git.txt"] = 20
        self.deleted = []
        self.enterContext(patch.object(mirror, "request", side_effect=self.storage))

    def storage(self, method, path):
        if method == "DELETE":
            self.deleted.append(path)
            return b""
        if path == "publication.json":
            return self.manifest
        entries = {}
        for name, size in self.files.items():
            if name.startswith(path):
                part, sep, _ = name[len(path):].partition("/")
                entries[part] = dict(StorageZoneId=923151, StorageZoneName="rm-uk-standard",
                                     ObjectName=part, IsDirectory=bool(sep), Length=size)
        return json.dumps(list(entries.values())).encode()

    def test_only_remote_files_deleted(self):
        mirror.mirror(self.root, apply=True)
        self.assertEqual(self.deleted, ["nested/old photo.jpg", "never-in-git.txt"])

    def test_preview(self):
        mirror.mirror(self.root)
        self.assertFalse(self.deleted)

    def test_incomplete_build(self):
        (self.root / "index.html").unlink()
        with self.assertRaises(ValueError):
            mirror.mirror(self.root, apply=True)
        mirror.request.assert_not_called()

    def test_incomplete_upload(self):
        for size in (0, None):
            if size is None:
                del self.files["feed.json"]
            else:
                self.files["feed.json"] = size
            with self.assertRaises(RuntimeError):
                mirror.mirror(self.root, apply=True)
        self.assertFalse(self.deleted)

    def test_wrong_manifest(self):
        self.manifest = b"stale"
        with self.assertRaisesRegex(RuntimeError, "manifest"):
            mirror.mirror(self.root, apply=True)
        self.assertFalse(self.deleted)

    def test_listing_errors_abort_before_first_delete(self):
        for entry in (dict(ObjectName=".."), dict(StorageZoneId=123), dict(IsDirectory="false")):
            def invalid(method, path):
                if path == "nested/":
                    return json.dumps([{**json.loads(self.storage(method, path))[0], **entry}])
                return self.storage(method, path)
            mirror.request.side_effect = invalid
            with self.assertRaises(ValueError):
                mirror.mirror(self.root, apply=True)
        self.assertFalse(self.deleted)


if __name__ == "__main__":
    unittest.main()
