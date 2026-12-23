# Moving the blog from FTPS to Bunny S3 with Hugo

## What changed

- The old [FTPS script](../scripts/legacy-deploy.sh) uploaded `public/` with Cyberduck, then a Python mirror compared the remote inventory, verified the manifest and deleted obsolete files.
- [Hugo deploy](../scripts/deploy.sh) now compares the build with Bunny Storage over S3, uploads changed files and handles deletions. We kept the local completeness and canonical URL checks. Hugo’s sync replaces the old remote inventory check before deletion.
- The [scheduled publisher](scheduled-publishing.md) still builds from a clean checkout, validates, stamps `publication.json`, deploys that exact build and checks the live deployment ID and due pages before advancing its checkpoint.
- CDN purging is still a separate Bunny API call. Uploading to a bucket does not change which origin a Pull Zone serves.

## Storage layout

| Purpose | Storage Zone | Build output | Base URL |
| --- | --- | --- | --- |
| Preview | `rm-uk-preview` | `.preview/bunny/` | `https://blogpreview.b-cdn.net/` |
| New production | `rm-uk-blog` | `public/` | `https://rickymoorhouse.uk/` |
| Original production and rollback | `rm-uk-standard` | `public/` | `https://rickymoorhouse.uk/` |

- Created two UK Storage Zones with S3 enabled. Tested on `rm-uk-blog` first, then rehearsed switching the preview Pull Zone to `rm-uk-preview`. That freed up `rm-uk-blog` for the production build.
- On 23 December 2026, production Pull Zone 3422848 switched from `rm-uk-standard` to `rm-uk-blog` with the Hugo 0.173.0 deployment.

## Hugo configuration

Using Hugo 0.173.0 with deploy via mise. Check `hugo version` for `+withdeploy`. The [site configuration](../config.yaml) uses Bunny’s UK endpoint, AWS SDK v2 and path-style bucket URLs.

```yaml
deployment:
  order: [".jpg$", ".gif$"]
  workers: 50
  maxDeletes: 256
  invalidateCDN: false
  targets:
  # Ignore Bunny's directory markers so they don't count against maxDeletes.
  - name: "production"
    exclude: "**/"
    url: "s3://rm-uk-blog?region=uk&endpoint=https://uk-s3.storage.bunnycdn.com&awssdk=v2&use_path_style=true&disable_https=false"
  - name: "preview"
    exclude: "**/"
    url: "s3://rm-uk-preview?region=uk&endpoint=https://uk-s3.storage.bunnycdn.com&awssdk=v2&use_path_style=true&disable_https=false"
  matchers:
    # Cache static assets for 1 year.
  - pattern: "^.+\\.(js|css|svg|ttf)$"
    cacheControl: "max-age=31536000, no-transform, public"
    gzip: false
  # First match wins. Hugo also associates .json with the JSON Feed format.
  - pattern: '^feed\.json$'
    contentType: application/feed+json
  - pattern: '^activitypub/index\.json$'
    contentType: application/activity+json
  - pattern: '^\.well-known/mcp/server-card\.json$'
    contentType: application/mcp-server-card+json
  - pattern: '^\.well-known/ai-catalog\.json$'
    contentType: application/ai-catalog+json
  - pattern: '\.json$'
    contentType: application/json
  - pattern: '^sitemap\.xml$'
    contentType: application/xml
  - pattern: "^.+\\.(html|xml)$"
    gzip: false
```

### The details that mattered

- **Directory markers.** Bunny automatically creates zero-byte keys such as `blog/2026/`. Support confirmed this is intentional. Hugo counted 1,059 markers as deletions after one upload, exceeding the limit of 256 and blocking real deletions too.
- **The fix was one line per target.** `exclude: "**/"` ignores trailing-slash keys. On preview, the same 153 uploads and 19 real deletions remained. All eight marker deletions disappeared. A separate disposable-folder test confirmed that deleting a marker preserved both direct and nested files.
- **Content types.** Hugo associated every JSON file with JSON Feed. Matchers run in order, so the specific feed, ActivityPub and discovery formats precede the general JSON rule. We re-uploaded affected objects once because metadata-only changes can leave the file checksum unchanged.
- **Target selection.** In this Hugo version, an explicit `deployment.target` in YAML overrode our CLI selection. We removed it and set `HUGO_DEPLOYMENT_TARGET` in the script. Always check the bucket printed by the dry run.

## Credentials

