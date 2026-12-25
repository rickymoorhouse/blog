# Publishing with Atmosphere

The blog is the source of truth. Preview staged changes offline, deploy the website, then run [Atmosphere](../scripts/atmosphere.py) to choose destinations. Building or deploying the site never sends social posts.

## Publish first

1. Stage the content and run `python3 scripts/atmosphere.py --preview`.
2. Commit and push through the usual deployment workflow, or build and deploy locally with `./scripts/publish.sh`. Wait for the site to update.
3. Run `python3 scripts/syndication.py status` and open `.preview/syndication.html`. This refreshes the local dashboard using the public inventory.
4. Run `python3 scripts/atmosphere.py --use_commit` for the latest commit. For individual posts or reads use `--post PATH` or `--event ID`. With no arguments Atmosphere scans staged changes.
5. For CLI runs, review and commit successful delivery metadata separately. Those fields do not change the website version.

The authenticated utils dashboard commits and pushes receipt changes after
you confirm a delivery, import or reconciliation. It updates only the map or
the reading journal receipt files for that operation. Previews and inventory
checks leave Git alone. **Retry Git sync** retries a saved receipt in the
authoring checkout without calling the external service again. If main has
diverged or the saved change no longer matches, inspect the checkout before
continuing. The dashboard never force-pushes.

### Website status

| State | Meaning |
| --- | --- |
| Draft | Marked as a draft locally |
| Scheduled | Publication date is in the future |
| Unpublished | Absent from the deployed inventory and never seen by this dashboard |
| Live | Local Markdown and authored front matter match the deployed inventory |
| Changed | The deployed version differs from the local version |
| Missing | Previously seen by this dashboard and now absent from the deployed inventory |
| Unknown | The inventory or local source could not be verified |

The dashboard compares tracked working files. Atmosphere checks the selected Git snapshot and also fetches the public HTML at the deployed URL before offering any destination. It requires a matching version marker. Journal-only reads require the matching event and work on the annual reading page. Linked notes require both pages. A missing marker, an HTTP error or an unavailable inventory blocks sending. Preview remains available offline.

The build script generates `/publication.json` and adds version markers to rendered pages. A plain Hugo preview or a local build cannot establish production status. The first deployment of this build is required before syndication can resume. Version checks cover authored text and front matter, excluding delivery metadata. Photo bundles also compare ordered original image names and bytes. Other sections exclude linked asset bytes. The dashboard keeps previously observed identifiers in `.preview/publication-history.json`. Removing this file resets the distinction between Missing and Unpublished.

### Bluesky reconciliation

Hugo loads the conversation from the source path’s `destinations.bluesky` entry in `data/syndication.json`. It uses the saved post URL or derives it from the AT URI. Existing `bsky` front matter remains a fallback. A dashboard suggestion alone never enables comments. Deploy the map with the site to display a newly linked thread.

Run `venv/bin/python scripts/syndication.py status` and filter by **Bluesky**. The dashboard scans every page of the account’s public `app.bsky.feed.post` collection. It compares mapped and legacy record IDs, canonical blog links in text, facets and link cards, and Standard.site document references. The links in the Bluesky column show the date and evidence for each candidate.

| State | Meaning |
| --- | --- |
| Matched | A single mapped record exists without conflicting evidence. |
| Unrecorded | One candidate was found without a map entry. Inspect the link before associating it. |
| Review | Multiple candidates, a reply, conflicting references or an invalid association need inspection. |
| Local only | The scan found no association. Posts without a deployed URL have limited matching evidence. |
| Missing remotely | The mapped record is absent from a complete scan. |
| Unknown | The scan failed or the website inventory could not establish a match. |
| Not applicable | External photo links are excluded. |

Neither `status` nor `reconcile` saves Bluesky suggestions or changes public posts. The latter can still save Standard.site and Sifa associations. Use `status` for a read-only scan. Do not use `publish` to adopt a candidate because it can change the public post.

### Photo inventory

Run `venv/bin/python scripts/syndication.py status` and choose **Photos** in the dashboard. Expand the image count for local previews. **External** opens the original Instagram link. Until the first deployment with photo tracking, website status for bundles is **Unknown**. The build checks the rendered gallery against the original files in filename order and records the rendered URLs and SHA-256 hashes. A mismatched gallery fails the build. Generated previews are excluded.

