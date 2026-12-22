# rickymoorhouse.uk blog / website 

![Github Action status](https://github.com/rickymoorhouse/blog/actions/workflows/go.yml/badge.svg?branch=master)

Built using [hugo](http://gohugo.io)

See [Authoring photographs](docs/authoring-photographs.md) for Hugo shortcodes, VS Code snippets and closing gallery behaviour.
See [Authoring Connections](docs/authoring-connections.md) for curated relationships and onward links.

See [Adding books to the reading journal](docs/authoring-books.md) for new reads, rereads and notes.

## Deploy to Bunny

Compare a fresh build with storage using `mise run deploy-preview --dry-run`
or `mise run deploy-production --dry-run`. Omit `--dry-run` to deploy and
purge that environment. See [publishing and credentials](BUILD.md#publish).
