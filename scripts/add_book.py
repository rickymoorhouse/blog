import datetime
import fcntl
import json
import os
import re
import stat
import tempfile
import unicodedata
from pathlib import Path

import click

ROOT = Path(__file__).resolve().parent.parent


def normalize_isbn(isbn):
    s = re.sub(r"[\s\-]", "", isbn or "").upper()
    if re.fullmatch(r"97[89][0-9]{10}", s) and sum(
        int(digit) * (3 if i % 2 else 1) for i, digit in enumerate(s)
    ) % 10 == 0:
        return s
    if re.fullmatch(r"[0-9]{9}[0-9X]", s) and (
        sum((10 - i) * int(digit) for i, digit in enumerate(s[:9]))
        + (10 if s[-1] == "X" else int(s[-1]))
    ) % 11 == 0:
        return isbn10_to_13(s)
    return None


def isbn10_to_13(isbn10):
    digits = [int(c) for c in isbn10[:9]]
    base = [9, 7, 8] + digits
    check = (10 - sum((3 if i % 2 else 1) * d for i, d in enumerate(base)) % 10) % 10
    return "".join(map(str, base)) + str(check)


def normalize_title(s):
    return re.sub(r"[^\w\s]", "", (s or "").lower()).strip()


def title_matches(target, candidate):
    if not candidate:
        return False
    stripped = re.sub(r"\[.*?\]", "", candidate)
    return normalize_title(stripped) == target


def lookup_isbns(title, author, limit=8):
    try:
        import requests
    except ImportError:
        click.echo("Edition search needs requests. Use the project virtual environment.", err=True)
        return []
    candidates = []
    seen = set()
    target = normalize_title(title)

    def add(source, ctitle, cauthor, isbn):
        norm = normalize_isbn(isbn)
        if norm and norm not in seen and title_matches(target, ctitle):
            seen.add(norm)
            candidates.append(
                {"title": ctitle, "author": cauthor or "?", "isbn": norm, "source": source}
            )

    try:
        q = f"intitle:{title} inauthor:{author}"
        r = requests.get(
            "https://www.googleapis.com/books/v1/volumes", params={"q": q, "maxResults": 5}, timeout=15
        )
        r.raise_for_status()
        for item in r.json().get("items", [])[:5]:
            vi = item.get("volumeInfo", {})
            isbn13 = next(
                (i.get("identifier") for i in vi.get("industryIdentifiers", []) if i.get("type") == "ISBN_13"),
                None,
            )
            if isbn13:
                add("Google Books", vi.get("title"), ", ".join(vi.get("authors") or []), isbn13)
    except Exception as e:
        click.echo(f"Google Books lookup failed: {e}", err=True)

    try:
        params = {"title": title, "author": author, "fields": "title,author_name,isbn"}
        r = requests.get("https://openlibrary.org/search.json", params=params, timeout=15)
        r.raise_for_status()
        for doc in r.json().get("docs", [])[:4]:
            authors = doc.get("author_name") or ["?"]
            for isbn in doc.get("isbn") or []:
                add("Open Library", doc.get("title"), authors[0], isbn)
                if len(candidates) >= limit:
                    break
            if len(candidates) >= limit:
                break
    except Exception as e:
        click.echo(f"Open Library lookup failed: {e}", err=True)

    return candidates[:limit]


def lookup_and_pick(title, author, accept):
    candidates = lookup_isbns(title, author)
    if not candidates:
        click.echo("No ISBN found via lookup.")
        manual = click.prompt("Enter ISBN manually (or press Enter to skip)", default="", show_default=False)
        return normalize_isbn(manual) or None

    click.echo("\nFound possible matches:")
    for i, c in enumerate(candidates, 1):
        click.echo(f"  {i}. {c['title']} by {c['author']} — {c['isbn']} ({c['source']})")

    if accept:
        return candidates[0]["isbn"]

    choice = click.prompt("\nWhich match to use? (number, 0 to skip)", default="1", show_default=False)
    if choice.strip() == "0":
        manual = click.prompt("Enter ISBN manually (or press Enter to skip)", default="", show_default=False)
        return normalize_isbn(manual) or None
    try:
        idx = int(choice) - 1
        if idx < 0:
            raise IndexError
        return candidates[idx]["isbn"]
    except (ValueError, IndexError):
        click.echo("Invalid choice, skipping ISBN.", err=True)
        return None


