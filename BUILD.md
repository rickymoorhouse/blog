# Build And Publish

The project uses `mise` to pin the core local tools on macOS and Linux.

## Tools

Install `mise`, then install the project tools:

```sh
mise install
python3 -m pip install -r scripts/requirements.txt
```

The repository manages Hugo Extended, Python, and `jq`. Pagefind is currently kept as an explicit binary dependency because its release artifacts need platform-specific selection. Set `PAGEFIND_BIN` when it is not available on `PATH`.

## Build

Build, generate flight data, build the Pagefind index, and validate JSON outputs:

```sh
mise run build
```

The equivalent direct command is:

```sh
./scripts/build.sh
```

The build writes `publication.json` and a version marker on each supported page. Deploy these together. Run `python3 scripts/syndication.py status` to compare local posts with production after deployment. See [publishing with Atmosphere](docs/atmosphere-publishing.md).

Both visual themes import `themes/base` for the default layouts, output formats and shared components. 2026 supplies the default palette and masthead styles. Silver Birch supplies its own styles and overrides the layouts it customises. Each theme bundles its CSS with the shared component stylesheet.

Select Silver Birch through the build script.

```sh
./scripts/build.sh --theme silver-birch
```

See the [Silver Birch theme guide](themes/silver-birch/README.md) for preview and validation details.

For the Silver Birch overlay, run `mise run preview-birch`. See the [theme README](themes/silver-birch/README.md) for browser checks and screenshot reports.

## Blogroll

`data/blogroll.yaml` drives `/blogroll/` and `/.well-known/following.opml`. Import feed reader OPML exports (several at once is fine) with:

```sh
python3 scripts/import_opml.py --dry-run export1.opml export2.opml   # preview
python3 scripts/import_opml.py export1.opml export2.opml
```

Duplicate feeds are skipped (ignoring http/https, `www.`, trailing slashes and tracking parameters), and existing entries are never overwritten or reordered; only a missing `htmlUrl` or `description` is filled in. The innermost OPML folder becomes the category.

Check every feed and site in the blogroll for broken links, redirects, non-feeds, stale feeds and secret-looking URLs (network access, so it isn't part of the build; exits 1 on broken links):

```sh
mise run check-blogroll                                         # summary and problems
python3 scripts/check_blogroll.py --report ~/blog-feed-check.md # full Markdown report
```

## Publish

Publishing requires Bunny credentials. On macOS, the deploy script reads the existing `bunny-storage` and `bunny-apikey` Keychain entries. On Linux, provide environment variables:

```sh
export BUNNYCDN_PASSWORD='...'
export BUNNYCDN_APIKEY='...'
mise exec -- ./scripts/publish.sh
```

**Live publishing mirrors the complete build to the dedicated storage zone.** Files absent from `public/` are removed from Bunny, including manual uploads. Preview the deletion list with `mise exec -- ./scripts/publish.sh --dry-run` before publishing. The live uploader checks the build, uploads it, checks the remote inventory, removes obsolete files and purges the pull-zone cache.

See [Publishing on the Mac mini](docs/scheduled-publishing.md) for the five-minute LaunchAgent that deploys changes to main and scheduled posts, dry runs and recovery.

## Pre-commit hook

The tracked hook in `.githooks/pre-commit` runs `scripts/validate.py` (blocking) and
`scripts/check_descriptions.py`, which warns without blocking when a staged post's
front matter `description` or `summary` is over 160 characters. Enable it once per clone:

```sh
git config core.hooksPath .githooks
```
