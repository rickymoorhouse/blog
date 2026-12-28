# Publishing architecture

[Open the visual overview](publishing-architecture.html) · [Quick Post operations](quick-post.md) · [Scheduled publishing](scheduled-publishing.md) · [Delivery guide](atmosphere-publishing.md)

The blog is the canonical publication. Aerie, the Mac mini, runs private tools for writing and reviewing, a separate Hugo publisher, and the tools that share published work. A public page can exist without a corresponding social post.

## How the pieces connect

```mermaid
flowchart TD
    phone[Phone or desktop] -->|Tailscale or LAN| caddy[Caddy · HTTPS 443]
    caddy --> utils[Utils · Go · 18999]
    utils -->|Save idea or draft| desk[(Private SQLite and media)]
    utils -->|Submit note| jobs[(Private job queue)]
    utils -->|Start drain| worker[Python worker · 30 seconds]
    jobs --> worker
    worker --> author[Shared authoring checkout]
    utils -->|Forms, Micropub and receipts| author
    author -->|Commit and push| git[GitHub · blog main]
    editor[Long-form editor] -->|Push article to publishing branch| git
    git --> prod[Production checkout · 5 minute checks]
    prod --> hugo[Hugo build and validation]
    hugo --> bunny[Bunny Storage and CDN]
    bunny --> site[rickymoorhouse.uk]
    site -. Live manifest and page checks .-> worker
    site -. Public inventory .-> utils
    worker -->|Opt-in after verification| sky[Bluesky]
    utils -->|Preview and confirm| dest[Bluesky · Standard.site · Grain · Sifa · BookHive]
    sky -. Verified receipt .-> author
    dest -. Verified receipt .-> author
    site -->|Published search index and Markdown| mcp[Read-only blog MCP]
```

Solid arrows show requests or content moving between components. Dotted arrows show verification and receipt data. The diagram omits response traffic and local preview builds.

## What each screen knows

| Screen | Data it reads | How to interpret it |
| --- | --- | --- |
| Home and Quick Post | Browser draft, private queue, dashboard summaries | Acknowledgement means Aerie accepted the job. The worker reports later progress. |
| Editorial | SQLite cards, Hugo source files in the publisher checkout, live manifest | Active excludes Done and linked scheduled or published work. Mark done keeps the notes. A renamed file may need an entry in `MOVED` in [desk.py](../scripts/quick/desk.py). |
| Publishing | Scheduler checkpoint, lock, failures, source dates, queue and live manifest | A future article can already be in Git. The publisher checks again when it becomes due, even without a new commit. |
| Syndication summary | Last saved HTML inventory on Aerie, plus a separate BookHive query | The inventory timestamp and the books check can differ. Refreshing the summary rereads the saved scan. |
| Syndication management | Authenticated Utils page, local receipts and public records | Refresh inventory runs the scan. Preview a delivery before confirming it. A missing social record can be intentional. |

## Entry points and ownership

- **Private access.** Caddy serves the LAN and tailnet hostnames on port 443 and proxies both to Utils on loopback. Tailnet access depends on network reachability and Tailscale policy. Quick Post checks the host and write origin. Management under `/syndication/` also requires its own login.
- **Quick Post.** Note, link, place and single-photo posts use the durable queue. The browser remembers one working draft. A private save writes an Editorial card. A submitted photo is re-encoded and committed with the Markdown post. Sharing defaults to off.
- **Books.** The composer calls the Utils book form directly. The journal helper matches the work, records the dated read or reread, and prepares the reading note and related files for a single commit. BookHive is a separate decision in Syndication.
- **Other writing.** Galleries, flight entries and Micropub go through Utils. Long-form Markdown stays in the editor. Editorial supports review and planning. Changing a card's stage never changes Hugo front matter.
- **Public reading.** Hugo produces pages, a publication manifest, search data and Markdown. The [MCP server](../mcp/README.md) reads the public search index and individual pages. Its [deployment workflow](../.github/workflows/release-on-bunny.yml) is separate from the site publisher.

## State and repository boundaries

| Location on Aerie | Responsibility |
| --- | --- |
| `~/blog-quick/` | Installed Python helpers, private `editorial.sqlite`, `media/` and `queue/`. The `site` link points to the shared authoring checkout. |
| `~/blog` | Personal work and experiments. The automated publisher never reads this working tree. |
| `~/blog-syndication` | Shared authoring checkout for the worker and Utils. Also holds the private scan at `.preview/syndication.html`. |
| `/opt/blog/checkout` | Dedicated production checkout. The publisher keeps its state under `.preview/scheduler/`. |

The active Aerie checkouts use GitHub as origin. The Mac editing checkout tracked Gitea when inspected. Both remote main branches pointed to the same commit at inspection time. Aerie follows GitHub, so confirm a change has reached that branch when diagnosing a missing deployment. Each checkout updates on its own cadence.

The [blog repository](../scripts/quick/) holds the Python workers, Hugo content and deployment tooling. The [Utils repository](http://photos.local:3000/rickymoorhouse/utils/src/branch/main/handlers/blog) holds the composer, dashboard, worker manager, Go form handlers, shared-write coordination, receipt recovery and authenticated management UI. Updating a running binary or an installed Python helper is a separate operation from publishing blog content.

## How to diagnose a missing post

1. **Accepted but waiting.** Check the queue and authoring checkout. The worker and Utils share a nonblocking directory lock. A busy checkout leaves Quick Post queued and can return HTTP 409 to a form. Manual Git commands bypass this lock.
2. **Pushed but absent.** Check GitHub main, draft status, publication time and the publisher checkpoint. The LaunchAgent needs a logged-in user, network and Keychain access. Deployment includes building, uploading, purging and checking the live version.
3. **Live but absent from a destination.** Check whether sharing was selected. For Quick Post, the worker verifies the source version and canonical page before Bluesky delivery. It reserves a record key and stops after five errors for review. Check the existing record before retrying.
4. **Delivered but missing a receipt.** Most receipts live in `data/syndication.json`. BookHive uses `data/reading/catalogue.json` and `data/reading/events.json`. Utils saves pending sync metadata in `.git/dashboard-receipt.json`. Use **Retry Git sync** for a pending dashboard receipt. It verifies the saved change and retries Git without calling the provider.
