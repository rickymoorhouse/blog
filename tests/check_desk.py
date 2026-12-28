import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path("scripts/quick").resolve()))
import desk


class Dashboard(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(desk, "BASE", root))
        self.enterContext(patch.object(desk, "SITE", root))
        self.enterContext(patch.object(desk, "REPORT", root / "scan"))
        self.enterContext(patch.object(desk.pub, "deployed", return_value=None))
        (root/"tracker.md").write_text("## Up next\n- [ ] [Story](../content/blog/story.md) — edit")
        (root/"content/blog").mkdir(parents=True)
        (root/"content/blog/story.md").write_text("---\ntitle: Story\ndraft: true\n---\nPrivate")
        self.db = desk.connect()
        self.addCleanup(self.db.close)

    def test_publisher_details(self):
        state = desk.SITE / ".preview/scheduler"
        state.mkdir(parents=True)
        (state/"failure").touch()
        self.assertTrue(desk.snapshot()["failed"])
        (state/"failure").write_text("Verification failed")
        (state/"attempted").write_text("2026-12-28T08:00:00Z")
        (state/"checkpoint.json").write_text(json.dumps({
            "retry": [desk.pub.digest("blog/story.md"), "missing"],
            "deployed_at": "2026-12-27T08:00:00Z"}))
        data = desk.snapshot()
        self.assertEqual(data["retry_titles"], ["Story", "Title unavailable"])
        self.assertEqual(data["publisher_error"], "Verification failed")
        self.assertEqual(data["attempted"], "2026-12-28T08:00:00Z")
        self.assertEqual(data["deployed_at"], "2026-12-27T08:00:00Z")

    def test_private_and_optimistic(self):
        c = dict(self.db.execute("SELECT * FROM cards").fetchone())
        self.assertEqual(c["source"], "blog/story.md")
        c.update(stage="Ready", note="Checked")
        self.assertTrue(desk.change(self.db,c)["ok"])
        self.assertIn("error",desk.change(self.db,c))
        self.assertIn("error",desk.change(self.db,dict(title="test",stage="Publish",note="")))
        self.assertTrue(desk.change(self.db,dict(title="Thought",stage="Idea",note=""))["ok"])
        self.assertFalse((desk.BASE/"queue").exists())
        self.assertIn("draft: true",(desk.BASE/"content/blog/story.md").read_text())

    def test_moved_cards(self):
        (desk.BASE/"bunny.md").write_text("---\ndraft: true\n---\nObsolete")
        old, bunny = desk.MOVED
        self.db.execute("UPDATE cards SET source=?", (old,))
        self.db.commit()
        card, = desk.cards(self.db)
        self.assertEqual(card["source"], desk.MOVED[old])
        self.assertEqual(card["note"], "edit")
        with patch.object(desk.pub, "deployed", return_value={
                desk.pub.digest(card["source"]): {"url": "/story/"}}):
            result = desk.snapshot()
        self.assertEqual(result["published"][card["source"]], desk.pub.SITE + "/story/")
        self.assertEqual(result["recent"], [])
        self.assertNotIn(bunny, [r["source"] for r in result["drafts"]])

    def test_quote_draft(self):
        attachment = dict(kind="quote", attribution="Writer", sourceURL="https://example.org/", comment="My thoughts")
        self.assertTrue(desk.change(self.db, dict(title="First line", stage="Draft", note="", attachment=attachment))["ok"])
        saved = next(c for c in desk.cards(self.db) if c["title"] == "First line")
        self.assertEqual(json.loads(saved["attachment"]), attachment)
        self.assertFalse((desk.BASE/"queue").exists())

    def test_inventory(self):
        desk.REPORT.write_text('<tr data-state="Live" data-bluesky="Local only"><td>A &amp; B<small>date</small></td></tr>'
                               '<tr data-state="Draft" data-bluesky="Review"><td>Draft</td></tr>')
        (desk.SITE/"content/blog/later.md").write_text("---\ntitle: Later\ndate: 2099-01-01\n---\nText")
        d = desk.snapshot()
        self.assertEqual(d["drafts"][0]["body"],"Private")
        self.assertEqual(d["scheduled"][0]["title"],"Later")
        self.assertEqual([r["title"] for r in d["rows"]],["A & B"])
        self.assertFalse(d["live"])


if __name__ == "__main__":
    unittest.main()
