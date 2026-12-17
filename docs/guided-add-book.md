# Guided book entry

Guided workflow for running `python3 scripts/add_book.py` without arguments. See [Adding books](authoring-books.md) for the current command.

Assume I just finished a book today. I should be able to record a reread without typing the author, finding an ISBN or knowing how the journal stores its data.

## Publish on your Own Site, Syndicate Elsewhere (POSSE)

The blog is the source of truth. Enter the read once. The catalogue identifies the work, the reading event records the completion, and the optional microblog post supplies the note and rating. Keep the journal usable without any external account.

### From authoring to publication

1. **Add locally.** Run `python3 scripts/add_book.py`. It writes blog content only. No credentials, staging or syndication required.
2. **Stage the content.** Review the changes and stage the reading files and optional note intended for this commit.
3. **Run Atmosphere.** Run `python3 scripts/atmosphere.py`. Compare the Git index with HEAD to identify changed reading events and linked notes. Preview the staged content and destinations, then syndicate the confirmed items. Use the event’s microblog permalink or the annual reading page for journal-only entries. A remote copy may appear before the blog URL goes live.
4. **Include the metadata.** Atmosphere writes and stages only the metadata returned by successful operations. Keep the document AT URI in post front matter, the BookHive ID and record URI on the work, and a fingerprint of the last syndicated content per event and destination. Exclude generated metadata from the fingerprint. Preserve unrelated staged and unstaged changes.
5. **Review, commit and push.** Check `git diff --cached` and run `python3 tests/check_reading.py`. Commit the content and metadata together, then push using the usual workflow. Atmosphere leaves Git commit and push to the author.
6. **Build and deploy.** Run the same repository commands locally or through any CI runner, including GitHub Actions. A local deployment can use the committed checkout directly, without pushing to a remote or waiting for CI.

Keep build and deployment logic in the repository. Neither step may require GitHub APIs, event payloads, Actions-specific variables or a GitHub-hosted remote. Runners supply configuration and credentials through the same interface as a local invocation. Build and deployment must leave tracked source unchanged and never trigger syndication.

Verify the full build and deployment path from a local checkout with no GitHub environment or remote configured. Check that tracked files remain unchanged.

### Staging and retries

For reading entries Atmosphere reads staged snapshots and groups changes by event, including note-only edits and events without notes. The annual log remains part of the journal. If the staged snapshot lacks required files or a metadata target has conflicting unstaged edits, explain what to resolve before sending anything. Preview mode must leave both Git and remote records untouched.

Apply corrections in the blog and rerun Atmosphere on the staged changes. Skip unchanged deliveries. Preserve successful metadata if another destination fails. Allow retry by event ID even after a commit. Recheck remote state after an interrupted run and flag conflicting remote edits for review. Never import them automatically.

## A reread with a rating

```text
What did you finish? Hunger Games

  1. The Hunger Games by Suzanne Collins (read in 2019)
  2. A different book

Which book? [1] ↵
A rating or note creates a public microblog post.
Rating out of 5 (Enter to skip) 5
Note (Enter to skip) ↵

The Hunger Games by Suzanne Collins · reread · 15 Dec 2026
New microblog post
  Finished reading: The Hunger Games by Suzanne Collins ★★★★★ 📚

Save? [Y/n] ↵
Saved to the 2026 reading journal and created the microblog post.
```

## A new book without a post

```text
What did you finish? The Harbour Map
Who's the author? Morgan Ellis

  1. The Harbour Map by Morgan Ellis (paperback, 2025)
  0. Use my details without an ISBN
  2. Edit search or retry

Which edition? [0] ↵
A rating or note creates a public microblog post.
Rating out of 5 (Enter to skip) ↵
Note (Enter to skip) ↵

The Harbour Map by Morgan Ellis · first read · 15 Dec 2026
Journal only
Save? [Y/n] ↵
Saved to the 2026 reading journal.
```

## Finding the book

1. Search the local catalogue by title first. Ignore case, punctuation, extra spaces and a leading article such as “The”. Show exact matches first, followed by close matches such as titles with a subtitle. Show the author and previous reading years for each. Default to a single unambiguous exact match. Require a choice for partial or multiple matches. Always offer “A different book”.
2. Selecting a work reuses its ID and author. Skip online lookup. An earlier reading year makes this a reread. If this year's entry is in progress, offer to mark it finished. If already finished, say so and offer to update it or exit, defaulting to exit. Keep one event per work per year.
3. If there are no matches or I choose a different book, ask for the author and run the existing online lookup. Show title, author, ISBN and edition details when available. Allow a selection, correcting the search, or continuing with the typed details. If offline or nothing matches, offer retry or save without an ISBN. Check the selected result against the catalogue again before creating a work. Ask before reusing a possible match.