def match_key(value):
    return re.sub(r"[^\w]", "", unicodedata.normalize("NFKD", value.casefold()))


def book_key(catalogue, title, author, book_id):
    if book_id:
        if book_id not in catalogue:
            raise click.ClickException(f"Unknown book ID: {book_id}")
        return book_id
    matching = [key for key, work in catalogue.items()
                if match_key(work["title"]) == match_key(title)
                and match_key(work.get("author", "")) == match_key(author)]
    if len(matching) > 1:
        raise click.ClickException("Multiple works match. Pass --book-id: " + ", ".join(matching))
    if matching:
        return matching[0]

    def slug(value):
        ascii_text = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
        return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")

    key = slug(title)
    if not key:
        raise click.ClickException("The title cannot be converted to a book ID.")
    if key in catalogue:
        key = f"{key}-{slug(author)}".rstrip("-")
    if key in catalogue:
        raise click.ClickException(f"Book ID already exists: {key}. Check the existing work.")
    return key


def annual_source(path, title, author, year, event_sources):
    content = path.read_text() if path.exists() else None
    if content is None:
        content = f"---\ntitle: {year} Reading Log\ndate: {year}-01-01\n---\n\n"
    prefix = f"{year}.md:"
    for source in event_sources:
        if source.startswith(prefix):
            return content, source

    entry = f"- {title} - {author}"
    lines = content.splitlines()
    for position, line in enumerate(lines, 1):
        if line.strip() == entry:
            return content, f"{prefix}{position}"
    separator = "\n" if content and not content.endswith("\n") else ""
    return f"{content}{separator}{entry}\n", f"{prefix}{len(lines) + 1}"


def legacy_source(legacy, work, event, year, isbn):
    rows = legacy["books"]
    owned = [int(ref.removeprefix("books.json#")) - 1
             for ref in work["sources"] if ref.startswith("books.json#")]
    if owned:
        existing = next((ref for ref in event["sources"]
                         if ref.startswith("books.json#") and "/yearRead/" in ref), None)
        row_number = int(existing.split("/")[0].split("#")[1]) - 1 if existing else owned[0]
        row = rows[row_number]
    else:
        row_number = len(rows)
        row = {"title": work["title"], "author": work["author"], "isbn": isbn or ""}
        rows.append(row)
    years = row.setdefault("yearRead", [])
    year_text = str(year)
    if year_text not in years:
        years.append(year_text)
    if isbn and not row.get("isbn"):
        row["isbn"] = isbn
    source = f"books.json#{row_number + 1}"
    return source, f"{source}/yearRead/{years.index(year_text) + 1}"


def note_fields(note, post, year):
    if not note:
        return {}
    source = note.resolve()
    if not source.is_relative_to(ROOT / "content" / "microblog") or source.suffix != ".md":
        raise click.ClickException("--note must be a Markdown file under content/microblog/.")
    text = source.read_text()
    frontmatter, separator, body = text.removeprefix("---\n").partition("\n---\n")
    if not text.startswith("---\n") or not separator:
        raise click.ClickException("The reading note needs YAML front matter.")
    stamp = re.search(r"^date: (\S+)$", frontmatter, re.M)
    if not stamp or not re.search(r"finished reading|currently reading|started reading|📚|📖|[★⭐]", body, re.I):
        raise click.ClickException("Use a reading note with a date in its front matter.")
    try:
        posted = datetime.datetime.fromisoformat(stamp[1])
    except ValueError as error:
        raise click.ClickException("The reading note needs an ISO date.") from error
    if posted.year != year or (len(stamp[1]) > 10 and posted.tzinfo is None):
        raise click.ClickException("The note must match --year and include an offset if it has a time.")
    if not re.fullmatch(r"/microblog/[^/?#\s]+/", post):
        raise click.ClickException("--post must be the published /microblog/.../ path.")
    fields = {"post": post, "posted": stamp[1]}
    stars = re.search(r"[★☆]+", body)
    if stars:
        rating = stars[0].count("★")
        if not 1 <= rating <= 5:
            raise click.ClickException("The note’s star rating must be from one to five.")
        fields["rating"] = rating
    return source.relative_to(ROOT).as_posix(), fields


def add_source(record, source):
    if source not in record["sources"]:
        record["sources"].append(source)


