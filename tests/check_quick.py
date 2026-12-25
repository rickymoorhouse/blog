import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock
from contextlib import chdir

sys.path.insert(0, str(Path("scripts/quick").resolve()))
import worker as w


class Quick(unittest.TestCase):
    def setUp(self):
        self.enterContext(chdir(self.enterContext(tempfile.TemporaryDirectory())))
        self.enterContext(patch.object(w, "QUEUE", Path.cwd()))
        self.enterContext(patch.object(w.syndication, "MAP", Path("data/syndication.json")))
        self.enterContext(patch.dict(os.environ, {"GIT_AUTHOR_NAME":"Test","GIT_AUTHOR_EMAIL":"test@example.org",
            "GIT_COMMITTER_NAME":"Test","GIT_COMMITTER_EMAIL":"test@example.org"}))
        self.live = self.enterContext(patch.object(w.site, "deployed", return_value={}))
        self.enterContext(patch.object(w.site, "verify", return_value="Live"))
        self.login = self.enterContext(patch.object(w.post, "sign_in"))
        self.remote = self.enterContext(patch.object(w.post, "public_records", return_value={}))
        self.login.return_value.me.did = w.post.DID
        self.create = self.login.return_value.com.atproto.repo.create_record
        w.git("init", "-q", "-b", "main")
        w.git("init", "--bare", "-q", "origin")
        w.git("remote", "add", "origin", str(Path("origin").resolve()))
        Path("content/microblog").mkdir(parents=True)
        Path("data").mkdir()
        w.syndication.save({})
        w.git("add", "data")
        w.git("commit", "-qm", "base")
        w.git("push", "-qu", "origin", "main")
        self.req = {"id": "a"*32, "text":"Héllo"}
        self.path = Path("a"*32+".json")

    def live_page(self):
        w.drain()
        note, = Path("content/microblog").glob("*.md")
        key = "microblog/" + note.name
        self.live.return_value = {w.site.digest(key): {"version":w.site.source(note.read_text())[1],
            "url":"/microblog/"+note.stem+"/"}}
        self.login.assert_not_called()
        self.remote.assert_not_called()
        return key

    def test_blog_default(self):
        w.submit(self.req)
        w.submit(self.req)
        self.live_page()
        w.drain()
        self.assertTrue(json.loads(self.path.read_text())["done"])
        self.assertEqual(w.git("rev-list","--count","origin/main"),"2")
        self.remote.assert_not_called()
        self.login.assert_not_called()

    def test_explicit_opt_in_and_recovery(self):
        w.submit(dict(self.req,bluesky=True))
        key = self.live_page()
        def lost_reply(params):
            uri = f'at://{w.post.DID}/{w.sky.COLLECTION}/{params["rkey"]}'
            self.remote.return_value[uri] = {"value":params["record"]}
            raise TimeoutError()
        self.create.side_effect = lost_reply
        w.drain()
        w.drain()
        self.create.assert_called_once()
        self.assertTrue(json.loads(self.path.read_text())["done"])
        self.assertIn("bluesky",w.syndication.load()[key]["destinations"])

    def test_busy_checkout_keeps_post_queued(self):
        w.submit(self.req)
        fd = os.open(".", os.O_RDONLY)
        try:
            w.fcntl.flock(fd, w.fcntl.LOCK_EX)
            w.drain()
            self.assertNotIn("errors", json.loads(self.path.read_text()))
            self.assertEqual(w.git("rev-list","--count","origin/main"), "1")
        finally:
            os.close(fd)
        self.live_page()

    def test_pending_map_stays_private(self):
        w.submit(dict(self.req, bluesky=True))
        self.live_page()
        w.syndication.save({"unreviewed": {}})
        w.drain()
        self.login.assert_not_called()
        self.assertFalse(json.loads(self.path.read_text())["done"])
        self.assertNotIn("unreviewed", w.git("show", "origin/main:data/syndication.json"))

    def test_photo(self):
        self.enterContext(patch.object(w, "HOME", Path.cwd()))
        buf = w.BytesIO()
        w.Image.new("RGB", (2200, 40)).save(buf, format="JPEG", comment=b"private")
        key = w.upload(buf.getvalue())["media"]
        self.assertNotIn(b"private", w.photo_bytes(key))
        self.assertEqual(w.Image.open(w.BytesIO(w.photo_bytes(key))).width, 1920)
        req = dict(self.req, text="", media=key)
        self.assertIn("error", w.submit(req))
        w.submit(dict(req, alt="Sea"))
        note = Path("content") / self.live_page()
        image, = Path("static/images/quick").glob("*.jpg")
        self.assertIn(f"![Sea](/images/quick/{image.name})", note.read_text())
        w.git("ls-files", "--error-unmatch", str(image))
        w.drain()
        self.login.assert_not_called()

    def test_invalid(self):
        for extra in ({"bluesky":"true"},{"id":"../test"},{"bluesky":True,"text":"x"*310}):
            self.assertIn("error",w.submit(dict(self.req,**extra)))
        self.assertFalse(self.path.exists())

if __name__ == "__main__":
    unittest.main()
