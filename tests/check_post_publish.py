"""Simulate single-post planning, confirmation, retries and public read-back."""
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

import click

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import post_publish as post
import syndication


class PublishTests(unittest.TestCase):
    def setUp(self):
        self.key = "blog/2024/test/index.md"
        self.uri = f"at://{post.DID}/{post.DOCUMENT}/original"
        self.text = '---\ntitle: Test\ndate: 2024-01-01\nsummary: A teaser\n---\nA [post](notes).'
        self.entry = {"url": "/blog/2024/test/", "version": post.site.source(self.text)[1]}
        self.records = {}
        self.remote = {}
        self.enterContext(patch("click.echo"))
        self.enterContext(patch.object(Path, "read_text", return_value=self.text))
        self.enterContext(patch.object(post, "clean_targets"))
        self.enterContext(patch("standard_restore.clean_targets"))
        self.enterContext(patch.object(post.site, "deployed", return_value={post.site.digest(self.key): self.entry}))
        self.page = self.enterContext(patch.object(post.site, "checked_page", return_value=("Live", b"")))
        self.scan = self.enterContext(patch.object(post, "public_records", return_value=self.remote))
        self.confirm = self.enterContext(patch("click.confirm", return_value=True))
        self.login = self.enterContext(patch.object(post, "sign_in"))
        self.login.return_value.me.did = post.DID
        self.repo = self.login.return_value.com.atproto.repo
        self.repo.create_record.side_effect = self.write
        self.repo.put_record.side_effect = self.write

    def write(self, params):
        uri = f"at://{params['repo']}/{params['collection']}/{params.get('rkey', 'new')}"
        self.remote[uri] = {"uri": uri, "cid": "cid1", "value": params["record"]}
        return Mock(uri=uri)

    def execute(self, destination="standard-site", preview=False):
        return post.run(self.key, destination, preview, self.records)

    def setup_talk(self):
        self.key = "talks/2024-test.md"
        self.entry["url"] = "/talks/2024-test/"
        self.enterContext(patch.object(post.site, "deployed", return_value={post.site.digest(self.key): self.entry}))
        self.local = {"path": "content/" + self.key, "title": "Test", "date": "2024-01-01"}
        self.enterContext(patch.object(post.talks, "local_talks", return_value=[self.local]))
        self.presentations = {}
        self.scan.side_effect = lambda c: self.presentations if c == post.talks.PRESENTATION else self.remote

    def test_sifa_creates_delivery_and_repeat_skips(self):
        self.setup_talk()
        self.execute("sifa", preview=True)
        self.login.assert_not_called()
        receipt = self.execute("sifa")
        self.assertEqual(self.execute("sifa"), receipt)
        self.repo.create_record.assert_called_once()
        request = self.repo.create_record.call_args.args[0]
        self.assertEqual(request["collection"], post.talks.DELIVERY)
        self.assertEqual(request["record"]["date"], "2024-01-01")
        self.assertIn("createdAt", request["record"])
        self.assertEqual(request["record"]["links"], [{"type": "id.sifa.defs#linkWriteup",
                          "uri": post.site.SITE + self.entry["url"]}])
        self.repo.put_record.assert_not_called()

    def test_sifa_retains_shared_presentation_and_delivery_details(self):
        self.setup_talk()
        ref = f"at://{post.DID}/{post.talks.PRESENTATION}/shared"
        self.presentations[ref] = {"uri": ref, "value": {"title": "Test"}}
        uri = f"at://{post.DID}/{post.talks.DELIVERY}/existing"
        old = {"$type": post.talks.DELIVERY, "presentationRef": {"uri": ref},
               "eventName": "Summit", "date": "2024-01-01", "createdAt": "2024-01-01T12:00:00Z",
               "links": [{"uri": "https://example.org/slides"}]}
        self.remote[uri] = {"uri": uri, "cid": "original", "value": old}
        receipt = self.execute("sifa")
        self.assertEqual(receipt["presentationUri"], ref)
        self.assertEqual(receipt["uri"], uri)
        params = self.repo.put_record.call_args.args[0]
        self.assertEqual(params["swap_record"], "original")
        self.assertEqual(params["record"]["links"][:-1], old["links"])
        self.assertEqual({k: v for k, v in params["record"].items() if k != "links"},
                         {k: v for k, v in old.items() if k != "links"})
        self.repo.create_record.assert_not_called()

    def test_sifa_conflict_and_missing_receipt_do_not_create(self):
        self.setup_talk()
        uri = f"at://{post.DID}/{post.talks.DELIVERY}/previous"
        self.remote[uri] = {"uri": uri, "value": {"date": "2024-01-02", "title": "Test"}}
        with self.assertRaisesRegex(click.ClickException, "review"):
            self.execute("sifa")
        self.remote.clear()
        self.records[self.key] = {"destinations": {"sifa": {"uri": uri}}}
        with self.assertRaisesRegex(click.ClickException, "review"):
            self.execute("sifa")
        self.login.assert_not_called()

    def test_sifa_rejects_blog_posts(self):
        with self.assertRaisesRegex(click.ClickException, "Only talks"):
            self.execute("sifa")
        self.scan.assert_not_called()

    def test_create_and_recover_unmapped_without_second_send(self):
        first = self.execute()
        self.assertTrue(first["uri"].endswith("/new"))
        self.assertEqual(self.execute(), first)
        self.repo.create_record.assert_called_once()
        self.repo.put_record.assert_not_called()
        self.login.assert_called_once()
        self.assertIn("https://rickymoorhouse.uk/blog/2024/test/notes",
                      self.remote[first["uri"]]["value"]["content"]["text"]["markdown"])

    def test_restore_uses_original_key(self):
        self.records[self.key] = {"destinations": {"standard-site": {"uri": self.uri}}}
        self.assertEqual(self.execute()["uri"], self.uri)
        self.assertEqual(self.repo.create_record.call_args.args[0]["rkey"], "original")
        self.repo.put_record.assert_not_called()

    def test_update_preserves_fields_and_checks_revision(self):
        uri = self.execute()["uri"]
        self.remote[uri]["value"].update(title="Older title", extra="keep")
        self.assertEqual(self.execute()["uri"], uri)
        params = self.repo.put_record.call_args.args[0]
        self.assertEqual(params["swap_record"], "cid1")
        self.assertEqual(params["record"]["extra"], "keep")
        self.assertEqual(params["record"]["title"], "Test")

    def test_microblog_standard_site_rejected_before_lookup(self):
        self.key = "microblog/note.md"
        for preview in (True, False):
            with self.assertRaisesRegex(click.ClickException, "Microblogs"):
                self.execute(preview=preview)
        self.scan.assert_not_called()
        self.login.assert_not_called()

    def test_preview_cancel_and_not_live(self):
        self.execute(preview=True)
        self.confirm.assert_not_called()
        self.confirm.return_value = False
        self.assertIsNone(self.execute())
        self.page.return_value = ("Changed", None)
        with self.assertRaises(ValueError):
            self.execute()
        self.login.assert_not_called()

    def test_duplicate_and_wrong_account(self):
        self.remote.update({name: {"value": {"path": self.entry["url"]}} for name in ("one", "two")})
        with self.assertRaises(click.ClickException):
            self.execute()
        self.remote.clear()
        self.login.return_value.me.did = "other"
        with self.assertRaises(click.ClickException):
            self.execute()
        self.repo.create_record.assert_not_called()

    def test_remote_changed_during_confirmation(self):
        self.scan.side_effect = [{}, {self.uri: {"cid": "changed", "value": {"path": self.entry["url"]}}}]
        with self.assertRaises(click.ClickException):
            self.execute()
        self.repo.create_record.assert_not_called()
        self.repo.put_record.assert_not_called()

    def test_failed_readback(self):
        self.repo.create_record.side_effect = None
        self.repo.create_record.return_value = Mock(uri=self.uri)
        with self.assertRaisesRegex(click.ClickException, "Read-back"):
            self.execute()
        self.repo.create_record.assert_called_once()

    def test_bluesky_only_and_unchanged(self):
        first = self.execute("bluesky")
        self.assertIn("bsky.app", first["url"])
        self.assertEqual(self.repo.create_record.call_args.args[0]["collection"], post.sky.COLLECTION)
        self.assertEqual(self.execute("bluesky"), first)
        self.repo.create_record.assert_called_once()
        self.repo.put_record.assert_not_called()

    def test_bluesky_restoration_and_edit(self):
        uri = f"at://{post.DID}/{post.sky.COLLECTION}/old"
        self.records[self.key] = {"destinations": {"bluesky": {"uri": uri}}}
        self.assertEqual(self.execute("bluesky")["uri"], uri)
        previous = self.remote[uri]["value"]
        previous["text"] = "Older copy"
        self.execute("bluesky")
        updated = self.repo.put_record.call_args.args[0]
        self.assertEqual(updated["swap_record"], "cid1")
        self.assertEqual(updated["record"]["createdAt"], previous["createdAt"])
        self.assertTrue(updated["record"]["text"].startswith("A teaser"))

    def test_unmapped_bluesky_link_cannot_replace_another_post(self):
        uri = f"at://{post.DID}/{post.sky.COLLECTION}/other"
        self.remote[uri] = {"value": {"text": "Another post " + post.site.SITE + self.entry["url"]}}
        with self.assertRaises(click.ClickException):
            self.execute("bluesky")
        self.login.assert_not_called()

    def test_bluesky_rejects_wrong_account_uri(self):
        self.records[self.key] = {"destinations": {"bluesky": {"uri": "at://did:plc:someone/app.bsky.feed.post/key"}}}
        with self.assertRaises(ValueError):
            self.execute("bluesky")
        self.login.assert_not_called()

    def test_duplicate_matching_title_cannot_create_document(self):
        self.remote[self.uri] = {"value": {"title": "Test", "path": "/another/"}}
        with self.assertRaises(click.ClickException):
            self.execute()
        self.login.assert_not_called()

    def test_unexpected_record_id_stops_delivery(self):
        self.records[self.key] = {"destinations": {"standard-site": {"uri": self.uri}}}
        self.repo.create_record.side_effect = None
        self.repo.create_record.return_value = Mock(uri=self.uri + "wrong")
        with self.assertRaises(click.ClickException):
            self.execute()

    def test_cli_accepts_tracked_shows_and_talks(self):
        for key, destination in (("shows/2026-10-as-you-like-it/index.md", "standard-site"),
                                 ("talks/example.md", "bluesky")):
            args = ["syndication.py", "publish", "--post", "content/" + key, "--to", destination, "--preview"]
            with patch.object(sys, "argv", args), patch.object(syndication, "inventory", return_value=[(key, None, "")]), \
                    patch.object(syndication, "load", return_value={}), patch.object(post, "run", return_value=None) as run:
                syndication.main()
                run.assert_called_once_with(key, destination, True, {})

    def test_talks_block_standard_site_before_lookup(self):
        self.key = "talks/example.md"
        for preview in (True, False):
            with self.assertRaisesRegex(click.ClickException, "Talks"):
                self.execute(preview=preview)
        self.scan.assert_not_called()
        self.login.assert_not_called()

    def test_cli_saves_only_verified_receipt_and_keeps_other_destination(self):
        self.records[self.key] = {"destinations": {"bluesky": {"uri": "keep"}}}
        self.enterContext(patch.object(syndication, "inventory", return_value=[(self.key, None, "")]))
        self.enterContext(patch.object(syndication, "load", return_value=self.records))
        save = self.enterContext(patch.object(syndication, "save"))
        args = ["syndication.py", "publish", "--post", "content/" + self.key, "--to", "standard-site"]
        with patch.object(sys, "argv", args + ["--preview"]):
            syndication.main()
        save.assert_not_called()
        with patch.object(sys, "argv", args):
            syndication.main()
        targets = save.call_args.args[0][self.key]["destinations"]
        self.assertEqual(targets["bluesky"]["uri"], "keep")
        self.assertTrue(targets["standard-site"]["url"].endswith("/new"))


if __name__ == "__main__":
    unittest.main()
