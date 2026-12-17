#!/usr/bin/env python3
"""Check reading provenance, event integrity and publication compatibility."""
import json
import re
import sys
import unittest
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/reading"
READING = ROOT / "content/reading"
MICROBLOG = ROOT / "content/microblog"


def read_json(path):
    def unique_pairs(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError(f"Duplicate key in {path}")
        return result

    return json.loads(path.read_text(), object_pairs_hook=unique_pairs)


CATALOGUE = read_json(DATA / "catalogue.json")
EVENTS = read_json(DATA / "events.json")


def reading_notes():
    for path in sorted(MICROBLOG.rglob("*.md")):
        text = path.read_text()
        if re.search(r"(?i)finished reading|currently reading|started reading|📚|📖|[★⭐]", text):
            yield str(path.relative_to(ROOT)), text


class ReadingTests(unittest.TestCase):
    def test_each_source_claim_has_one_owner(self):
        works = {}
        history = {}
        for path in READING.glob("[0-9][0-9][0-9][0-9].md"):
            for number, line in enumerate(path.read_text().splitlines(), 1):
                if re.match(r"^\s*-\s+\S", line):
                    works[f"{path.name}:{number}"] = int(path.stem)
        for number, row in enumerate(read_json(ROOT / "data/books.json")["books"], 1):
            ref = f"books.json#{number}"
            works[ref] = None
            for occurrence, year in enumerate(row.get("yearRead", []), 1):
                history[f"{ref}/yearRead/{occurrence}"] = int(year)
        yaml_rows = re.findall(r"^- title:", (DATA / "2023.yaml").read_text(), re.M)
        works.update({f"2023.yaml#{n}": 2023 for n in range(1, len(yaml_rows) + 1)})
        for path, text in reading_notes():
            works[path] = int(re.search(r"^date: (\d{4})", text, re.M)[1])
        history.update({ref: year for ref, year in works.items() if year is not None})

        problems = []
        for label, records, expected in (
            ("catalogue", CATALOGUE, works),
            ("events", EVENTS, history),
        ):
            owners = defaultdict(list)
            for key, record in records.items():
                for ref in record["sources"]:
                    owners[ref].append(key)
            for ref in sorted(expected.keys() - owners.keys()):
                problems.append(f"{label}: missing source {ref}")
            for ref, keys in owners.items():
                if ref not in expected:
                    problems.append(f"{label}: unknown source {ref} in {', '.join(keys)}")
                if len(keys) > 1:
                    problems.append(f"{label}: duplicate source {ref} in {', '.join(keys)}")
            if label == "catalogue":
                book_owners = owners

        for key, event in EVENTS.items():
            book = event["book"]
            if book not in CATALOGUE:
                problems.append(f"{key}: unknown book {book}")
            for source in event["sources"]:
                if source in history and history[source] != event["year"]:
                    problems.append(
                        f"{key}: year {event['year']} disagrees with {source} ({history[source]})"
                    )
                ref = source.split("/yearRead/")[0]
                if book_owners[ref] and book not in book_owners[ref]:
                    actual = ", ".join(book_owners[ref])
                    problems.append(f"{key}: expected {book} to own {ref}, catalogue owner: {actual}")
        if problems:
            self.fail("\n" + "\n".join(problems))

    def test_notes_supply_dates_and_explicit_ratings(self):
        notes = dict(reading_notes())
        seen = set()
        for key, event in EVENTS.items():
            self.assertRegex(key, r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
            if "collection" in event:
                self.assertEqual(CATALOGUE[event["collection"]]["kind"], "collection")
                self.assertTrue(any(
                    other["book"] == event["collection"] and other["year"] == event["year"]
                    for other in EVENTS.values()
                ))
            if "post" not in event:
                self.assertNotIn("posted", event)
                self.assertNotIn("rating", event)
                continue
            self.assertNotIn(event["post"], seen)
            seen.add(event["post"])
            self.assertRegex(event["post"], r"^/microblog/[^/]+/$")
            matches = [ref for ref in event["sources"] if ref in notes]
            if len(matches) != 1:
                with self.subTest(event=key, post=event["post"]):
                    path = f"content{event['post'].rstrip('/')}.md"
                    if not matches and path in notes:
                        self.fail(f"Add {path} to this event's sources and ensure it is "
                                  f"also in the catalogue sources for {event['book']}.")
                    self.fail(f"Expected one reading note in sources, found {len(matches)}. "
                              f"Sources: {event['sources']}")
                continue
            source = matches[0]
            text = notes[source]
            stamp = re.search(r"^date: (\S+)", text, re.M)[1]
            self.assertEqual(event["posted"], stamp)
            self.assertEqual(event["year"], date.fromisoformat(stamp[:10]).year)
            if len(stamp) > 10:
                self.assertIsNotNone(datetime.fromisoformat(stamp).tzinfo)
            stars = re.search(r"[★☆]+", text)
            if stars:
                self.assertEqual(event["rating"], stars[0].count("★"))
                self.assertIn(event["rating"], range(1, 6))
            else:
                self.assertNotIn("rating", event)
        self.assertEqual(len(seen), len(notes))

    def test_repeated_evidence_and_distinct_occurrences(self):
        midnight = [item for item in EVENTS.values() if item["book"] == "the-midnight-library"]
        self.assertEqual(len(midnight), 1)
        self.assertEqual(len(midnight[0]["sources"]), 6)
        hard_kill = [item for item in EVENTS.values() if item["book"] == "hard-kill"]
        self.assertEqual({item["year"] for item in hard_kill}, {2020, 2022})
        self.assertTrue(all("status" not in item for item in hard_kill))
        self.assertEqual(EVENTS["2016-the-last-airship"]["collection"], "the-sam-reilly-collection")
        self.assertEqual(EVENTS["2020-alexander-hamilton"]["status"], "unfinished")
        self.assertIn("2023-intruders", EVENTS)
        self.assertIn("books.json#149/yearRead/1", EVENTS["2022-blue-fall"]["sources"])
        self.assertNotIn("the-sixth-factor", CATALOGUE)
        self.assertNotIn("2026-the-sixth-factor", EVENTS)
        faction = EVENTS["2026-the-sixth-faction"]
        self.assertEqual(faction["rating"], 5)
        self.assertIn("books.json#338/yearRead/1", faction["sources"])
        self.assertIn("2026-the-sixth-factor", faction["formerIDs"])
        self.assertEqual(CATALOGUE["everyone-on-this-train-is-a-suspect"]["title"],
                         "Everyone on This Train Is a Suspect")
        self.assertNotIn("the-armchair-detective", CATALOGUE)
        pilot = EVENTS["2014-the-armchair-detective-the-pilot"]
        self.assertEqual(pilot["format"], "Kindle")
        self.assertIn("books.json#265/yearRead/1", pilot["sources"])
        self.assertIn("2014-the-armchair-detective", pilot["formerIDs"])

    def test_goodreads_edition_leads(self):
        leads = read_json(DATA / "goodreads-edition-leads.json")
        seen = set()
        for book_id, records in leads.items():
            self.assertIn(book_id, CATALOGUE)
            self.assertTrue(records)
            for record in records:
                self.assertLessEqual(set(record), {"goodreadsId", "binding", "publicationYear", "isbn13"})
                self.assertRegex(record["goodreadsId"], r"^\d+$")
                self.assertNotIn(record["goodreadsId"], seen)
                seen.add(record["goodreadsId"])
                if isbn := record.get("isbn13"):
                    self.assertRegex(isbn, r"^97[89]\d{10}$")
                    self.assertEqual(sum(int(d) * (1 if i % 2 == 0 else 3)
                                         for i, d in enumerate(isbn)) % 10, 0)

    def test_at_most_one_read_per_work_and_year(self):
        keys = [(event["book"], event["year"]) for event in EVENTS.values()]
        self.assertEqual(len(keys), len(set(keys)))
        for event in EVENTS.values():
            self.assertNotIn("occurrencesUncertain", event)
            self.assertNotEqual(event.get("status"), "unresolved")
        self.assertEqual(len(CATALOGUE["the-chase"]["reportedISBNs"]), 2)

    def test_book_ids_and_metadata(self):
        for key, book in CATALOGUE.items():
            self.assertRegex(key, r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
            self.assertTrue(book["title"].strip())
            self.assertTrue(book["sources"])
            self.assertNotIn("cover", book)


def check_publication(reference, silver_birch):
    paths = {f"reading/{y}/index.md" for y in {e["year"] for e in EVENTS.values()}}
    paths.update(e["post"].strip("/") + "/index.md" for e in EVENTS.values() if "post" in e)
    for relative in sorted(paths):
        if (reference / relative).read_bytes() != (silver_birch / relative).read_bytes():
            raise ValueError(f"Markdown output differs: {relative}")
    for event in EVENTS.values():
        if "post" in event and not (silver_birch / event["post"].strip("/") / "index.html").is_file():
            raise ValueError(f"Missing original journal post: {event['post']}")
    print(f"Verified {len(paths)} reading and microblog Markdown outputs and all original post routes.")


if __name__ == "__main__":
    if len(sys.argv) == 3:
        check_publication(*map(Path, sys.argv[1:]))
    else:
        unittest.main()
