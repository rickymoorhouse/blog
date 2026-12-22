# Publishing main and scheduled posts on the Mac mini

The LaunchAgent checks every five minutes and at login. It uses Git, Hugo and the existing Bunny deployment script directly. No GitHub Actions or GitHub CLI access is needed. A calendar check missed during sleep can run on wake. The user must be logged in, with network and Keychain access. Allow time after the check for the build, upload and cache purge.

## What triggers a deployment?

- A new commit on `origin/main`, including changes to existing posts, templates and styles. Several pushes between checks produce a single deployment of the latest commit.
- A scheduled post becoming due, even when main has not changed. If both happen together the publisher builds once.

The first live run after installation or upgrading from the scheduled-only publisher deploys main once. Older checkpoints recorded the last observed commit, which could differ from the deployed version. An existing LaunchAgent needs no plist changes. If the previous script pulls the update, the next invocation picks up the new logic.

Site CI continues to build and validate pushes and pull requests. The Mac mini runs its own checks and does not wait for CI. The separate Bunny Scripting workflow still publishes the MCP script.

## Production deployment

The scheduler keeps its validated, stamped build and calls
`./scripts/deploy.sh production` without rebuilding. Hugo uploads to
`rm-uk-blog`, handles remote-only files with the configured deletion limit,
and the script purges Pull Zone 3422848 after success. The scheduler then
checks the live deployment ID and scheduled pages. Ensure the production
Pull Zone points at this bucket before enabling the new publisher. Avoid
concurrent writers. The old FTPS path remains in `scripts/legacy-deploy.sh`.

Review planned changes with `mise run deploy-production --dry-run` or use
`./scripts/deploy.sh production --dry-run` for a prebuilt site. The scheduler's
own dry run only checks triggers. See [storage credentials](../BUILD.md#publish).

## Schedule a post

Set a future `date`, or set `publishDate` to keep a different display date. Use an explicit offset, for example `publishDate: 2026-12-26T08:00:00Z`. The publisher runs in UTC. Commit the whole bundle to the trusted remote's `main` branch before it is due. Leave drafts marked as drafts until ready.

The scheduler checks Hugo's publication dates for blog, microblog, photos, shows, talks and reading pages. Drafts and expired pages are skipped. For scheduled checks, the live publication manifest identifies pages still missing from production.

**Each deployment publishes the whole site from main.** The checkout must be dedicated to publishing and the remote must be trusted to run code with the publisher's permissions. Use only one automatic publisher for a site. The local lock does not cover other clones or manual uploads.

## Set up once on the Mac mini

Clone your preferred remote into a separate directory with `origin` pointing at the publishing source. Run these commands from the checkout on `main`. Install mise and Pagefind and make sure they are on PATH. Store the existing Bunny credentials in the login Keychain under `bunny-s3` and `bunny-apikey`. Check that Git and Keychain work without interaction.

```sh
mise trust
mise install
mise exec -- python3 -m pip install -r scripts/requirements.txt
command -v pagefind
GIT_TERMINAL_PROMPT=0 git ls-remote --exit-code origin refs/heads/main
security find-generic-password -s bunny-s3 -w >/dev/null
security find-generic-password -s bunny-apikey -w >/dev/null
mise run scheduled-publish --dry-run
```

The dry run compares local HEAD with the last successful deployment and inspects local content, including uncommitted files. It reads production when there are candidates. It never pulls, builds, deploys or advances the checkpoint. Check the reported dates before enabling publishing.

Generate the agent from this checkout. The plist captures the checkout path, mise location and current PATH. Regenerate it if those change. Use a normal terminal session outside a temporary virtual environment.

```sh
mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs"
agent="$HOME/Library/LaunchAgents/uk.rickymoorhouse.blog-publisher.plist"
mise run scheduled-publish --plist > "$agent"
plutil -lint "$agent"
```

The next command **enables live publishing immediately**. The first run checks the previous 24 hours.

```sh
launchctl bootstrap "gui/$(id -u)" "$agent"
```

## Operate and troubleshoot

```sh
tail -n 60 "$HOME/Library/Logs/uk.rickymoorhouse.blog-publisher.log"
launchctl print "gui/$(id -u)/uk.rickymoorhouse.blog-publisher"
```

To stop the agent before changing the setup, wait for any active upload to finish, then run:

```sh
launchctl bootout "gui/$(id -u)/uk.rickymoorhouse.blog-publisher"
```

For a single live check, run `mise run scheduled-publish --publish`. This fast-forwards the checkout to origin/main. Dirty, ahead or diverged checkouts stop publication. Resolve any local changes yourself. The publisher never resets the checkout.

The checkpoint and lock live in `.preview/scheduler/`. Keep the checkpoint across restarts. Checks catch up from the last successful run and look back at least 24 hours when main changes. A failed manifest check, build, validation, upload or verification leaves the window open for the next run. An interrupted upload is retried even if the manifest was already uploaded. Each upload gets a unique deployment ID in `publication.json`. The publisher checks that ID on production before recording the deployed commit, checks the live version marker on each due page, and sends a macOS notification on successful publication or the first failure in a series.

To run the offline tests use `mise exec -- python3 tests/check_scheduled_publish.py`.
