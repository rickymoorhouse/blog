"""Exercise authoring and publication without a network, account or remote."""
from contextlib import chdir
import datetime
import importlib.util
import os
import tempfile
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from click.testing import CliRunner

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import add_book
import book_form
import atmosphere
import bookhive_check
import bluesky_publish as sky
import reading_publish as publish
import standard_restore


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
        self.enterContext(patch.object(atmosphere.publication_state, "deployed", return_value={}))
        self.live = self.enterContext(patch.object(atmosphere.publication_state, "check_item", return_value="Live"))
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

    def test_book_form(self):
        body = "Finished reading: [The Map](https://example.org) by Author 📚 ★★★★☆"
        result = book_form.save("The Map", "Author", body)
        self.assertEqual(result["event"], self.key)
        event = json.loads(Path(publish.EVENTS).read_text())[self.key]
        self.assertEqual(event["rating"], 4)
        self.assertEqual(event["finishedAt"], event["posted"])
        self.assertIn(result["note"], event["sources"])
        self.assertIn(body, Path(result["note"]).read_text())
        self.assertEqual(len(json.loads(Path(publish.CAT).read_text())), 1)
        with self.assertRaisesRegex(add_book.click.ClickException, "Already finished"):
            book_form.save("The Map", "Author", body)
        self.login.assert_not_called()

    def run_command(self, command, answers, *args):
        result = self.runner.invoke(command, args, input=answers)
        if result.exception:
            self.fail(f"{result.output} {result.exception!r}")
        return result.output

    def add(self, answers="Map\n\n5\nA review\n\n"):
        return self.run_command(add_book.main, answers)

    def stage_post(self, path, body, fields=""):
        source = Path(path)
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_text(f"---\ndate: 2026-01-01T10:00:00Z\n{fields}---\n{body}\n")
        publish.git("add", path)
        return source

    def test_publication_gate_precedes_prompts_and_login(self):
        self.stage_post("content/microblog/hello.md", "Test")
        for status in ("Draft", "Scheduled", "Unpublished", "Changed", "Missing", "Unknown"):
            self.live.return_value = status
            for args in ((), ("--publish-bluesky",)):
                output = self.run_command(atmosphere.main, "", *args)
                self.assertIn("Website " + status, output)
        self.login.assert_not_called()
        self.assertEqual(self.repo.writes, 0)

    def test_full_microblog_and_utf8_links(self):
        path = self.stage_post("content/microblog/hello.md",
                               "👩🏾‍💻 Café [read this](/article/)\n\nMore at https://example.org.")
        output = self.run_command(atmosphere.main, "y\nn\ny\n")
        self.assertNotIn("Standard.site", output)
        record = self.repo.records[sky.COLLECTION].value
        self.assertEqual(record["text"], "👩🏾‍💻 Café read this\n\nMore at https://example.org."
                         "\n\nhttps://rickymoorhouse.uk/microblog/hello/")
        self.assertIn(record["text"], output)
        self.assertIn("@reader.test", output)
        links = {}
        for facet in record["facets"]:
            span = facet["index"]
            label = record["text"].encode()[span["byteStart"]:span["byteEnd"]].decode()
            links[label] = facet["features"][0]["uri"]
        self.assertEqual(links["read this"], "https://rickymoorhouse.uk/article/")
        self.assertEqual(links["https://example.org"], "https://example.org")
        self.assertEqual(len(links), 3)
        self.assertIn("blueskyUri:", publish.snapshot(path))
        self.assertIn("blueskyHash:", publish.snapshot(path))
        self.assertFalse(publish.git("diff"))
        output = self.run_command(atmosphere.main, "", "--publish-bluesky", "--post", str(path))
        self.assertIn("unchanged", output)
        self.assertEqual(self.repo.writes, 1)

    def test_teaser_and_edit(self):
        path = self.stage_post("content/blog/long/index.md", "Body stays local.",
                               "title: Long article\nsummary: Local teaser\n")
        with patch.object(atmosphere, "social_text", return_value="Generated teaser") as suggest:
            output = self.run_command(atmosphere.main, "y\ny\nMy revision\nn\ny\n", "--publish-bluesky")
            suggest.assert_called_once_with("Body stays local.", "https://rickymoorhouse.uk/blog/2026/long-article/")
        self.assertIn("Generated teaser", output)
        self.assertEqual(self.repo.records[sky.COLLECTION].value["text"],
                         "My revision\n\nhttps://rickymoorhouse.uk/blog/2026/long-article/")
        self.assertNotIn("My revision", path.read_text())
        self.assertIn("Body stays local.", path.read_text())

    def test_bluesky_reading_independent_of_other_destinations(self):
        self.add()
        publish.git("add", ".")
        self.run_command(atmosphere.main, "y\nn\ny\nn\n")
        self.assertEqual(list(self.repo.records), [sky.COLLECTION])
        text = self.repo.records[sky.COLLECTION].value["text"]
        self.assertIn("★★★★★ 📚\n\nA review", text)
        self.assertIn("/microblog/", text)

    def test_overlong_and_cancel(self):
        self.stage_post("content/microblog/long.md", "é" * 301)
        before = publish.git("write-tree")
        output = self.run_command(atmosphere.main, "n\n", "--publish-bluesky")
        self.assertIn("Too long", output)
        self.run_command(atmosphere.main, "y\nShort\nn\nn\n", "--publish-bluesky")
        self.assertEqual(self.repo.writes, 0)
        self.assertEqual(before, publish.git("write-tree"))
        self.assertFalse(publish.git("diff"))

    def test_bluesky_interrupted_write(self):
        self.stage_post("content/microblog/retry.md", "Try once.")
        create = self.repo.create_record

        def lost_reply(params):
            create(params)
            raise TimeoutError

        with patch.object(self.repo, "create_record", side_effect=lost_reply):
            result = self.runner.invoke(atmosphere.main, ["--publish-bluesky"], input="n\ny\n")
        self.assertIn("unconfirmed", result.output)
        self.assertEqual(self.repo.writes, 1)
        output = self.run_command(atmosphere.main, "", "--publish-bluesky")
        self.assertIn("Recovered", output)
        self.assertEqual(self.repo.writes, 1)
        self.assertIn("blueskyUri:", publish.snapshot("content/microblog/retry.md"))

    def test_missing_cover_is_optional(self):
        self.stage_post("content/blog/example/index.md", "Details", "title: Test\nfeatured: missing.jpeg\n")
        output = self.run_command(atmosphere.main, "y\nn\n")
        self.assertIn("No cover will be uploaded", output)
        self.assertNotIn("cover", self.repo.records[publish.DOCUMENT].value)

    def test_restore_scotland_with_missing_cover(self):
        key = "blog/2023/scotland/index.md"
        uri = standard_restore.PREFIX + "original"
        path = self.stage_post("content/" + key, "Scotland", f"title: Scotland\nfeatured: DSC_0366.jpeg\natUri: {uri}\n")
        text = path.read_text()
        version = atmosphere.publication_state.source(text)[1]
        page = {"url": "/blog/2023/scotland/", "version": version}
        self.login.return_value.me.did = standard_restore.DID
        self.enterContext(patch.object(atmosphere.publication_state, "deployed",
                                       return_value={atmosphere.publication_state.digest(key): page}))
        self.enterContext(patch.object(atmosphere.publication_state, "checked_page", return_value=("Live", b"")))
        self.enterContext(patch("syndication.load", return_value={}))
        remote = {}

        def create(params):
            self.assertEqual(params["rkey"], "original")
            self.assertNotIn("cover", params["record"])
            remote[uri] = params["record"]
            return SimpleNamespace(uri=uri)

        with patch.object(standard_restore.standard, "documents", return_value=remote), \
                patch.object(self.repo, "create_record", side_effect=create) as write:
            output = self.run_command(atmosphere.main, "y\nn\n", "--post", str(path))
        write.assert_called_once()
        self.assertIn("No cover will be uploaded", output)
        self.assertEqual(path.read_text(), text)

    def test_article_standard_and_bluesky(self):
        path = self.stage_post("content/blog/both.md", "Details", "title: Both\nsummary: Local teaser\n")
        self.run_command(atmosphere.main, "y\ny\nn\nn\ny\n")
        self.assertIn("atUri:", publish.snapshot(path))
        self.assertIn("blueskyUri:", publish.snapshot(path))
        self.assertIn("Local teaser", self.repo.records[sky.COLLECTION].value["text"])
        self.assertEqual(self.repo.records[publish.DOCUMENT].value["textContent"], "Details")

    def test_live_pending_paginates_and_recognises_manual_rereads(self):
        self.add()
        publish.git("add", ".")
        did = atmosphere.BLOG_DID.split("/")[2]
        identity = {"id": did, "service": [{"id": "#atproto_pds", "serviceEndpoint": "https://test.invalid"}]}
        record = {"uri": f"at://{did}/{publish.BOOK}/123", "value": {
            "title": "The Map", "authors": "Author", "finishedAt": "2000-01-01T12:00:00Z"}}
        pages = [identity, {"records": [], "cursor": "next"}, {"records": [record]}]
        before = publish.git("write-tree")
        with patch.object(bookhive_check, "fetch", side_effect=pages) as fetch:
            output = self.run_command(atmosphere.main, "", "--pending")
            self.assertIn("cursor=next", fetch.call_args.args[0])
            self.assertIn(self.key, output)
        record["value"]["previousReads"] = [{"finishedAt": f"{datetime.date.today()}T10:00:00Z"}]
        with patch.object(bookhive_check, "fetch", side_effect=pages):
            output = self.run_command(atmosphere.main, "", "--pending")
            self.assertNotIn(self.key, output)
            self.assertIn("2 journal reads matched", output)
        with patch.object(bookhive_check, "fetch", side_effect=[*pages[:2], OSError("offline")]):
            result = self.runner.invoke(atmosphere.main, ["--pending"])
            self.assertNotEqual(result.exit_code, 0)
            self.assertIn("Could not verify", result.output)
            self.assertNotIn(self.key, result.output)
        self.login.assert_not_called()
        self.assertEqual(before, publish.git("write-tree"))

    def test_bookhive_edition_and_ambiguous_matches(self):
        work = {"title": "Wool", "author": "Hugh Howey"}
        event = {"year": 2026, "posted": "2026-02-02T19:33:42Z"}
        data = {"title": "Wool Omnibus", "authors": "Hugh Howey", "finishedAt": "2026-02-02T10:00:00Z"}
        def match():
            records = bookhive_check.index([{"uri": "test", "value": data}])
            return bookhive_check.classify(work, event, records)
        self.assertEqual(match(), "present")
        data["finishedAt"] = "2026-03-02T10:00:00Z"
        self.assertEqual(match(), "review")
        data.update(title="Wool", authors="Someone else")
        self.assertEqual(match(), "review")
        data.update(authors="Hugh Howey", finishedAt=None, status="buzz.bookhive.defs#reading")
        self.assertEqual(match(), "missing")

    def test_pending_bookhive_uses_index_and_event_receipts(self):
        self.add()
        publish.git("add", ".")
        publish.git("-c", "core.hooksPath=/dev/null", "-c", "user.name=Test",
                    "-c", "user.email=test@example.invalid", "commit", "-qm", "read")
        events = json.loads(Path(publish.EVENTS).read_text())
        for name, fields in (("sent", {"bookHiveHash": "receipt"}), ("unfinished", {"status": "reading"}),
                             ("date-only", {"posted": "2020-02-01"})):
            events[name] = {"book": "the-map", "year": 2020, **fields}
        Path(publish.EVENTS).write_text(json.dumps(events))
        publish.git("add", publish.EVENTS)
        events[self.key]["bookHiveHash"] = "unstaged"
        Path(publish.EVENTS).write_text(json.dumps(events))
        before = publish.git("write-tree"), publish.git("diff")
        output = self.run_command(atmosphere.main, "", "--pending", "--offline")
        self.assertIn(self.key, output)
        self.assertIn("date-only", output)
        for hidden in ("2000-the-map", "· sent", "· unfinished"):
            self.assertNotIn(hidden, output)
        self.assertIn("2000-the-map", self.run_command(atmosphere.main, "", "--pending", "--offline", "--include-undated"))
        self.assertEqual(before, (publish.git("write-tree"), publish.git("diff")))
        self.login.assert_not_called()

    def test_unified_preview(self):
        self.add()
        article = Path("content/blog/2026/bundle/index.md")
        article.parent.mkdir(parents=True)
        article.write_text("---\ntitle: Article title\ndate: 2026-01-01\nslug: chosen\n"
                           "summary: Staged teaser\n---\nArticle body")
        micro = Path("content/microblog/ordinary.md")
        micro.write_text("---\ndate: 2026-01-01\n---\nHello 🌍 [site](https://example.com)")
        Path("content/microblog/draft.md").write_text("---\ndraft: true\n---\nHidden text")
        Path("other.md").write_text("Unrelated text")
        publish.git("add", ".")
        article.write_text("unstaged replacement")
        tree = publish.git("write-tree")
        state = publish.git("diff")
        with patch.object(atmosphere, "social_text") as llm:
            output = self.run_command(atmosphere.main, "", "--preview")
            llm.assert_not_called()
        for expected in ("3 items", "Standard.site · selected by default", "Staged teaser",
                         "Article body", "/blog/2026/chosen/", "site → https://example.com",
                         "/microblog/ordinary/", "BookHive · optional", "draft.md · draft",
                         "Skipped other.md"):
            self.assertIn(expected, output)
        self.assertEqual(output.count("Standard.site"), 1)
        self.assertEqual(output.count("Reading note ·"), 1)
        self.assertEqual(output.count("Microblog ·"), 1)
        for hidden in ("Hidden text", "Unrelated text", "unstaged replacement"):
            self.assertNotIn(hidden, output)
        self.assertEqual(tree, publish.git("write-tree"))
        self.assertEqual(state, publish.git("diff"))
        self.login.assert_not_called()

    def test_journal_preview_and_metadata_only_commit(self):
        self.add("Map\n\n\n\n\n")
        publish.git("add", ".")
        output = self.run_command(atmosphere.main, "", "--preview")
        self.assertIn("Journal only", output)
        self.assertNotIn("Standard.site", output)
        self.assertNotIn("Bluesky", output)
        for phase in ("read", "metadata"):
            if phase == "metadata":
                self.run_command(atmosphere.main, "y\ny\n", "--event", self.key)
            publish.git("-c", "core.hooksPath=/dev/null", "-c", "user.name=Test",
                        "-c", "user.email=test@example.invalid", "commit", "-qm", phase)
        output = self.run_command(atmosphere.main, "", "--preview", "--use_commit")
        self.assertIn("delivery metadata only", output)
        self.assertIn("0 items", output)
        prior = self.run_command(atmosphere.main, "", "--preview", "--revision", "HEAD^")
        self.assertIn("1 item", prior)

    def test_focused_preview_and_suggestion_do_not_publish(self):
        micro = Path("content/microblog/hello.md")
        micro.write_text("---\ndate: 2025-02-01\n---\nOriginal")
        article = Path("content/blog/example.md")
        article.parent.mkdir()
        article.write_text("---\ntitle: A Test!\ndate: 2025-02-01\n---\nArticle")
        publish.git("add", ".")
        publish.git("-c", "core.hooksPath=/dev/null", "-c", "user.name=Test",
                    "-c", "user.email=test@example.invalid", "commit", "-qm", "first")
        micro.write_text(micro.read_text().replace("date:", "atUri: at://test\ndate:"))
        publish.git("add", ".")
        output = self.run_command(atmosphere.main, "", "--preview")
        self.assertIn("metadata only", output)
        self.assertIn("0 items", output)
        with patch.object(atmosphere, "social_text", return_value="Short suggestion") as llm:
            output = self.run_command(atmosphere.main, "", "--bluesky", "--post", str(article))
            llm.assert_called_once_with("Article", "https://rickymoorhouse.uk/blog/2025/a-test/")
        self.assertIn("/blog/2025/a-test/", output)
        self.assertIn("Short suggestion", output)
        self.assertNotIn("Original", output)
        self.login.assert_not_called()

    def test_reread_and_publication(self):
        self.assertIn("reread", self.add("Map\n\n7\n5\nA review\n\n"))
        self.lookup.assert_not_called()
        publish.git("add", ".")
        Path("unrelated.md").write_text("private draft")
        before = publish.git("write-tree")
        preview = self.run_command(atmosphere.main, "", "--preview")
        self.assertIn("A review", preview)
        self.assertNotIn("Standard.site", preview)
        self.assertEqual(before, publish.git("write-tree"))
        self.login.assert_not_called()
        self.run_command(atmosphere.main, "n\ny\ny\ny\n")
        self.assertEqual(self.repo.writes, 1)
        book = self.repo.records[publish.BOOK].value
        self.assertEqual((book["stars"], book["review"]), (10, "A review"))
        self.assertNotIn("atUri:", publish.snapshot(next(Path("content/microblog").glob("*.md"))))
        self.assertIn("bookHiveUri", publish.snapshot(publish.CAT))
        self.assertEqual(publish.git("diff"), "")
        self.assertNotIn("unrelated", publish.git("diff", "--cached", "--name-only"))
        self.run_command(atmosphere.main, "n\ny\ny\ny\n")
        self.assertEqual(self.repo.writes, 1)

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
        self.run_command(atmosphere.main, "n\ny\ny\ny\n")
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
        self.run_command(atmosphere.main, "n\ny\ny\ny\n")
        self.assertEqual(self.repo.writes, 2)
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
            result = self.runner.invoke(atmosphere.main, input="n\ny\ny\ny\n")
        self.assertNotEqual(result.exit_code, 0)
        self.assertNotIn("documentHash", publish.snapshot(publish.EVENTS))
        self.assertNotIn("bookHiveHash", publish.snapshot(publish.EVENTS))
        self.run_command(atmosphere.main, "n\ny\ny\ny\n", "--event", self.key)
        self.assertEqual(self.repo.writes, 1)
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

    def test_use_commit_with_typed_standard_site_record(self):
        try:
            from atproto import models
        except ImportError:
            self.skipTest("Install atproto to exercise real SDK response models")
        path = self.stage_post("content/blog/article.md", "Updated text", "title: Article\n")
        publish.git("-c", "core.hooksPath=/dev/null", "-c", "user.name=Test",
                    "-c", "user.email=test@example.invalid", "commit", "-qm", "article")
        page = models.ComAtprotoRepoListRecords.Response.model_validate({"records": [{
            "uri": "at://did:plc:reader/site.standard.document/123", "cid": "first",
            "value": {"$type": publish.DOCUMENT, "site": atmosphere.BLOG_DID,
                      "title": "Article", "publishedAt": "2026-01-01T10:00:00Z",
                      "canonicalUrl": "https://rickymoorhouse.uk/blog/2026/article/"},
        }]})
        with patch.object(self.repo, "list_records", return_value=page), \
                patch.object(self.repo, "put_record", return_value=page.records[0]) as put:
            self.run_command(atmosphere.main, "y\nn\n", "--use_commit")
        params = put.call_args.args[0]
        self.assertEqual(params["rkey"], "123")
        self.assertEqual(params["record"]["textContent"], "Updated text")
        self.assertIn(page.records[0].uri, publish.snapshot(path))

    def test_teaser_resolves_unique_gguf_variant(self):
        if not importlib.util.find_spec("requests"):
            self.skipTest("Teaser generation requires requests")
        payload = {"model": "example/GGUF", "messages": []}
        missing = Mock(ok=False, status_code=400)
        missing.json.return_value = {"error": {"message": "model 'example/GGUF' not found"}}
        with patch("requests.post") as post, patch("requests.get") as get:
            get.return_value.json.return_value = {"data": [{"id": "example/GGUF:Q4_K_M"}]}
            success = Mock(ok=True)
            post.side_effect = [missing, success]
            url = "http://localhost:9931/v1/chat/completions"
            self.assertIs(atmosphere.chat_completion(url, payload), success)
            get.assert_called_once_with("http://localhost:9931/v1/models", timeout=5)
            self.assertEqual(post.call_args.kwargs["json"]["model"], "example/GGUF:Q4_K_M")
            post.side_effect = [missing]
            get.return_value.json.return_value["data"].append({"id": "example/GGUF:Q8_0"})
            with self.assertRaisesRegex(atmosphere.click.ClickException, "LLM_MODEL.*Q4_K_M.*Q8_0"):
                atmosphere.chat_completion(url, payload)
            missing.json.return_value = {"error": {"message": "context length exceeded"}}
            post.side_effect = [missing]
            with self.assertRaisesRegex(atmosphere.click.ClickException, "context length exceeded"):
                atmosphere.chat_completion(url, payload)
            self.assertEqual(get.call_count, 2)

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

    def test_backfilled_history_cannot_replace_newer_completion(self):
        old = SimpleNamespace(value={"finishedAt": "2026-03-24T19:55:41Z",
                                     "previousReads": [{"finishedAt": "2020-01-13T23:00:00Z"}]})
        event = {"finishedAt": "2020-01-13T23:00:00Z", "bookHiveHash": publish.fingerprint(old.value)}
        with self.assertRaisesRegex(publish.click.ClickException, "newer completion"):
            publish.book_record(old, {}, event, "bk_test", "")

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