def records_json(records):
    rows = [f"  {json.dumps(key)}: {json.dumps(value, ensure_ascii=False)}"
            for key, value in records.items()]
    return "{\n" + ",\n".join(rows) + "\n}\n"


def save_files(updates):
    originals = {path: path.read_bytes() if path.exists() else None for path in updates}
    staged = {}
    applied = []
    try:
        for path, content in updates.items():
            encoded = content.encode("utf-8")
            if encoded == originals[path]:
                continue
            with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
                staged[path] = Path(temporary.name)
                temporary.write(encoded)
            mode = stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o644
            staged[path].chmod(mode)
        for path, temporary in staged.items():
            temporary.replace(path)
            applied.append(path)
    except OSError:
        for path in reversed(applied):
            if originals[path] is None:
                path.unlink()
            else:
                path.write_bytes(originals[path])
        raise
    finally:
        for temporary in staged.values():
            temporary.unlink(missing_ok=True)


def record_book(title, author, year, book_id, isbn, confirmed_isbn, read_format, status, note,
                new_text=None, finished_at=None):
    data_dir = ROOT / "data" / "reading"
    catalogue_path = data_dir / "catalogue.json"
    events_path = data_dir / "events.json"
    legacy_path = ROOT / "data" / "books.json"
    annual_path = ROOT / "content" / "reading" / f"{year}.md"
    directory = os.open(data_dir, os.O_RDONLY)
    try:
        fcntl.flock(directory, fcntl.LOCK_EX)
        catalogue = json.loads(catalogue_path.read_text())
        events = json.loads(events_path.read_text())
        legacy = json.loads(legacy_path.read_text())
        key = book_key(catalogue, title, author, book_id)
        work = catalogue.setdefault(key, {"title": title, "author": author, "sources": []})
        if not work.get("author"):
            work["author"] = author
        event_id = next((identifier for identifier, entry in events.items()
                         if entry["book"] == key and entry["year"] == year), f"{year}-{key}")
        event = events.setdefault(event_id, {"book": key, "year": year, "sources": []})
        annual, source = annual_source(annual_path, work["title"], work.get("author") or author,
                                       year, event["sources"])
        references = [source]
        if note:
            note_source, fields = note
            if event.get("post", fields["post"]) != fields["post"] or any(
                item.get("post") == fields["post"] or note_source in item["sources"]
                for identifier, item in events.items() if identifier != event_id
            ):
                raise click.ClickException("The post or reading event is already linked elsewhere.")
            event.pop("rating", None)
            event.update(fields)
            references.append(note_source)
        for reference in references:
            if any(reference in other["sources"] for other_key, other in catalogue.items() if other_key != key):
                raise click.ClickException(f"{reference} is already linked to another work.")
            add_source(work, reference)
            add_source(event, reference)

        legacy_work, legacy_read = legacy_source(legacy, work, event, year, isbn)
        add_source(work, legacy_work)
        add_source(event, legacy_read)
        if confirmed_isbn:
            work.setdefault("isbn13", confirmed_isbn)
            event["isbn13"] = confirmed_isbn
        elif isbn and isbn not in work.get("reportedISBNs", []) and isbn != work.get("isbn13"):
            work.setdefault("reportedISBNs", []).append(isbn)
        if read_format:
            event["format"] = read_format
        if status == "finished":
            event.pop("status", None)
        elif status:
            event["status"] = status

        extra = {}
        if finished_at:
            event["finishedAt"] = finished_at
        if new_text:
            path = ROOT / note[0]
            if path.exists():
                raise click.ClickException(f"Refusing to overwrite {path}")
            extra[path] = new_text
        save_files({
            **extra,
            annual_path: annual,
            legacy_path: json.dumps(legacy, indent=2, ensure_ascii=True),
            catalogue_path: records_json(dict(sorted(catalogue.items()))),
            events_path: records_json(events),
        })
        return event_id
    finally:
        os.close(directory)


def title_key(title):
    return match_key(re.sub(r"^(the|an|a)\s+", "", title.strip(), flags=re.I))


