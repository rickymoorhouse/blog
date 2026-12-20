"""Exercise the restore command without credentials or network access."""
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

import click

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import standard_restore as restore


class RestoreTests(unittest.TestCase):
    def setUp(self):
        self.key = "blog/2024/test/index.md"
        self.uri = restore.PREFIX + "oldkey"
        self.text = '---\ntitle: Test\ndate: 2024-02-01\n---\nA post\n{{<fig "photo.jpg">}}'
        self.entry = {"url": "/blog/2024/test/", "version": restore.publication.source(self.text)[1]}
        self.pages = {restore.publication.digest(self.key): self.entry}
        self.records = {self.key: {"destinations": {"standard-site": {"uri": self.uri}}}}
        self.sources = [(self.key, self.uri, "")]
        self.enterContext(patch("click.echo"))
        self.enterContext(patch.object(Path, "read_text", return_value=self.text))
        self.enterContext(patch.object(restore, "clean_targets"))
        self.enterContext(patch.object(restore.publication, "deployed", return_value=self.pages))
        self.page = self.enterContext(patch.object(restore.publication, "checked_page", return_value=("Live", b"")))
        self.remote = self.enterContext(patch.object(restore.standard, "documents", return_value={}))
        self.confirm = self.enterContext(patch("click.confirm", return_value=True))
        self.login = self.enterContext(patch.object(restore, "sign_in"))
        self.login.return_value.me.did = restore.DID
        self.repo = self.login.return_value.com.atproto.repo

    def execute(self, preview=False):
        restore.run(2024, preview, self.sources, self.records)

    def test_preview_and_cancel(self):
        self.execute(True)
        self.confirm.assert_not_called()
        self.confirm.return_value = False
        self.execute()
        self.confirm.assert_called_once()
        self.login.assert_not_called()

    def test_eligibility(self):
        for remote in ({self.uri: {}}, {"other": {"canonicalUrl": "https://rickymoorhouse.uk/blog/2024/test"}},
                       {"other": {"title": "test"}}):
            self.remote.return_value = remote
            self.execute()
        self.remote.return_value = {}
        restore.run(2023, False, self.sources, self.records)
        restore.run(2024, False, self.sources, {})
        self.page.return_value = ("Changed", None)
        self.execute()
        self.confirm.assert_not_called()
        self.login.assert_not_called()

    def test_account_mismatch(self):
        self.login.return_value.me.did = "did:plc:other"
        with self.assertRaises(click.ClickException):
            self.execute()
        self.repo.create_record.assert_not_called()

    def test_recheck_before_write(self):
        self.remote.side_effect = [{}, {self.uri: {}}]
        with self.assertRaises(click.ClickException):
            self.execute()
        self.repo.create_record.assert_not_called()

    def test_create_at_original_key_and_retry(self):
        def create(params):
            self.remote.return_value = {self.uri: params["record"]}
            return Mock(uri=self.uri)
        self.repo.create_record.side_effect = create
        self.execute()
        self.execute()
        self.repo.create_record.assert_called_once()
        request = self.repo.create_record.call_args.args[0]
        self.assertEqual(request["rkey"], "oldkey")
        self.assertEqual(request["collection"], "site.standard.document")
        self.assertIn("https://rickymoorhouse.uk/blog/2024/test/photo.jpg",
                      request["record"]["content"]["text"]["markdown"])
        self.repo.put_record.assert_not_called()

    def test_uncertain_write_stops_without_resending(self):
        self.repo.create_record.side_effect = TimeoutError()
        with self.assertRaisesRegex(click.ClickException, "could not verify"):
            self.execute()
        self.repo.create_record.assert_called_once()

    def test_gallery(self):
        html = b'<figure data-photo-source=/blog/2024/test/a.jpeg></figure><figure data-photo-source="/other.jpg">'
        body = restore.markdown("---\ntitle: Test\n---\n", {}, self.entry, html)
        self.assertEqual(body, "![](/blog/2024/test/a.jpeg)")


if __name__ == "__main__":
    unittest.main()
