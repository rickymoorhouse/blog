# Publishing talks to Sifa

Run from the repository root. Both commands read public records without signing in or changing the site, map or account.

```sh
venv/bin/python scripts/talks.py
venv/bin/python scripts/talks.py --json
```

The JSON report includes local paths, delivery URIs and any referenced presentation URIs. The comparison ignores drafts and follows pagination for both collections. A failed fetch stops the report. A match requires a unique normalised title and day on both sides. Capitalisation, punctuation, spacing and leading “Workshop” and “Webinar” labels are ignored. Repeated titles on other dates and close titles within seven days are review candidates. A candidate is never approval to merge or publish.

## Findings on 20 December 2026

The blog has 15 talks. The public repository contains 12 deliveries and two reusable presentations. Nine deliveries matched. Check these two before linking any records.

| Talk | Blog | Sifa |
| --- | --- | --- |
| DevOps webinar | 27 September 2022, API Development | 20 September 2022, API Deployment |
| AI testing workshop | 14 December 2022 | 15 December 2022 |

Four files have no matching delivery. Copenhagen and Brussels in 2025 have city names as titles. Supply the actual talk titles first. The April 2026 Copenhagen talk and September 2026 apidays London talk have descriptive titles. The undated TechCon 2024 delivery exists only on Sifa. Verify its date before adding a blog entry.

## Dashboard and delivery map

Run `venv/bin/python scripts/syndication.py status` and open `.preview/syndication.html`. Select Talks or use the Sifa filter. Select Sifa only to show remote deliveries without a local source. A failed lookup shows Unknown and cannot authorise a write.

- **Matched** means the title and day identify one delivery. No backlink means the public delivery lacks the blog URL.
- **Review** flags possible duplicates, date differences, conflicting IDs or missing references. Compare the records before editing the blog or Sifa.
- **Local only** indicates a new delivery candidate. Check title highlights entries where the title appears to be the location.

Run `venv/bin/python scripts/syndication.py reconcile` to save unambiguous delivery URIs and referenced presentation URIs in `data/syndication.json`. This also reconciles Standard.site. Review the map diff before committing. Neither dashboard command writes to Sifa.

## Publish one delivery

```sh
venv/bin/python scripts/syndication.py publish --post content/talks/2026-04-copenhagen.md --to sifa --preview
```

Remove `--preview` to run interactively. The command requires matching local, staged and deployed versions. It displays the proposed record, asks before a public write, verifies the account and rechecks the plan. The usual Atmosphere credentials or macOS Keychain entry apply.

A new [delivery](https://tangled.org/gui.do/sifa-lexicons/raw/main/lexicons/id/sifa/profile/presentationDelivery.json) uses the title, date, location and optional eventName. The creation timestamp is added at send time. The [links](https://tangled.org/gui.do/sifa-lexicons/raw/main/lexicons/id/sifa/defs.json) include the blog permalink and optional event URL from the link field.

For an existing match, the command adds missing links only. It preserves Sifa metadata and protects updates with the current record CID. It never edits the shared [presentation](https://tangled.org/gui.do/sifa-lexicons/raw/main/lexicons/id/sifa/profile/presentation.json). Both Hursley appearances can keep referencing [the same talk](https://sifa.id/p/rickymoorhouse.uk/talk/rethinking-ai-gateways-in-agentic-architectures-3mr55ktwkxp2q). If the links already exist, it skips the public write. A saved ID missing remotely requires review.

After verification, the command records the delivery identity under `destinations.sifa` and links to the [profile’s presentations section](https://sifa.id/p/rickymoorhouse.uk#presentations). Read-back checks the public AT Protocol record. Check the profile separately for Sifa indexing. Refresh the dashboard after publishing.