The **Grain** filter compares public galleries, memberships and photos. **Review** includes possible backlinks, identical image bytes and similar titles within three days. Choose **Compare photos** to inspect the local and Grain galleries side by side. Select thumbnails independently to check different orders. The public images load when the comparison opens. Selecting a thumbnail leaves the map unchanged. **Local only** means no candidate was found. **Grain only** shows remote galleries separately. An incomplete scan gives **Unknown**. Saved associations can show **Matched** or **Changed** based on the selection, order, original hashes, exported blobs and backlink.

Both `status` and `reconcile` leave Grain records and photo associations untouched. Use `status` for a fully read-only comparison of destinations. See the [photo workflow design](photo-syndication.md).

### Publish a Grain gallery

In the Photos dashboard or a Grain HTML preview, click **Choose Grain photos**. Select JPEGs in gallery order. Click a selected image twice to move it to the end. Edit alt text for each photo, then **Copy preview command** and run it from the repository root. The picker only builds commands. Changes stay in the tab until you run a command.

For a new bundle you can also start with just `--post`, `--to grain` and `--preview`. Open the printed HTML path to choose images. For an existing gallery the preview defaults to its saved selection. Each bundle maps to one gallery.

Repeat the following `--image` and `--alt` pair for each selection in order, or omit all alt options to use front matter.

```sh
venv/bin/python scripts/syndication.py publish --to grain --preview \
  --post content/photos/2026-10-10-beacon-hill/index.md \
  --image IMG_2684.jpeg \
  --alt "Sunlight breaks through dark clouds over green fields and hedgerows below Beacon Hill."
```

Open the printed HTML file to check the photo, title, alt text, social copy and canonical link. Omit `--alt` to use the selected image’s authored alt text. Confirm you have permission to share the photo. The JPEG export keeps only the primary frame and strips embedded metadata. Review place names in the visible text.

Choose **Copy publish command** after entering all alt text, or remove `--preview` to request publication. The prompt defaults to no. After confirmation the script checks the signed-in account, repeats the plan, verifies every deployed original and creates the gallery, photos and ordered memberships in one transaction. Existing matches skip and conflicts require review.

If verification fails, retain `.preview/grain/*.pending.json` and retry the identical command. It checks the reserved records before uploading again. A confirmed delivery updates `data/syndication.json`. Commit and deploy the map for the footer link.

### Publish a photo page to Bluesky

In **Photos**, choose **Bluesky · collage** or **Bluesky · featured photo**. Describe the single attachment, copy the preview command and run it from the repository root. Open the printed HTML file to check the image, copy and link. The dashboard and preview can both copy a publish command. Publishing requires confirmation.

```sh
venv/bin/python scripts/syndication.py publish --to bluesky --preview \
  --post content/photos/2026-in-photos/index.md \
  --alt "Nova among bluebells, the white cliffs at Birling Gap and a partial solar eclipse."
```

Pages with `collage` use the deployed page’s generated `og:image` JPEG. Other pages need a bundle JPEG named by `featured`. Bluesky ignores Grain selections and rejects `--image`. Text defaults to `social`, then `summary`, then the title, with a canonical link. Existing posts are never overwritten. After an uncertain delivery, keep the pending file under `.preview/bluesky/` and retry the same command.

## Publish a single post

Run from the repository root. Choose a tracked Markdown post under `content/blog/`, `content/microblog/`, `content/shows/` or `content/talks/`. The file must match the Git index and the live website. A previously committed file works without staging it again.

```sh
venv/bin/python scripts/syndication.py publish --post content/blog/2022/paris/index.md --to standard-site --preview
venv/bin/python scripts/syndication.py publish --post content/blog/2022/paris/index.md --to standard-site
```

Use `--to sifa` or `--to bluesky` for talks. Microblogs, including reading notes, support only `--to bluesky` in this command. Blog posts and shows also support `--to standard-site`. See [Sifa talk reconciliation](sifa-talks.md). Only the selected destination is checked and written. BookHive uses the reading event workflow below.