The zone name is the S3 access key ID. Its storage password is the S3 secret. The account API key is only needed to purge the CDN. The script reads `.env.preview` or `.env.production` if present. Both are Git-ignored. Keep secrets out of the tracked `.env`.

For a direct preview comparison on macOS, after building the preview site:

```bash
(
  export AWS_ACCESS_KEY_ID=rm-uk-preview
  export AWS_SECRET_ACCESS_KEY="$(security find-generic-password -s bunny-s3-preview -w)"
  export AWS_EC2_METADATA_DISABLED=true
  export HUGO_DEPLOYMENT_TARGET=preview
  hugo deploy --destination .preview/bunny --invalidateCDN=false --dryRun
)
```

- Production uses the `bunny-s3` Keychain entry. Both environments use `bunny-apikey` for purging.
- The initial request to `169.254.169.254` was the AWS SDK looking for EC2 credentials after it couldn’t find exported credentials. Disabling EC2 metadata stops that fallback. The storage credentials still need to reach Hugo.

## One deployment script

From [mise.toml](../mise.toml):

```toml
[tasks.deploy-preview]
description = "Build, deploy and purge blogpreview.b-cdn.net"
run = "./scripts/deploy.sh preview --build"

[tasks.deploy-production]
description = "Build, deploy and purge rickymoorhouse.uk"
run = "./scripts/deploy.sh production --build"

[tasks.scheduled-publish]
description = "Check scheduled posts and main (dry run unless --publish is supplied)"
run = "python3 scripts/scheduled_publish.py"
```

```bash
# Build and compare without writing to Bunny or purging anything
mise run deploy-preview --dry-run
mise run deploy-production --dry-run

# Compare the existing production build without regenerating it
./scripts/deploy.sh production --dry-run

# Live deployment commands, each including a Pull Zone purge
mise run deploy-preview
mise run deploy-production
```

The scheduler calls `./scripts/deploy.sh production` without `--build` so it keeps the stamped manifest. `mise run scheduled-publish` checks triggers. Adding `--publish` enables live publishing.

The upload and purge sequence, simplified from the script:

```bash
set -euo pipefail
export HUGO_DEPLOYMENT_TARGET="$target"
hugo deploy --destination "$destination" --invalidateCDN=false

printf 'AccessKey: %s\n' "$api_key" |
  curl --fail --silent --show-error --header @- \
    --header 'Content-Type: application/json' --data '{}' \
    "https://api.bunny.net/pullzone/$zone_id/purgeCache"
```

A failed upload stops the script before the purge. A dry run exits before that step. Watch for Hugo’s skipped-deletion warning even when it exits successfully.

## Migration checks and surprises

- Local preview builds included notes from the Git-ignored `content/blog/drafts/` directory that lacked draft flags. We excluded that directory with `HUGO_IGNOREFILES='(^|/)blog/drafts/'` for manual builds. All 28 draft URLs tested returned 404.
- Go Cloud’s [S3 key escaping](https://github.com/google/go-cloud/blob/v0.51.0/blob/s3blob/s3blob.go#L815-L828) turned `but-god.../index.html` into `but-god...__0x2f__index.html`. Reproduced on v0.51.0 and master. Renamed the category to **But God**, added Bunny 301 redirects for the old page, pagination and feed, then removed the old literal keys once. No corrective upload script is needed.
- Reduced browser caching from 30 days to three minutes. A CDN purge cannot clear a visitor’s browser cache.
- Preview passed all 26 desktop and mobile search tests. The staged production build had 755 sitemap URLs. The renamed category was the only sitemap difference from the old origin. All ten item IDs matched in each of the RSS and JSON feeds.

## Final dry run and cutover

We uploaded the reviewed production build directly with Hugo before switching the origin. This avoided purging the still-live old origin. With production S3 credentials exported:

```bash
HUGO_DEPLOYMENT_TARGET=production hugo deploy --destination public --invalidateCDN=false
./scripts/deploy.sh production --dry-run
# No changes required.
```

- **Same build:** zero uploads and zero deletes. **Fresh build:** two uploads and zero deletes. Only the timestamps in `search.json` and `.well-known/following.opml` changed.
- After the switch and cache purge, the live homepage, feeds, search data, sitemap and publication manifest matched the local build. The old category routes redirected correctly and a missing URL returned 404.
- Keep `rm-uk-standard` available for rollback. To roll back, restore that origin and purge the Pull Zone again.