## Sharing the read

Ask for a whole number from 1 to 5, then an optional plain-text note. Reprompt only the invalid field. Treat whitespace as empty. State that either answer creates a public-facing microblog post before asking for the rating.

| Rating | Note | Result |
| --- | --- | --- |
| Empty | Empty | Journal only |
| 4 | Empty | Finished reading line with ★★★★ |
| Empty | Text | Finished reading line without stars, then the note |
| 4 | Text | Finished reading line with ★★★★, then the note |

Use the existing “Finished reading” format with 📚. Put the note in a separate paragraph. Use the local date and timezone with a single timestamp for the post and event. Derive the filename and route from the date and book slug. Never overwrite another file. If a matching post already exists, offer to link it with its original date and rating. Preserve an already linked post on repeat runs. Blank answers never delete existing content.

## Saving and verification

- Preview the book, date, first read or reread, and the full post or “Journal only”. Declining or cancelling leaves all files untouched. Saving writes local files only.
- Reuse the existing journal writer for the annual log, legacy book list, catalogue and event. Include any new post in the same save so a failed write leaves no orphaned post. Record its Markdown path in both source lists and its route, timestamp and explicit rating on the event.
- Preserve existing flags for scripted use, backdating, format, edition and linking existing notes. Keep those choices out of the routine prompts.
- Test both walkthroughs, ambiguous titles, offline lookup, each rating and note combination, invalid ratings, finishing an in-progress book, repeat runs, filename collisions and cancellation in a temporary copy. Verify saved examples pass `python3 tests/check_reading.py` and reruns create no duplicate records or posts.

## Optional BookHive integration

Keep the journal as the primary record. Offer BookHive in the Atmosphere preview when configured. Leave it off by default. A blank rating and note still mean no microblog. I can independently choose to mark the book finished on BookHive.

```text
The Hunger Games by Suzanne Collins · reread · 15 Dec 2026
Journal + microblog · ★★★★★
Syndicate to BookHive now? [N] y
BookHive · finished · ★★★★★ · keep existing review
Publish to BookHive and stage metadata? [Y/n]
```

If I wrote a note, ask “Use your note as the public BookHive review? [y/N]”. Preview any replacement of an existing rating or review. BookHive delivery never triggers a Bluesky post. The [next phase of Atmosphere](atmosphere-publishing.md) will offer full-text Bluesky sharing independently.

### Matching and writing

- Reuse a confirmed BookHive ID on the catalogue work. Otherwise use [public search](https://github.com/nperez0111/bookhive/blob/main/lexicons/searchBooks.json) by title and check the author. Fold matches into the existing picker where possible. Confirm ambiguous results and allow skipping. A work match does not confirm an edition ISBN.
- Follow the login pattern in [atmosphere.py](../scripts/atmosphere.py) using `ATPROTO_APP_HANDLE` and `ATPROTO_APP_PASSWORD` with the AT Protocol client. Public search needs neither. Verify the signed-in handle in the preview. Never send the password to BookHive.
- Find the user's [book record](https://github.com/nperez0111/bookhive/blob/main/lexicons/book.json) by `hiveId` in their repository, paging as needed. Create only if absent. For a new record supply title, authors, hiveId and createdAt. For updates preserve its key, creation time and unrelated fields. Check the current CID before overwriting. Stop on conflicts or multiple matches.
- Set status to `buzz.bookhive.defs#finished` and use the actual finish timestamp. Double a 1–5 rating for BookHive's 1–10 field. Omitted inputs leave existing ratings and reviews intact.
- For a confirmed new reread, move the prior completion and its start date, if known, into [previousReads](https://github.com/nperez0111/bookhive/blob/main/lexicons/defs.json) once, newest first. Never reuse an old start date for a new read. History stores dates only. Do not invent dates for year-only local entries. Ask before replacing a conflicting completion and stop if the 50-entry limit would lose history.
- Retain a stable finish timestamp and event ID for retries, including reads without notes. If sharing fails, show “Blog content preserved. BookHive update pending.” Offer retry for that event without creating another journal entry. Recheck remote state before retrying, especially after a timeout.

### Verified behaviour and remaining checks

Ricky previously confirmed that BookHive indexes records written directly to his AT Protocol repository. Use direct repository writes for the guided command. Public search also returned The Hunger Games by Suzanne Collins on 17 December 2026.

Test that finishing a book marked as currently reading preserves its metadata and that retrying a reread after a timeout records the prior completion exactly once.

Verify that unstaged changes never reach BookHive and that returned metadata is staged alongside the content. Stage a correction and check that it updates the same record without adding a reread. Retry an older event after a newer read and check that the latest completion stays current.
