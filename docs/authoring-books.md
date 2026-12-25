# Adding books to the reading journal

## Guided entry

From the repository root, activate the project virtual environment and run the command without options.

```sh
source venv/bin/activate
python3 scripts/add_book.py
```

For a fresh environment use `python3 -m venv venv` and `venv/bin/python -m pip install -r scripts/requirements.txt atproto`. The optional AT Protocol client is only needed for publishing.

Start with the title. Select an existing work for a reread, or enter the author and choose an edition. Enter skips ISBN selection. A rating, a note or both create a microblog file. Skip both for a journal-only entry. Check the preview and confirm to save locally. The command lists the files to review and stage.

## Publish a reading entry

1. Run `python3 tests/check_reading.py`. Use `git add` on the files listed at save time, including the new note if present.
2. Run `python3 scripts/atmosphere.py --preview` to inspect staged entries without signing in. Commit, push and wait for deployment, or build and deploy locally.
3. Run `python3 scripts/atmosphere.py --use_commit` for the latest commit. Atmosphere checks the deployed annual reading page and any linked note before offering destinations. Set `ATPROTO_APP_HANDLE` and `ATPROTO_APP_PASSWORD` for publishing.
4. Choose independently whether to share the full note on Bluesky and whether to update BookHive. For a new BookHive match check the author before selecting a result. Sharing the note as a review is optional. The command stages returned metadata. Review `git diff --cached`, then commit and push as usual.

To retry a committed read, run `python3 scripts/atmosphere.py --event 2026-the-hunger-games --preview` with your event ID. Remove `--preview` to choose destinations. The same run can include articles, microblogs and reading entries. Use `--publish-bluesky --event 2026-the-hunger-games` to offer only the Bluesky post. See the [guided workflow](guided-add-book.md) for details.

See the [Atmosphere publishing plan](atmosphere-publishing.md) for destination defaults, editing and retries.

## Find missed BookHive updates

Run `python3 scripts/atmosphere.py --pending` to compare the Git index with the public BookHive collection for the blog’s AT Protocol identity. This reads all pages without signing in, publishing or updating local files. A failed lookup stops the check.

The check compares record URIs, BookHive IDs, ISBNs and normalised titles and authors. It checks both current and previous completions by year, matching the journal’s one-read-per-year model. An earlier read alone does not cover a later reread. Uncertain matches are counted separately. Titles and author credits can differ between editions, so review a proposed match before publishing.

- `--pending --details` shows matched and uncertain dated entries.
- `--pending --include-undated` expands the year-only list. Combine with `--details` for a full audit.
- `--pending --offline` checks local receipts only. Manual BookHive entries may appear as pending.

Run `python3 scripts/atmosphere.py --event EVENT_ID` with an ID from the list. Decline Bluesky to update BookHive alone.

## Scripted entry

Passing options uses the existing scripted workflow.

```sh
python3 scripts/add_book.py --title "The Harbour Map" --author "Morgan Ellis" --year 2026 --format Kobo --no-isbn --yes
python3 scripts/add_book.py --book-id the-harbour-map --year 2027 --format Kobo --no-isbn --yes
```

Pass `--isbn` for an ISBN from the edition you read, or `--no-isbn` to skip lookup. A confirmed ISBN is recorded on the reading event, so a reread can use a different edition. When `--yes` accepts a lookup result, the script records it as an ISBN lead. Use `--book-id` for a reread or to find an existing work by ID when the title has changed. Pass `--status reading` for a book in progress and `--status finished` to clear that status.

For manual edits, use the matching source references below.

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

The annual Markdown entry is enough source evidence for a manual addition. When the script updates the legacy `data/books.json`, it automatically records that row in the catalogue as `books.json#N` and its year occurrence in the event as `books.json#N/yearRead/M`. Both positions are one-based.

## Add a reading note when you have one

A year-only entry appears in its annual archive. To include a dated note in **Recent reading**, publish it under `content/microblog/` and use the existing [reading note format](../content/microblog/2026-12-05-sunrise-on-the-reaping.md).

To attach an existing note with the script, add both `--note content/microblog/YYYY-MM-DD-title.md` and `--post /microblog/YYYY-MM-DD-title/` to your command. The note supplies the date and any explicit star rating. For a manual edit, follow these steps.

- Add the note’s source path to both `sources` arrays.
- Set `post` on the event to the published path, including its trailing slash. Copy the note’s front matter date into `posted`.
- Include `rating` only when the note gives an explicit rating. The reading page gets its excerpt from the note.

For a book in progress, `"status": "reading"` places it under **Currently reading**. Remove that status when you finish the book.

## Check the change

```sh
python3 tests/check_reading.py
mise run preview-birch
```

Open `/reading/` and the relevant annual archive in the preview. Check the title, format, and any note or rating you added. When adding a year page, check that it appears in the year navigation.

## Local utilities Book form

Select Book in Quick Post for a finished book with a public note. Supply the title
and author. The link is optional. The comment can include a rating such as ★★★★☆. The form
uses the blog checkout's virtual environment and `scripts/book_form.py`.
It matches the title and author against the catalogue, reuses the work for
a later year's reread and saves the note, reading event, annual list and
legacy catalogue together. Use the guided command for editions, corrections,
an existing linked note or a journal entry without a note.

Dry run saves the files locally and skips Git. Review those edits and commit
them yourself before using the form again for that book. Normal submission
requires main and clean journal files. It pulls before saving, then commits
the reading files and pushes. If Git fails after saving, inspect the working
tree and latest commit before retrying. Once deployed, use the event ID
returned by the form with `scripts/atmosphere.py --event EVENT_ID --preview`.

## Books in the syndication dashboard

In Quick Post, open **Syndication → Books**. The reading journal comparison
runs separately from the cached inventory for other destinations. Search by
author, title, year or event ID. The same work can have several journal rows.
A completion from a previous year only covers that year's read.

Open **Manage BookHive** to use the authenticated Books panel at
`/syndication/#books`. Refresh books to compare the authoring index with the
public BookHive library. The panel initially shows dated, unshared reads
when available. Review indicates an uncertain match. Year only and Needs time
require a reliable finish timestamp. Unknown means the remote scan failed.

Choose **Preview BookHive** for one unshared entry. Select a matching edition
if prompted. Check the title, author, finish time, rating and any prior read.
Only the confirmation button changes BookHive. It preserves an existing review,
adds no new review, and never publishes to Bluesky. If a remote or local record
changes after preview, start again. A failed read-back calls for a fresh
inventory check before any retry.

After a confirmed, verified BookHive update, the dashboard commits only the
changed reading receipt files and pushes to main. The confirmation shows the
commit ID. If Git fails after delivery, use **Retry Git sync** to finish the
saved change without calling BookHive again. Existing local edits to either
receipt file stop publication before any remote write. The manual Atmosphere
CLI retains its separate staging and review step.

Both services run `scripts/book_dashboard.py` from the shared authoring root.
Until main includes that script, install it with the matching reading_publish.py
in `.preview/book-tools/`. The Quick Post route only runs inventory. The utils
service requires its usual dashboard login and the shared authoring lock for
preview and confirmation. Test locally with `venv/bin/python tests/check_book_dashboard.py`.