def choose_work(title, catalogue, events):
    target = title_key(title)
    matches = []
    for key, work in catalogue.items():
        candidate = title_key(work["title"])
        if candidate == target or (len(target) >= 3 and target in candidate):
            matches.append((candidate != target, key))
    if not matches:
        return None
    matches.sort()
    for number, (_, key) in enumerate(matches, 1):
        work = catalogue[key]
        years = sorted(str(e["year"]) for e in events.values() if e["book"] == key)
        click.echo(f"{number}. {work['title']} by {work.get('author', '?')} ({', '.join(years)})")
    click.echo(f"{len(matches)+1}. A different book")
    default = 1 if sum(not partial for partial, _ in matches) == 1 else None
    choice = click.prompt("Which book?", type=click.IntRange(1, len(matches)+1), default=default)
    return matches[choice-1][1] if choice <= len(matches) else None


def required_text(label):
    while True:
        value = click.prompt(label).strip()
        if value and len(value.splitlines()) == 1:
            return value


def choose_edition(title, author):
    while True:
        candidates = lookup_isbns(title, author)
        for i, item in enumerate(candidates, 1):
            click.echo(f"{i}. {item['title']} by {item['author']} ({item['isbn']}, {item['source']})")
        if not candidates:
            click.echo("No editions found.")
        click.echo("0. Use my details without an ISBN")
        click.echo(f"{len(candidates)+1}. Edit search or retry")
        choice = click.prompt("Which edition?", type=click.IntRange(0, len(candidates)+1), default=0)
        if choice == 0:
            return title, author, None
        if choice <= len(candidates):
            item = candidates[choice-1]
            return item["title"], author if item["author"] == "?" else item["author"], item["isbn"]
        title = click.prompt("Title", default=title).strip() or title
        author = click.prompt("Author", default=author).strip() or author


def compose_note(key, title, author, stamp):
    click.echo("A rating or note creates a public microblog post when the blog deploys.")
    while True:
        rating = click.prompt("Rating out of 5 (Enter to skip)", default="", show_default=False).strip()
        if rating in ("", "1", "2", "3", "4", "5"):
            break
        click.echo("Enter a whole number from 1 to 5 or leave blank.")
    while True:
        message = click.prompt("Note (Enter to skip)", default="", show_default=False).strip()
        if rating or not re.search("[★☆]", message):
            break
        click.echo("Use the rating prompt for stars or omit star symbols from this note.")
    if not (rating or message):
        return None, None
    slug = f"{stamp[:10]}-{key}"
    path = ROOT / "content/microblog" / f"{slug}.md"
    if path.exists():
        if click.confirm(f"Link existing note {path.name} instead?", default=False):
            return note_fields(path, f"/microblog/{slug}/", int(stamp[:4])), None
        raise click.Abort()
    fields = {"post": f"/microblog/{slug}/", "posted": stamp}
    body = f"Finished reading: {title} by {author}"
    if rating:
        fields["rating"] = int(rating)
        body += " " + "★" * int(rating)
    body += " 📚"
    if message:
        body += "\n\n" + message
    text = f"---\ndate: {stamp}\n---\n\n{body}\n"
    return (path.relative_to(ROOT).as_posix(), fields), text


def guided():
    catalogue = json.loads((ROOT / "data/reading/catalogue.json").read_text())
    events = json.loads((ROOT / "data/reading/events.json").read_text())
    now = datetime.datetime.now().astimezone().replace(microsecond=0)
    title = required_text("What did you finish?")
    key = choose_work(title, catalogue, events)
    isbn = None
    if not key:
        title, author, isbn = choose_edition(title, required_text("Who's the author?"))
        candidate = book_key(catalogue, title, author, None)
        if candidate in catalogue:
            if not click.confirm(f"Reuse existing {title} by {author}?"):
                raise click.Abort()
            key = candidate
        elif isbn:
            for other, work in catalogue.items():
                if isbn in [work.get("isbn13"), *work.get("reportedISBNs", [])]:
                    if click.confirm(f"ISBN matches {work['title']} by {work.get('author')}. Reuse it?"):
                        key = other
                    break
    if key:
        title, author = catalogue[key]["title"], catalogue[key].get("author")
        if not author:
            author = required_text("Author")
    work_id = book_key(catalogue, title, author, key)
    history = {e["year"]: e for e in events.values() if e["book"] == work_id}
    current = history.get(now.year, {})
    if current:
        question = "Mark as finished?" if current.get("status") else "Already finished this year. Update?"
        if not click.confirm(question, default=bool(current.get("status"))):
            return
    stamp = current.get("finishedAt") or current.get("posted") or now.isoformat()
    if current.get("status"):
        stamp = now.isoformat()
    note = text = None
    if "post" not in current:
        note, text = compose_note(work_id, title, author, stamp)
        if note:
            stamp = note[1]["posted"]
    kind = "reread" if any(y < now.year for y in history) else "first read"
    click.echo(f"{title} by {author} · {kind} · {stamp[:10]}")
    if note:
        click.echo(text or (ROOT / note[0]).read_text())
    else:
        click.echo(current.get("post", "Journal only"))
    if not click.confirm("Save?", default=True):
        return
    event_id = record_book(title, author, now.year, key, isbn, bool(isbn), None, "finished",
                           note, text, stamp)
    click.echo(f"Saved {event_id} locally. Review these files before staging:")
    for path in (f"content/reading/{now.year}.md", "data/books.json", "data/reading/catalogue.json",
                 "data/reading/events.json"):
        click.echo(f"  {path}")
    if note:
        click.echo(f"  {note[0]}")


