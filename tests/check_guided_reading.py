"""Exercise authoring and publication without a network, account or remote."""
from contextlib import chdir
import datetime
import os
import tempfile
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from click.testing import CliRunner

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import add_book
import atmosphere
import reading_publish as publish


class FakeRepo:
    def __init__(self):
        self.records = {}
        self.writes = 0

    def list_records(self, params):
        item = self.records.get(params["collection"])
        return SimpleNamespace(records=[item] if item else [], cursor=None)

    def create_record(self, params):
        name = params["collection"]
        assert name not in self.records
        self.writes += 1
        self.records[name] = SimpleNamespace(uri=f"at://did:plc:reader/{name}/123",
                                             value=params["record"], cid="first")
        return self.records[name]

    def put_record(self, params):
        old = self.records[params["collection"]]
        assert params["swap_record"] == old.cid
        self.writes += 1
        old.cid = str(self.writes)
        old.value = params["record"]
        return old


class GuidedTests(unittest.TestCase):
    def setUp(self):
        self.runner = CliRunner()
        self.enterContext(chdir(self.enterContext(tempfile.TemporaryDirectory())))
        self.enterContext(patch.dict(os.environ, {k: v for k, v in os.environ.items()
                                                  if not k.startswith("GIT_")}, clear=True))
        self.enterContext(patch.object(add_book, "ROOT", Path.cwd()))
        self.lookup = self.enterContext(patch.object(add_book, "lookup_isbns", return_value=[]))
        self.repo = FakeRepo()
        agent = SimpleNamespace(me=SimpleNamespace(did="did:plc:reader", handle="reader.test"),
                                com=SimpleNamespace(atproto=SimpleNamespace(repo=self.repo)))
        self.login = self.enterContext(patch.object(atmosphere, "login", return_value=agent))
        self.enterContext(patch.object(publish, "select_hive", return_value="bk_test"))
        for path in ("content/reading", "content/microblog", "data/reading"):
            Path(path).mkdir(parents=True)
        Path(publish.CAT).write_text(add_book.records_json({
            "the-map": {"title": "The Map", "author": "Author", "sources": ["books.json#1"]}}))
        Path(publish.EVENTS).write_text(add_book.records_json({
            "2000-the-map": {"book": "the-map", "year": 2000, "sources": ["books.json#1/yearRead/1"]}}))
        Path("data/books.json").write_text('{"books":[{"yearRead":["2000"]}]}')
        publish.git("init", "-q")
        publish.git("add", ".")
        publish.git("-c", "core.hooksPath=/dev/null", "-c", "user.name=Test",
                    "-c", "user.email=test@example.invalid", "commit", "-qm", "baseline")
        self.key = f"{datetime.date.today().year}-the-map"

    def run_command(self, command, answers, *args):
        result = self.runner.invoke(command, args, input=answers)
        if result.exception:
            self.fail(f"{result.output} {result.exception!r}")
        return result.output

    def add(self, answers="Map\n\n5\nA review\n\n"):
        return self.run_command(add_book.main, answers)

    def test_reread_and_publication(self):
        self.assertIn("reread", self.add("Map\n\n7\n5\nA review\n\n"))
        self.lookup.assert_not_called()
        publish.git("add", ".")
        Path("unrelated.md").write_text("private draft")
        before = publish.git("write-tree")
        preview = self.run_command(atmosphere.main, "", "--preview")
        self.assertIn("A review", preview)
        self.assertIn("Standard.site", preview)
        self.assertEqual(before, publish.git("write-tree"))
        self.login.assert_not_called()
        self.run_command(atmosphere.main, "y\ny\ny\ny\n")
        self.assertEqual(self.repo.writes, 2)
        book = self.repo.records[publish.BOOK].value
        self.assertEqual((book["stars"], book["review"]), (10, "A review"))
        self.assertIn("atUri:", publish.snapshot(next(Path("content/microblog").glob("*.md"))))
        self.assertIn("bookHiveUri", publish.snapshot(publish.CAT))
        self.assertEqual(publish.git("diff"), "")
        self.assertNotIn("unrelated", publish.git("diff", "--cached", "--name-only"))
        self.run_command(atmosphere.main, "y\ny\ny\ny\n")
        self.assertEqual(self.repo.writes, 2)

    def test_offline_new_book(self):
        self.add("New book\nNew author\n0\n\n\n\n")
        self.assertFalse(list(Path("content/microblog").iterdir()))
        publish.git("add", ".")
        self.run_command(atmosphere.main, "y\ny\n")
        self.assertNotIn("stars", self.repo.records[publish.BOOK].value)

    def test_cancel_and_collision(self):
        self.add("Map\n\n\nNote only\nn\n")
        self.assertFalse(publish.git("status", "--porcelain"))
        path = Path(f"content/microblog/{datetime.date.today()}-the-map.md")
        path.write_text("draft")
        result = self.runner.invoke(add_book.main, input="Map\n\n4\n\n\nn\n")
        self.assertNotEqual(result.exit_code, 0)
        self.assertEqual(path.read_text(), "draft")
        self.assertFalse(publish.git("diff"))

    def test_unstaged_note_blocked(self):
        self.add()
        publish.git("add", ".")
        next(Path("content/microblog").glob("*.md")).write_text("private edit")
        result = self.runner.invoke(atmosphere.main, input="y\n")
        self.assertIn("unstaged", result.output)
        self.login.assert_not_called()

    def test_staged_note_correction(self):
        self.add()
        publish.git("add", ".")
        self.run_command(atmosphere.main, "y\ny\ny\ny\n")
        publish.git("-c", "core.hooksPath=/dev/null", "-c", "user.name=Test",
                    "-c", "user.email=test@example.invalid", "commit", "-qm", "published")
        note = next(Path("content/microblog").glob("*.md"))
        note.write_text(note.read_text().replace("A review", "Corrected review"))
        publish.git("add", str(note))
        note.write_text("unstaged draft")
        preview = self.run_command(atmosphere.main, "", "--preview")
        self.assertIn("Corrected review", preview)
        self.assertNotIn("unstaged draft", preview)
        note.write_text(publish.snapshot(note))
        self.run_command(atmosphere.main, "y\ny\ny\ny\n")
        self.assertEqual(self.repo.writes, 4)
        self.assertEqual(self.repo.records[publish.BOOK].value["review"], "Corrected review")
        self.assertNotIn("previousReads", self.repo.records[publish.BOOK].value)

    def test_retry_after_timeout(self):
        self.add()
        publish.git("add", ".")
        create = self.repo.create_record

        def lost_reply(params):
            result = create(params)
            if params["collection"] == publish.BOOK:
                raise TimeoutError
            return result

        with patch.object(self.repo, "create_record", side_effect=lost_reply):
            result = self.runner.invoke(atmosphere.main, input="y\ny\ny\ny\n")
        self.assertNotEqual(result.exit_code, 0)
        self.assertIn("documentHash", publish.snapshot(publish.EVENTS))
        self.assertNotIn("bookHiveHash", publish.snapshot(publish.EVENTS))
        self.run_command(atmosphere.main, "n\ny\ny\ny\n", "--event", self.key)
        self.assertEqual(self.repo.writes, 2)
        self.assertIn("bookHiveHash", publish.snapshot(publish.EVENTS))

    def test_ambiguous_title(self):
        works = {"first": {"title": "The Map", "author": "Jane"},
                 "second": {"title": "Map", "author": "Sam"}}
        Path(publish.CAT).write_text(add_book.records_json(works))
        output = self.add("Map\n2\n\n\nn\n")
        self.assertIn("The Map by Jane", output)
        self.assertIn("Map by Sam · first read", output)
        self.lookup.assert_not_called()

    def test_missing_event_blocked(self):
        self.add()
        publish.git("add", "content/microblog")
        result = self.runner.invoke(atmosphere.main)
        self.assertIn("Stage the catalogue and event", result.output)
        self.login.assert_not_called()

    def test_note_only_and_rating_only(self):
        self.add("Map\n\n\nMy note\n\n")
        event = json.loads(Path(publish.EVENTS).read_text())[self.key]
        self.assertNotIn("rating", event)
        self.assertIn("My note", next(Path("content/microblog").glob("*.md")).read_text())
        self.add("Another book\nWriter\n0\n3\n\n\n")
        self.assertEqual(list(json.loads(Path(publish.EVENTS).read_text()).values())[-1]["rating"], 3)

    def test_in_progress_and_repeat(self):
        self.run_command(add_book.main, "", "--book-id", "the-map", "--no-isbn", "--status", "reading", "--yes")
        self.add("Map\n\n\n\n\n\n")
        event = json.loads(Path(publish.EVENTS).read_text())[self.key]
        self.assertNotIn("status", event)
        self.assertIn("finishedAt", event)
        before = publish.git("diff")
        self.add("Map\n\n\n")
        self.assertEqual(before, publish.git("diff"))

    def test_sdk_bookhive_response(self):
        try:
            from atproto import models
        except ImportError:
            self.skipTest("Install atproto to exercise real SDK response models")
        page = models.ComAtprotoRepoListRecords.Response.model_validate({"records": [{
            "uri": "at://did:plc:reader/buzz.bookhive.book/123",
            "cid": "first",
            "value": {"$type": publish.BOOK, "hiveId": "bk_test", "owned": True,
                      "previousReads": [{"finishedAt": "2024-01-01T00:00:00Z"}]},
        }]})
        self.add()
        publish.git("add", ".")
        self.repo.records[publish.BOOK] = page.records[0]
        with patch.object(self.repo, "list_records", return_value=page), \
                patch.object(self.repo, "put_record", return_value=page.records[0]) as put:
            self.run_command(atmosphere.main, "n\ny\ny\ny\n")
        params = put.call_args.args[0]
        self.assertEqual(params["swap_record"], "first")
        self.assertEqual(params["record"]["stars"], 10)
        self.assertTrue(params["record"]["owned"])
        self.assertEqual(params["record"]["previousReads"][0].get("finishedAt"), "2024-01-01T00:00:00Z")

    def test_prior_read_and_retry(self):
        work = {"title": "Title", "author": "Writer"}
        event = {"finishedAt": "2025-01-01T00:00:00Z"}
        old = SimpleNamespace(value={"finishedAt": "2024-01-01T00:00:00Z", "owned": True,
                                     "review": "keep", "startedAt": "2023-10-12T00:00:00Z"})
        with patch("click.confirm", return_value=True):
            old.value = publish.book_record(old, work, event, "bk_test", "")
        retry = publish.book_record(old, work, event, "bk_test", "")
        self.assertEqual(len(retry["previousReads"]), 1)
        self.assertNotIn("startedAt", retry)
        self.assertTrue(retry["owned"])
        self.assertEqual(retry["review"], "keep")


if __name__ == "__main__":
    unittest.main()
