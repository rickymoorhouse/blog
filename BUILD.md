# Build And Publish

The project uses `mise` to pin the core local tools on macOS and Linux.

## Tools

Install `mise`, then install the project tools:

```sh
mise install
python3 -m pip install -r scripts/requirements.txt
```

The repository pins Hugo 0.173.0 with deploy, Python and `jq` in `mise.toml`.
Both site workflows use these pins. Check the installed edition with
`mise exec -- hugo version` and look for `+withdeploy`.
Pagefind remains a separate dependency (1.5.2 in CI). Set `PAGEFIND_BIN`
if the binary is unavailable on `PATH`.

## Local preview

Run `mise -E preview run preview-birch -- --build-only` to build with drafts
under `.preview/local-preview/site`. Omit `-- --build-only` to serve it.
Preview shares the production toolchain and uses separate output and caches.
The deployment target is selected by the deployment task, independently of
the mise environment.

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

Both tasks build the site, check its files and canonical URL, then use Hugo S3
deployment and purge the selected Bunny Pull Zone. Run a dry run first to review
uploads and deletions. Remove `--dry-run` to publish.

```sh
mise run deploy-preview --dry-run
mise run deploy-production --dry-run
```

| Target | Build directory | Storage zone | Pull Zone | macOS Keychain service |
| --- | --- | --- | --- | --- |
| preview | `.preview/bunny` | `rm-uk-preview` | 6649439 | `bunny-s3-preview` |
| production | `public` | `rm-uk-blog` | 3422848 | `bunny-s3` |

The script uses the zone name as the S3 access key. Supply the corresponding
storage password as `AWS_SECRET_ACCESS_KEY` and the account API key as
`BUNNY_API_KEY` (or `BUNNYCDN_APIKEY`). Use environment variables or local,
Git-ignored `.env.preview` and `.env.production` shell files. On macOS the
fallbacks are the Keychain services above and `bunny-apikey`. Dry runs only
require storage access. Keep secrets out of the tracked `.env`.

`./scripts/deploy.sh production` and `./scripts/deploy.sh preview` upload an
existing build. Add `--build` to rebuild first. Omitting the target defaults to
production for existing callers. `./scripts/publish.sh` retains its build-first
behaviour. Both dry-run spellings (`--dry-run` and `--dryRun`) work.

Hugo may delete remote-only files in the selected bucket. It skips deletion
when the count exceeds `deployment.maxDeletes`. Check for warnings even on
successful runs. The production task purges the production Pull Zone and does
not switch its origin. Until cutover, that zone may still serve `rm-uk-standard`.

See [Publishing on the Mac mini](docs/scheduled-publishing.md) for the five-minute LaunchAgent that deploys changes to main and scheduled posts, dry runs and recovery.

## Pre-commit hook

The tracked hook in `.githooks/pre-commit` runs `scripts/validate.py` (blocking) and
`scripts/check_descriptions.py`, which warns without blocking when a staged post's
front matter `description` or `summary` is over 160 characters. Enable it once per clone:

```sh
git config core.hooksPath .githooks
```