@click.command()
@click.option("--title", help="Book title (prompted if omitted)")
@click.option("--author", help="Book author (prompted if omitted)")
@click.option("--book-id", help="Reuse an existing catalogue ID, including for title variants")
@click.option("--isbn", help="ISBN of the edition you read")
@click.option("--no-isbn", is_flag=True, help="Skip the optional ISBN lookup")
@click.option("--year", type=click.IntRange(1000, 9999), default=lambda: datetime.date.today().year,
              show_default="current year", help="Reading log year")
@click.option("--format", "read_format", help="Reading format, such as Kobo, Kindle or Paperback")
@click.option("--status", type=click.Choice(["reading", "finished", "unfinished"]))
@click.option("--note", type=click.Path(exists=True, dir_okay=False, path_type=Path),
              help="Existing reading note under content/microblog/")
@click.option("--post", help="Published path of the reading note")
@click.option("--yes", is_flag=True, help="Skip confirmation and accept the first ISBN lookup result as a lead")
def main(title, author, book_id, isbn, no_isbn, year, read_format, status, note, post, yes):
    """Add a book and its reading event to the reading journal."""
    ctx = click.get_current_context()
    if all(ctx.get_parameter_source(name) == click.core.ParameterSource.DEFAULT for name in ctx.params):
        try:
            return guided()
        except (ValueError, OSError) as error:
            raise click.ClickException(str(error)) from error
    if bool(note) != bool(post):
        raise click.UsageError("--note and --post must be supplied together.")
    if isbn and no_isbn:
        raise click.UsageError("Choose either --isbn or --no-isbn.")
    note = note_fields(note, post, year)
    if book_id:
        work = json.loads((ROOT / "data" / "reading" / "catalogue.json").read_text()).get(book_id)
        if not work:
            raise click.ClickException(f"Unknown book ID: {book_id}")
        title = title or work["title"]
        author = author or work.get("author")
    title = (title or click.prompt("Title")).strip()
    author = (author or click.prompt("Author")).strip()
    if not title or not author or len(title.splitlines()) != 1 or len(author.splitlines()) != 1:
        raise click.ClickException("Title and author must each be a nonempty single line.")

    confirmed_isbn = None
    if isbn:
        confirmed_isbn = isbn = normalize_isbn(isbn)
        if not isbn:
            raise click.ClickException("The supplied ISBN has an invalid format or checksum.")
    elif not no_isbn:
        entered = click.prompt("ISBN (blank to look up, 0 to skip)", default="", show_default=False).strip()
        if entered and entered != "0":
            confirmed_isbn = isbn = normalize_isbn(entered)
            if not isbn:
                raise click.ClickException("The supplied ISBN has an invalid format or checksum.")
        elif not entered:
            isbn = lookup_and_pick(title, author, yes)
            if isbn and not yes:
                confirmed_isbn = isbn

    if not yes:
        click.echo(f"\nAdding for {year}: {title} by {author} (ISBN {isbn or 'n/a'})")
        if not click.confirm("Continue?"):
            raise click.Abort()
    try:
        event_id = record_book(title, author, year, book_id, isbn, confirmed_isbn,
                               read_format, status, note)
    except (OSError, ValueError) as error:
        raise click.ClickException(str(error)) from error
    click.echo(f"Recorded {event_id} in the reading journal.")


if __name__ == "__main__":
    main()
