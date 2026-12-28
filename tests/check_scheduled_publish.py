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
    def test_agent_runs_mise_task(self):
        with patch.object(job.shutil, "which", return_value="/bin/mise"):
            self.assertEqual(job.agent()["ProgramArguments"],
                             ["/bin/mise", "run", "scheduled-publish", "--publish"])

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

    def test_change_without_due_posts_deploys_once(self):
        self.output.return_value = HEADER
        job.save({"checked": self.now.isoformat(), "deployed_commit": "old"})
        job.check(True)
        job.check(True)
        self.deploy.assert_called_once()
        self.assertEqual(self.deploy.call_args.args[:2], ("abc", {}))
        self.live.assert_not_called()

    def test_legacy_checkpoint_bootstraps_once(self):
        self.output.return_value = HEADER
        job.save({"checked": self.now.isoformat(), "commit": "abc"})
        job.check(True)
        job.check(True)
        self.deploy.assert_called_once()

    def test_failed_commit_retries_without_another_push(self):
        self.output.return_value = HEADER
        self.deploy.side_effect = [RuntimeError("failed"), None]
        with self.assertRaises(RuntimeError):
            job.check(True)
        job.check(True)
        self.assertEqual(self.deploy.call_count, 2)

    def test_commit_and_due_together(self):
        job.check(True)
        self.deploy.assert_called_once()
        self.assertIn(self.key, self.deploy.call_args.args[1])

    def test_already_live(self):
        job.save({"checked": (self.now - timedelta(hours=1)).isoformat(), "deployed_commit": "abc"})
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
        job.save({"checked": (self.now - timedelta(days=5)).isoformat(), "deployed_commit": "abc"})
        self.output.return_value = HEADER + row("gallery", (self.now - timedelta(days=3)).isoformat())
        job.check(True)
        job.check(True)
        self.deploy.assert_called_once()
        self.assertIn(self.key, self.deploy.call_args.args[1])

    def test_attempt_failure_and_recovery(self):
        self.output.return_value = HEADER
        self.sync.side_effect = RuntimeError("Cannot sync")
        with patch.object(sys, "argv", ["publisher", "--publish"]), patch.object(job.os, "chdir"), patch.dict(job.os.environ):
            with self.assertRaises(RuntimeError):
                job.main()
            self.assertEqual((self.state/"failure").read_text(), "Cannot sync")
            datetime.fromisoformat((self.state/"attempted").read_text())
            self.sync.side_effect = None
            job.main()
            self.assertFalse((self.state/"failure").exists())
            checkpoint = self.state/"checkpoint.json"
            deployed = json.loads(checkpoint.read_text())["deployed_at"]
            job.main()
            self.assertEqual(json.loads(checkpoint.read_text())["deployed_at"], deployed)
            self.deploy.assert_called_once()

    def test_retry_partial_upload(self):
        self.live.return_value = {self.key: {"version": "uploaded"}}
        job.save({"checked": (self.now - timedelta(hours=1)).isoformat(), "deployed_commit": "abc", "retry": [self.key]})
        job.check(True)
        self.deploy.assert_called_once()
        self.assertNotIn("retry", json.loads((self.state / "checkpoint.json").read_text()))


class DeploymentTests(unittest.TestCase):
    def test_old_manifest_cannot_confirm_template_only_deployment(self):
        manifest = {"schema": 1, "deployment": "old",
                    "pages": {"a" * 64: {"url": "/example/", "version": "b" * 64}}}
        with patch.object(job.publication, "fetch", return_value=(200, json.dumps(manifest))):
            self.assertIsNone(job.publication.deployed(deployment="new"))
            self.assertEqual(job.publication.deployed(deployment="old"), manifest["pages"])
            self.assertEqual(job.publication.deployed(), manifest["pages"])


    @patch.object(job.time, "sleep")
    @patch.object(job.publication, "verify", return_value="Missing")
    @patch.object(job.publication, "deployed", return_value={"key": {"version": "new"}})
    @patch.object(job, "sync", return_value="abc")
    @patch.object(job.subprocess, "run")
    def test_verify_page_even_if_manifest_matches(self, run, sync, live, verify, sleep):
        def fake_run(args, **kwargs):
            if args[0] == "./scripts/deploy.sh":
                self.assertEqual(args, ["./scripts/deploy.sh", "production"])
                manifest = json.loads((kwargs["cwd"] / "public/publication.json").read_text())
                self.assertTrue(manifest["deployment"])
            if args[0] == "./scripts/build.sh":
                public = kwargs["cwd"] / "public"
                public.mkdir(parents=True)
                (public / "publication.json").write_text(json.dumps({"pages": live.return_value}))

        run.side_effect = fake_run
        with tempfile.TemporaryDirectory() as temp, patch.object(job, "STATE", Path(temp)):
            with self.assertRaisesRegex(RuntimeError, "verify"):
                job.deploy("abc", {"key": "photos/gallery/index.md"}, {})
            self.assertEqual(verify.call_count, 3)
            self.assertEqual(run.call_args.args[0], ["./scripts/deploy.sh", "production"])
            self.assertEqual(json.loads((Path(temp) / "checkpoint.json").read_text())["retry"], ["key"])


if __name__ == "__main__":
    unittest.main()
