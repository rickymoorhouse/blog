# Publishing with Atmosphere

The blog is the source of truth. Preview staged changes offline, deploy the website, then run [Atmosphere](../scripts/atmosphere.py) to choose destinations. Building or deploying the site never sends social posts.

## Publish first

1. Stage the content and run `python3 scripts/atmosphere.py --preview`.
2. Commit and push through the usual deployment workflow, or build and deploy locally with `./scripts/publish.sh`. Wait for the site to update.
3. Run `python3 scripts/syndication.py status` and open `.preview/syndication.html`. This refreshes the local dashboard using the public inventory.
4. Run `python3 scripts/atmosphere.py --use_commit` for the latest commit. For individual posts or reads use `--post PATH` or `--event ID`. With no arguments Atmosphere scans staged changes.
5. Review and commit successful delivery metadata separately. Those fields do not change the website version.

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

The build script generates `/publication.json` and adds version markers to rendered pages. A plain Hugo preview or a local build cannot establish production status. The first deployment of this build is required before syndication can resume. Version checks cover authored text and front matter, excluding delivery metadata. They do not compare linked asset bytes. The dashboard keeps previously observed identifiers in `.preview/publication-history.json`. Removing this file resets the distinction between Missing and Unpublished.

## Destination defaults

| Content | Standard.site | Bluesky | BookHive |
| --- | --- | --- | --- |
| Full article | Yes | Optional teaser linking to the article | — |
| Microblog | No | Optional full text | — |
| Reading note | No | Optional full text | Optional |
| Journal-only read | No | No | Optional |

**Yes** means selected by default in the preview. **No** means off by default. Standard.site remains available for an exceptional microblog or reading note. A journal-only read has no post to share. **Optional** means ask with a default of no. A dash means the destination does not apply. Confirm the final selection before any public write.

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

Run `python3 scripts/atmosphere.py --use_commit` to step through the latest deployed commit when it is HEAD. Each destination is independent. Confirming one can publish it immediately, even if you later skip another. For a reading note, decline Standard.site and choose whether to share the full note on Bluesky and whether to update BookHive.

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
