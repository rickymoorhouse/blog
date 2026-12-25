"""Save a finished book from the local utilities form. No network or Git writes."""
import datetime
import json
import re
import sys

import click

import add_book as journal


def save(title, author, body):
    title, author = title.strip(), author.strip()
    if not title or not author or any(c in title + author for c in "\r\n"):
        raise click.ClickException("Enter a single line for each title and author.")
    now = datetime.datetime.now().astimezone().replace(microsecond=0)
    data = journal.ROOT / "data/reading"
    catalogue = json.loads((data / "catalogue.json").read_text())
    key = journal.book_key(catalogue, title, author, None)
    events = json.loads((data / "events.json").read_text())
    current = next((e for e in events.values() if e["year"] == now.year and e["book"] == key), {})
    if current and not current.get("status"):
        raise click.ClickException("Already finished this year. Use the guided command to edit this entry.")
    stamp = now.isoformat()
    slug = f"{stamp[:10]}-{key}"
    path = f"content/microblog/{slug}.md"
    fields = {"post": f"/microblog/{slug}/", "posted": stamp}
    stars = re.search("[★☆]+", body)
    if stars:
        rating = stars[0].count("★")
        if not 1 <= rating <= 5:
            raise click.ClickException("Use one to five filled stars for the rating.")
        fields["rating"] = rating
    text = f"---\ndate: {stamp}\n---\n\n{body}\n"
    event = journal.record_book(title, author, now.year, None, None, False, None,
                                "finished", (path, fields), text, stamp)
    return {"event": event, "note": path, "year": now.year}


if __name__ == "__main__":
    try:
        print(json.dumps(save(**json.load(sys.stdin))))
    except click.ClickException as error:
        error.show()
        sys.exit(1)
