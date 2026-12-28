# Quick post

Open [Quick Post on Tailscale](https://aerie.tawny-monitor.ts.net/quick/) or
[Quick Post on the LAN](https://utils.aerie.api.me.uk/quick/). Use the Tailscale
URL for a phone shortcut. Browser drafts are per origin. Private Editorial cards
and jobs are shared. Utils also hosts Flight and Photo Gallery.

Write a plain note or select Photo, Link, Book, Place or Quote. Tap the selected type
again to return to a plain note. Photos require alt text and are resized and
re-encoded without camera metadata. Places use an optional map URL or an
OpenStreetMap search. Books use the reading journal and can be shared later
from Syndication. Save idea and Save draft keep details private in Editorial.
For Quote, paste the quotation into the main box. An optional attribution and
source link appear below the blockquote, followed by your own comment.
Saved photos stay in the private media directory on Aerie.

The composer remembers one draft in this browser's local storage. It never
saves a Bluesky preference. The post button sends the text to Aerie and clears
the draft once Aerie accepts it. That acknowledgement means queued. Reopen
the page in the same browser to check the last submission. If the connection
drops before acknowledgement, retry with the same text and sharing option.

## Publication

The user LaunchAgent `uk.rickymoorhouse.utils` serves the dashboard and the
other utilities on 127.0.0.1:18999. Caddy terminates HTTPS for both names.
Its tailnet site uses `tls { get_certificate tailscale }` and restricts clients
to Tailscale address ranges. Network access replaces the old individual login
check. The Quick Post handler checks the host and requires a matching HTTPS
origin for writes. Syndication management still requires a separate login.

After the Utils listener binds, a goroutine starts `worker.py drain` from
the shared authoring checkout. Each drain has a four-minute timeout. Utils
waits 30 seconds after completion before starting the next one.
On Aerie, `~/blog-quick/site` is a symlink to `~/blog-syndication`.
It uses the authoring virtual environment and the
blog's existing publication inventory and AT Protocol login. Keep the
checkout clean. Requests, text, sharing choices and delivery status are
stored privately in `~/blog-quick/queue`, outside the repository. Each note
gets a dated, unique filename and a Git commit. The usual blog publisher
deploys it. The worker waits for the live version and page to match.

Only an explicit opt-in creates a Bluesky record. It contains the note and
canonical link, subject to Bluesky length limits. The worker reserves a
record key before sending and checks the returned content before committing
the receipt to data/syndication.json. It never edits an existing social post.
After five errors the job stops for review. Inspect the queue file, Git
status, publication inventory and any reserved URI before retrying. Avoid
submitting a second copy.

## Three active checkouts on Aerie

| Purpose | Directory | Owner |
| --- | --- | --- |
| Personal work | `~/blog` | Manual edits and experiments |
| Authoring | `~/blog-syndication` | Quick Post, utils forms, Micropub and syndication |
| Production | `/opt/blog/checkout` | Scheduled publisher |

Set utils `blog.path` to the absolute authoring directory and omit the
book and syndication path overrides. Keep the virtual environment, generated
validation files and private syndication inventory in this checkout. During
installation, build the site before the first commit for the validation hook.
If main lacks scripts/book_form.py, install that helper as
scripts/_installed_book_form.py and exclude it locally in .git/info/exclude.

The Python worker and Utils handlers take an exclusive nonblocking flock on the authoring directory
itself for writes. Busy requests return 409. Quick Post leaves the job queued
without counting a retry. The worker waits for manual review of any pending
syndication map edits before sharing to Bluesky. Keep manual editing in the
personal checkout. Ordinary Git commands do not acquire this service lock.
The publisher follows main independently and reads no authoring drafts.

## Operations

Run `venv/bin/python tests/check_quick.py` and `venv/bin/python tests/check_desk.py`
from the blog checkout. Deploy worker.py and desk.py to ~/blog-quick. The
sibling venv and site links point to the shared authoring environment.
The Utils repository holds the embedded assets, Go handlers and Caddy site in
`handlers/quick/`. See its SPEC.md for the quick configuration. Rebuild Utils
when changing the UI. The old gateway and LaunchAgent are retired.

```sh
launchctl print "gui/$(id -u)/uk.rickymoorhouse.utils"
curl -fsS https://aerie.tawny-monitor.ts.net/quick/ -o /dev/null
```

## Dashboard

- **Save idea** and **Save draft** write only to Aerie's private editorial
  database. Sharing is always off when copying an entry back to Quick Post.
  The copy uses the working title or idea field. Notes stay private.
- **Editorial** tracks Idea, Up next, Draft, Review, Ready and Done. Source
  drafts show Markdown from the publisher checkout and advisory checks.
  Scheduled and Published filters show linked cards outside Active using
  publisher dates and the live manifest. Record renamed paths in MOVED in
  desk.py. Mark done keeps the notes under Done. Change the private stage
  there to restore a card. Editorial never edits a Hugo file.
- **Publishing** reads the publisher checkpoint, failure marker, active
  lock, dates, quick-post queue and the live publication inventory. Change
  publication dates in the source as usual. Refresh to reread those sources.
- **Syndication** reads the last saved scan on Aerie. Use the management
  link to refresh that scan or act on deliveries, then refresh the dashboard.
  The management service retains its separate login. A saved scan can
  predate a local reconciliation. Review and Unrecorded are surfaced on Home.
  Missing historical records can be filtered by destination.

Keep desk.py, tracker.md (initially docs/editorial-tracker.md) beside worker.py in the private ~/blog-quick directory.
Keep tracker.md stable after installation. The SQLite file editorial.sqlite
is authoritative for subsequent private changes and should be backed up with
SQLite's backup command. Never add these private files to the published checkout.
The default publisher source is /opt/blog/checkout. Override DESK_SITE for
a different publisher. Run `venv/bin/python tests/check_desk.py` from the blog root.
