# External articles in blog search and MCP

**Status** — Implemented. The first release covers Ricky’s own articles published on IBM Community, the source of all current external articles.

The aim is to let an assistant find an article by a phrase deep in its text, read a local snapshot and cite IBM Community. Readers of RSS and the stream should continue to see the same summary and follow the same link.

## Authoring

Keep one Hugo entry per article in its existing location under `content/blog/`. Preserve the date, tags, images, local permalink and external `link`. Keep the editorial summary in front matter. Reserve the Markdown body of a full archive for the article itself. No summary divider is needed.

Illustrative entry with a placeholder URL and abbreviated body.

```markdown
---
title: "Organising API projects"
date: 2026-11-20
layout: link
category: work
link: https://community.ibm.com/example/organising-api-projects
publication: IBM Community
contentType: article
archive: full
archivedAt: 2026-12-18
tags: [api, apiconnect]
summary: "How I organise related API definitions in a single project."
---

I keep the shared schema definitions alongside the APIs that use them.
```

Use `link` as the canonical citation URL. Infer `publication` from the hostname when omitted, mapping `community.ibm.com` to IBM Community. Default `contentType` to `article` for these entries. Keep the Hugo section as `blog`. Record the snapshot date in `archivedAt` when copying or refreshing text. Refreshes must preserve the original entry date and feed position.

| Archive mode | Searchable material | What get_post returns |
| --- | --- | --- |
| `link` | Existing metadata, including any supplied summary | Source details and link, with no archived article |
| `summary` | Metadata and editorial summary | Attributed summary and original link |
| `full` | Metadata, summary and article text | Attributed Markdown snapshot and original link |

Default existing external entries to `link` without rewriting them. All three modes retain the editorial summary in RSS and the stream. Local posts without an external link keep their existing behaviour.

**Publication boundary.** The repository, search index and generated Markdown are public. Only commit full text when redistribution is permitted. Otherwise use an original summary or a link. Never commit restricted text and rely on a template to hide it.

### Previously published local copies

For an existing local article that also appeared on IBM Community, set `archive: full` and `keepLocal: true` together. This preserves the local HTML, existing feed excerpt and local Markdown assets. Keep the original `link` where present. If the post has always linked to the local page in the stream, supply the publisher URL in `sourceUrl` instead. The publication and article type are inferred. Leave the optional snapshot date unset when unknown.

### IBM Community articles awaiting text

Keep the current date and link. Add the reviewed Markdown body and `archive: full` together, then check the generated Markdown and RSS entry. These four entries use the external summary presentation and do not need `keepLocal`.

- [ ] [How to structure your API Projects](../content/blog/2026/11-24-studio-projects/index.md) · [IBM original](https://community.ibm.com/community/user/blogs/ricky-moorhouse1/2026/11/20/how-to-structure-your-api-projects) · Add a summary.
- [ ] [Keeping Nano Gateway secrets in your vault with External Secrets Operator](../content/blog/2026/11-18-eso.md) · [IBM original](https://community.ibm.com/community/user/blogs/ricky-moorhouse1/2026/11/17/nano-gateway-with-external-secrets-operator) · Keep the existing summary.
- [ ] [API Connect toolkit with GitHub Actions - re-usable step](../content/blog/2021/reusable-github-actions.md) · [IBM original](https://community.ibm.com/community/user/integration/blogs/ricky-moorhouse1/2021/03/31/whats-new-use-the-api-connect-toolkit-with-github) · Add a summary.
- [ ] [Custom e-mail notifications for your provider organisation](../content/blog/2021/email-notifications.md) · [IBM original](https://community.ibm.com/community/user/integration/blogs/ricky-moorhouse1/2021/07/05/custom-notifications) · Add a summary.

## Hugo outputs

- **RSS** — [The feed template](../layouts/_partials/feeds/rss.xml) uses the external link, local permalink as GUID and Hugo’s summary as the description. Preserve all three and the publication date so an archive update does not create a new feed item.
- **Stream and listings** — Keep the [existing external entry presentation](../themes/silver-birch/layouts/_partials/post-list-item.html), including the IBM Community label, summary and outbound link. Keep article text out of local HTML, social previews and the website’s own search results.
- **Empty summaries** — [One existing entry](../content/blog/2026/11-24-studio-projects/index.md) has a blank summary. Require a reviewed, non-empty summary before adding a full body. Guard against automatic excerpts from the body in RSS and previews. Leave unmigrated entries alone.
- **MCP search** — [The index template](../layouts/home.search.json) currently uses the local permalink, Markdown URL and plain body. Preserve `url` and `md` for local retrieval. Add `sourceUrl`, `publication`, `contentType`, `archive` and optional `archivedAt` for external entries. Use the explicit summary for the description and include body text only in full mode. Emit one record per article.
- **Markdown** — Ensure each external entry has a working local `index.md` even when the HTML links out. Include author, publication, original URL, coverage and snapshot date where available. Resolve relative links against the original article. Label summaries clearly.

Validate archive modes during the build. Reject unknown modes and full entries missing a body, summary or valid HTTPS source. Never infer permission to publish from the presence of a body.

## MCP behaviour

Extend the [existing server](../mcp/main.ts) without introducing a new service or tool.

1. Include external entries by default in `search_posts` and `list_recent`. Add an optional case-insensitive exact `publication` filter that combines with existing filters before applying result limits. Keep chronological ordering for recent posts.
2. Return the source and archive metadata alongside the local URL. Tell clients to pass the local URL to `get_post` and cite `sourceUrl` when present. Fall back to the local URL for original site content.
3. Keep the existing host checks in `get_post`. Read only the locally published Markdown. Never fetch a caller-supplied external URL or contact IBM Community during an MCP request.
4. Keep older indexes and clients working when the new fields are absent. Update tool descriptions, examples and published tool schemas alongside the implementation.

## Rollout and acceptance checks

1. **Inventory.** Check standalone files and page bundles, including [a populated summary](../content/blog/2026/12-18-pqc.md) and the blank example above. Capture current feed items, stream cards, index size, index load time and edge memory use where measurable.
2. **Hugo.** Build fixtures for all three modes, an unmodified external entry and a local post. Put a unique phrase in a full body. Verify it appears in MCP search and Markdown only. Compare RSS descriptions, links, GUIDs, dates and stream cards before and after. Test missing summaries and invalid modes.
3. **MCP.** Search for the unique phrase, retrieve the local result and verify the IBM citation. Test publication filtering with section, tag and limit where supported. Confirm that a direct external URL is rejected and older local posts still work.
4. **Pilot.** Manually migrate a few eligible IBM Community articles. Ask Muse to find a passage, quote it and link to the original. Verify summary-only results are identified correctly. Compare index size and loading costs with the baseline before expanding.
5. **Automation.** Once the pilot passes, build an optional importer for reviewed IBM Community URLs. Extract article text without navigation or comments, preserve code and links, and generate a diff for review. Match existing entries by source URL, preserve hand-written summaries and avoid duplicate posts. Re-run on an unchanged source to verify a clean diff.

To withdraw a snapshot, remove the body, switch to summary or link mode, rebuild the site and verify the refreshed index and Markdown. Published copies and Git history may persist.
