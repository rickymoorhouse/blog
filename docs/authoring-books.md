# Adding books to the reading journal

From the repository root, add the book to the annual Markdown log, record the work in the catalogue, and add the reading event. For a reread, reuse the existing catalogue entry.

## Add the annual source

Append `- Book Title - Author Name` to `content/reading/YYYY.md`. Keep existing lines in place because catalogue and event sources cite line numbers. Run `nl -ba content/reading/2026.md | tail` to find the new line number, substituting the reading year as needed.

For a new year, copy the front matter pattern from [the 2026 log](../content/reading/2026.md) and update its title and date. The date in the front matter belongs to the archive page. The year navigation picks up the new page automatically.

## Record the work and the read

The following example uses a fictional book and assumes the annual line was appended at line 31. Use the actual line number in both source lists.

In [`data/reading/catalogue.json`](../data/reading/catalogue.json), add a lower-case, hyphenated book ID for a new work. Keep this ID even if the title or author credit changes later. For an existing work, append the new source to its existing `sources` list.

```json
"the-harbour-map": {
  "title": "The Harbour Map",
  "author": "Morgan Ellis",
  "sources": ["2026.md:31"]
}
```

In [`data/reading/events.json`](../data/reading/events.json), add an event keyed by year and book ID. Record the format when you know it, for example `Kobo`, `Kindle` or `Paperback`. An ISBN is optional. Use the catalogue’s `isbn13` field when you have confirmed the ISBN for the edition.

```json
"2026-the-harbour-map": {
  "book": "the-harbour-map",
  "year": 2026,
  "format": "Kobo",
  "sources": ["2026.md:31"]
}
```

Keep one event per book per year. Add new evidence to the existing event for that year. For a reread in a different year, add an event for the new year using the same book ID. The journal displays the reread label automatically.

The annual Markdown entry is enough source evidence for a new read. If you use `scripts/add_book.py`, it also writes to the legacy `data/books.json`. Record that row in the catalogue as `books.json#N` and its year occurrence in the event as `books.json#N/yearRead/M`. Both positions are one-based. The script leaves the catalogue and event files for you to update.

## Add a reading note when you have one

A year-only entry appears in its annual archive. To include a dated note in **Recent reading**, publish it under `content/microblog/` and use the existing [reading note format](../content/microblog/2026-12-05-sunrise-on-the-reaping.md).

- Add the note’s source path to both `sources` arrays.
- Set `post` on the event to the published path, including its trailing slash. Copy the note’s front matter date into `posted`.
- Include `rating` only when the note gives an explicit rating. The reading page gets its excerpt from the note.

For a book in progress, `"status": "reading"` places it under **Currently reading**. Remove that status when you finish the book.

## Check the change

```sh
python3 tests/check_reading.py
mise run preview-birch
```

Open `/reading/` and the relevant annual archive in the preview. Check the title, format, and any note or rating you added. When adding a year page, update the expected year-link count in the [reading browser check](../tests/silver-birch/theme.spec.cjs).
