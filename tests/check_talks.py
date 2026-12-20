"""Read-only Sifa comparison fixtures."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from click.testing import CliRunner

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import talks


class TalkTests(unittest.TestCase):
    def test_repeated_presentation_uses_delivery_date(self):
        presentations = [{"uri": "slides", "value": {"title": "AI — Gateways"}}]
        dates = ["2026-06-03", "2026-06-16"]
        rows = [{"uri": day, "value": {"date": day, "presentationRef": {"uri": "slides"}}}
                for day in dates]
        local = [{"date": day, "title": "Workshop: AI Gateways"} for day in dates]
        report = list(talks.compare(local, list(talks.deliveries(presentations, rows))))
        self.assertEqual([r["state"] for r in report], ["Matched", "Matched"])
        self.assertEqual([r["deliveries"][0]["uri"] for r in report], dates)

    def test_title_or_date_conflict_requires_review(self):
        local = [{"title": "Automating API Development through DevOps", "date": "2022-09-27"}]
        event = {"title": "Automating API Deployment through DevOps", "date": "2022-09-20", "uri": "event"}
        self.assertEqual(next(talks.compare(local, [event]))["state"], "Review")
        event.update(local[0])
        self.assertEqual(next(talks.compare(local, [event, dict(event, uri="second")]))["state"], "Review")

    def test_unmatched_records_on_both_sides(self):
        local = [{"title": "Brussels", "date": "2025-04-24"}]
        events = [{"title": "Cloud", "date": None, "uri": "conf"}]
        self.assertEqual([r["state"] for r in talks.compare(local, events)], ["Local only", "Sifa only"])

    def test_existing_backlink_prevents_duplicate_even_after_rename(self):
        local = [{"path": "content/talks/sample.md", "date": "2025-01-01", "title": "Revised title"}]
        pages = {talks.digest("talks/sample.md"): {"url": "/talks/sample/"}}
        remote = {"item": {"uri": "item", "value": {"title": "Previous topic", "date": "2024-01-01",
                  "links": [{"uri": talks.SITE + "/talks/sample/"}]}}}
        rows, extras = talks.reconcile(local, {}, remote, {}, pages)
        self.assertEqual(rows["talks/sample.md"]["state"], "Review")
        self.assertFalse(extras)

    def test_event_links_preserved_and_not_duplicated(self):
        fields = {"title": "API testing", "date": "2026-04-28", "link": "https://example.org/event",
                  "eventName": "Conference", "location": "Copenhagen"}
        url = "https://example.org/talk"
        record = talks.build_delivery(fields, fields, url)
        self.assertEqual(record["eventName"], "Conference")
        self.assertEqual([link["type"] for link in record["links"]],
                         ["id.sifa.defs#linkWriteup", "id.sifa.defs#linkEvent"])
        self.assertEqual(talks.build_delivery(fields, fields, url, record), record)

    def test_failed_scan_does_not_report_missing_talks(self):
        self.enterContext(patch("publication_state.deployed", return_value=None))
        with patch.object(talks, "library", side_effect=[[], talks.click.ClickException("offline")]):
            result = CliRunner().invoke(talks.main, ["--json"])
        self.assertNotEqual(result.exit_code, 0)
        self.assertNotIn("Local only", result.output)


if __name__ == "__main__":
    unittest.main()