| Decision | Result |
| --- | --- |
| Create | Publish a new copy when no record or historical ID is found. |
| Restore | Recreate a missing copy at its original record key. |
| Update | Show changed fields and replace the existing version in place after confirmation. |
| Skip | Leave matching content alone. Recover a missing map entry if the verified record is unambiguous. |

`--preview` and `--dry-run` check public records without signing in, writing or changing the map. Without those flags the command asks before a public write and rechecks the plan after confirmation. It uses the same credentials as archive restoration. It stops on conflicting IDs, ambiguous links or a changed remote revision. After an uncertain delivery, preview again before retrying.

Standard.site receives the document and a featured image when available. Missing cover files produce a warning. Bluesky uses optional plain-text `social` front matter, falling back to an article’s summary or title, or a microblog’s body. The command shows the outgoing text and canonical link. It edits existing mapped Bluesky posts in place, preserving their creation date. It refuses to replace replies or embedded posts. The older Atmosphere workflow below still offers separate correction posts.

For Sifa, only the delivery is written. Ambiguous matches require review. The command verifies the returned record before saving its link to `data/syndication.json`. Review and commit map changes separately. It leaves Markdown and the Git index untouched. Run `venv/bin/python scripts/syndication.py status` to refresh the dashboard.

## Destination defaults

| Content | Standard.site | Bluesky | BookHive |
| --- | --- | --- | --- |
| Full article | Yes | Optional teaser linking to the article | — |
| Microblog | — | Optional full text | — |
| Reading note | — | Optional full text | Optional |
| Journal-only read | — | — | Optional |

**Yes** means selected by default in the preview. A journal-only read has no post to share. **Optional** means ask with a default of no. A dash means the destination does not apply. Confirm the final selection before any public write.

## 1. Unified preview

Run these commands from the repository root. Each one is read-only.

| Purpose | Command |
| --- | --- |
| All staged changes | `python3 scripts/atmosphere.py --preview` |
| Latest commit | `python3 scripts/atmosphere.py --preview --use_commit` |
| Earlier commit | `python3 scripts/atmosphere.py --preview --revision HEAD~1` |
| One indexed article | `python3 scripts/atmosphere.py --preview --post content/blog/2026/12-16-silver-birch/index.md` |
| One reading entry | `python3 scripts/atmosphere.py --preview --event 2026-the-hunger-games` |

The default preview compares the Git index with HEAD. Stage new files first. Unstaged edits stay out of the preview. A commit preview compares the selected revision with its first parent. Combine `--revision` with `--post` or `--event` to inspect a specific item as it appeared in that commit, even if the only change was delivery metadata.

The preview groups each reading entry with its linked note and journal sources. It also shows articles and ordinary microblogs, their canonical links, destination defaults and suggested text. Skipped files include drafts, unrelated files and changes limited to delivery metadata.

Plain `--preview` runs offline. It uses an article’s summary or title for the teaser. Adding `--bluesky` requests a generated teaser from the configured language model, which receives the article text. The flag now exits after suggesting text, even without `--preview`. Neither mode signs in, publishes, edits files or stages changes.

## 2. Publish to Bluesky

Activate the project environment with `source venv/bin/activate`. For a fresh environment, install dependencies with `python3 -m pip install -r scripts/requirements.txt atproto`. Set `ATPROTO_APP_HANDLE` and `ATPROTO_APP_PASSWORD` for the publishing account.

Run `python3 scripts/atmosphere.py --use_commit` to step through the latest deployed commit when it is HEAD. Each destination is independent. Confirming one can publish it immediately, even if you later skip another. For a reading note, choose whether to share the full note on Bluesky and whether to update BookHive.

To focus on Bluesky alone, run one of these commands. Each still asks for confirmation.

```sh
python3 scripts/atmosphere.py --publish-bluesky
python3 scripts/atmosphere.py --publish-bluesky --post content/blog/2026/12-16-silver-birch/index.md
python3 scripts/atmosphere.py --publish-bluesky --event 2026-the-hunger-games
```

