# Atmosphere publishing plan

The blog is the source of truth. Write once locally, stage the intended content, run [Atmosphere](../scripts/atmosphere.py), review the staged metadata, then commit and push. Syndicated copies may appear before the blog deploys. Build and deployment stay independent of syndication and can run locally or in any CI environment.

## Agreed defaults for the next phase

| Content | Standard.site | Bluesky | BookHive |
| --- | --- | --- | --- |
| Full article | Yes | Optional teaser linking to the article | — |
| Microblog | No | Optional full text | — |
| Reading note | No | Optional full text | Optional |
| Journal-only read | No | No | Optional |

**Yes** means selected by default in the preview. **No** means off by default. Standard.site remains available for an exceptional microblog or reading note. A journal-only read has no post to share. **Optional** means ask with a default of no. A dash means the destination does not apply. Confirm the final selection before any public write.

**Current behaviour.** The article path publishes a Standard.site document. Its `--bluesky` flag suggests text only. The [reading workflow](authoring-books.md) already offers Standard.site and BookHive independently. Bluesky delivery and the unified preview below are planned.

## 1. Select staged content once

- Read the Git index and compare it with HEAD. Group a reading event, its catalogue entry, annual log, legacy source and optional note into one item. Classify a linked note before considering ordinary microblogs so the same text is never offered twice.
- Include all eligible articles and microblogs alongside reading entries. Ignore unrelated Markdown, drafts and metadata-only changes. Show skipped items and why. Keep explicit file and event selection for focused runs and retries.
- Derive the canonical URL from the blog route for each item. Show the source, destination names, defaults and exact outgoing content. Make `--preview` read-only without sign-in. Preserve the existing suggestion-only behaviour of `--bluesky` so an old command cannot unexpectedly send a post.

## 2. Add Bluesky as an independent destination

For an article, suggest an editable teaser and include the canonical link. For microblogs and reading notes, start with the complete post, preserving paragraphs, ratings, emoji and clickable links. Show the backlink and any changes to formatting in the preview. If the result exceeds the service limit, offer to edit the outgoing copy or skip it. Never silently truncate, split into a thread or rewrite the blog source.

For a reading note, the BookHive review is a separate choice. Declining Standard.site must leave both Bluesky and BookHive available.

```text
The Hunger Games · reading note
Publish a Standard.site document? [y/N] n
Share the full note on Bluesky? [y/N] y
Update BookHive? [y/N] y

Bluesky
  Finished reading: The Hunger Games by Suzanne Collins ★★★★★ 📚
  https://rickymoorhouse.uk/microblog/2026-12-15-hunger-games/
BookHive
  Finished · 15 Dec 2026 · ★★★★★ · keep existing review

Publish to Bluesky and BookHive? [y/N]
```

## 3. Track delivery and recover from errors

- Reuse the configured AT Protocol account. Show the signed-in handle before confirmation. Keep each destination’s URI and content fingerprint separate. Decide where to store Bluesky metadata for articles and notes before implementing the writer. Exclude generated metadata from content comparisons.
- Stage only successful delivery metadata. Preserve unrelated changes and stop before writing if a metadata target conflicts with unstaged edits. Leave commit, push and deployment to the author.
- Skip identical deliveries. Reconcile an interrupted write with remote state before retrying. If the outcome is uncertain, stop and show what to check. For a changed Bluesky post, preview the proposed correction and require an explicit choice before sending anything new.
- Report each destination as sent, unchanged, skipped or failed. Show how to retry a failed destination without repeating successful ones.

## Acceptance checks

Use temporary repositories and simulated remote responses for automated checks.

- Exercise every row of the table, including accepting defaults and declining all destinations.
- Stage an article, ordinary microblog and reading note together. Offer each once. Exclude unstaged text and never offer the annual log as an article.
- Verify preview, cancellation and suggestion-only runs leave the index, working tree and remote accounts untouched.
- Verify Unicode, links, overlong text and the exact payload shown before confirmation.
- Simulate a timeout after a successful write, a partial failure and a later correction. Verify retries avoid duplicates and preserve successful metadata.
- Run without a GitHub remote or GitHub-specific environment variables. Verify build and deployment never trigger publication to social services.
