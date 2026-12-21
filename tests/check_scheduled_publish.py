"""Offline checks for the Mac mini publisher."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import scheduled_publish as job

HEADER = "path,expiryDate,publishDate,draft,kind,section\n"


def row(name, date, draft="false", expiry="0001-01-01T00:00:00Z"):
    return f"content/photos/{name}/index.md,{expiry},{date},{draft},page,photos\n"


class PublisherTests(unittest.TestCase):
    def setUp(self):
        self.state = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(job, "STATE", self.state))
        self.sync = self.enterContext(patch.object(job, "sync", return_value="abc"))
        self.notify = self.enterContext(patch.object(job, "notify"))
        self.live = self.enterContext(patch.object(job.publication, "deployed", return_value={}))
        self.deploy = self.enterContext(patch.object(job, "deploy"))
        self.now = datetime.now(timezone.utc)
        self.listing = HEADER + row("gallery", (self.now - timedelta(minutes=1)).isoformat())
        self.output = self.enterContext(patch.object(job, "output", return_value=self.listing))
        self.key = job.publication.digest("photos/gallery/index.md")

    def test_due_boundary_offsets_drafts_and_expiry(self):
        now = datetime.fromisoformat("2026-12-26T08:00:00+00:00")
        stamp = "2026-12-26T09:00:00+01:00"
        listing = (HEADER + row("due", stamp) + row("draft", stamp, "true")
                   + row("expired", stamp, expiry=stamp)
                   + row("later", "2026-12-26T08:00:01Z"))
        self.assertEqual(list(job.candidates(listing, now, now)), ["photos/due/index.md"])

    def test_dry_run(self):
        job.check(False)
        self.sync.assert_not_called()
        self.deploy.assert_not_called()
        self.assertFalse(list(self.state.iterdir()))

    def test_already_live(self):
        self.live.return_value = {self.key: {"version": "old"}}
        job.check(True)
        self.deploy.assert_not_called()

    def test_offline_does_not_advance(self):
        self.live.return_value = None
        with self.assertRaises(RuntimeError):
            job.check(True)
        self.deploy.assert_not_called()
        checkpoint = json.loads((self.state / "checkpoint.json").read_text())
        self.assertLess(datetime.fromisoformat(checkpoint["checked"]), self.now - timedelta(hours=23))

    def test_catch_up_then_skip(self):
        job.save({"checked": (self.now - timedelta(days=5)).isoformat(), "commit": "abc"})
        self.output.return_value = HEADER + row("gallery", (self.now - timedelta(days=3)).isoformat())
        job.check(True)
        job.check(True)
        self.deploy.assert_called_once()
        self.assertIn(self.key, self.deploy.call_args.args[1])

    def test_retry_partial_upload(self):
        self.live.return_value = {self.key: {"version": "uploaded"}}
        job.save({"checked": (self.now - timedelta(hours=1)).isoformat(), "retry": [self.key]})
        job.check(True)
        self.deploy.assert_called_once()
        self.assertNotIn("retry", json.loads((self.state / "checkpoint.json").read_text()))


class DeploymentTests(unittest.TestCase):
    @patch.object(job.time, "sleep")
    @patch.object(job.publication, "verify", return_value="Missing")
    @patch.object(job.publication, "deployed", return_value={"key": {"version": "new"}})
    @patch.object(job, "sync", return_value="abc")
    @patch.object(job.subprocess, "run")
    def test_verify_page_even_if_manifest_matches(self, run, sync, live, verify, sleep):
        def fake_run(args, **kwargs):
            if args[0] == "./scripts/build.sh":
                public = kwargs["cwd"] / "public"
                public.mkdir(parents=True)
                (public / "publication.json").write_text(json.dumps({"pages": live.return_value}))

        run.side_effect = fake_run
        with tempfile.TemporaryDirectory() as temp, patch.object(job, "STATE", Path(temp)):
            with self.assertRaisesRegex(RuntimeError, "verify"):
                job.deploy("abc", {"key": "photos/gallery/index.md"}, {})
            self.assertEqual(verify.call_count, 3)
            self.assertEqual(json.loads((Path(temp) / "checkpoint.json").read_text())["retry"], ["key"])


if __name__ == "__main__":
    unittest.main()