- **Article** — start with the summary or title. You can opt into a generated teaser, which sends the article text to the configured language model. If generation fails, edit the local suggestion.
- **Microblog or reading note** — use the full body including paragraph breaks, ratings and emoji. Inline Markdown links become clickable labels. Plain URLs remain clickable. Images are not uploaded to Bluesky.
- **Journal-only read** — skip Bluesky because there is no post.

Review the outgoing text, canonical backlink, link targets, length and account. Editing changes only the Bluesky copy. Enter `\n` for a line break in replacement text. If the post exceeds 300 graphemes or 3,000 UTF-8 bytes, edit or skip it. Atmosphere never truncates or splits it into a thread.

## 3. Delivery and retries

After a successful send, Atmosphere stages `blueskyUri` and `blueskyHash` in the original Markdown front matter alongside any Standard.site metadata. The hash identifies the source version, including when you edited the outgoing copy. Review `git diff --cached` before committing. Repeating an unchanged delivery skips it. A changed source prompts before creating a new correction post. The original remains public.

If a reply is lost, rerun the focused command from the same checkout. A local receipt under Git’s `atmosphere-pending` directory records the time and hashes. Atmosphere checks the account’s latest 100 posts for a match before attempting another send. If the outcome remains uncertain, it stops and shows the receipt path. Check the account manually before clearing a receipt. The receipt is local to that checkout.

## Acceptance checks

Use temporary repositories and simulated remote responses for automated checks.

- Exercise every row of the table, including accepting defaults and declining all destinations.
- Stage an article, ordinary microblog and reading note together. Offer each once. Exclude unstaged text and never offer the annual log as an article.
- Verify preview, cancellation and suggestion-only runs leave the index, working tree and remote accounts untouched.
- Verify Unicode, links, overlong text and the exact payload shown before confirmation.
- Simulate a timeout after a successful write, a partial failure and a later correction. Verify retries avoid duplicates and preserve successful metadata.
- Run without a GitHub remote or GitHub-specific environment variables. Verify build and deployment never trigger publication to social services.

## Reconcile Standard.site

Run `python3 scripts/syndication.py status` to refresh the dashboard without changing delivery records. It reads all pages of the public AT Protocol document collection and compares record IDs and canonical paths with the local map and production inventory.

| Standard.site filter | Meaning |
| --- | --- |
| Verified | The mapped record ID exists in the collection. The content may have changed. |
| Unrecorded | A unique public document matches the deployed path but has no map entry. |
| Missing remotely | The mapped record ID was absent from the complete collection scan. |
| Not applicable | Talk or microblog. Historical references are retained. |
| Unpublished | No map entry or matching public document was found for the deployed path. |
| Check map | References conflict or the match is ambiguous. |
| Unknown | The collection could not be checked or the source has no deployed path to compare. |

Run `python3 scripts/syndication.py reconcile` to add unambiguous matches to `data/syndication.json` and regenerate the dashboard. Review the map diff before committing. Neither command publishes, deletes remote content or removes historical references. A missing record alone does not establish why it disappeared.

## Restore missing Standard.site documents

Run from the repository root with the project virtual environment. The year comes from each blog post’s original date. Preview checks the production website and the public Standard.site collection without signing in or writing anything.

```sh
venv/bin/python scripts/syndication.py restore --year 2024 --preview
```

Only **Live** blog posts classified as **Missing remotely** with a recorded document ID belonging to this publication are eligible. A matching record key, title or URL prevents a duplicate. Posts without a previous ID use the usual Atmosphere publishing workflow.

```sh
venv/bin/python scripts/syndication.py restore --year 2024
```

Review the list and confirm once for the batch. On macOS the command uses the existing `atproto` Keychain entry for rickymoorhouse.uk when no app password is set. Otherwise configure `ATPROTO_APP_HANDLE` and `ATPROTO_APP_PASSWORD` as for Atmosphere.

The command rebuilds each document from the current verified source at its original record key. It converts supported Hugo figures, resolves relative links, and uses the live page’s gallery for photo-only posts. The resulting CID may differ from the historical one. It leaves the map, Markdown and other destinations alone.

Each write is checked against the public collection. If the batch stops, refresh the dashboard with `venv/bin/python scripts/syndication.py status` and rerun the preview. Already restored records drop out of the list.
