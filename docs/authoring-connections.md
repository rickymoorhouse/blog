# Authoring Connections

Add a `connections` list to an entry's YAML frontmatter when you want readers to find specific entries elsewhere in the journal. Silver Birch shows them in the order you write them.

Copy this into existing frontmatter and replace the references as needed.

```yaml
connections:
  - ref: /blog/2025/selborne
    note: The walk that prompted this entry.
  - ref: /photos/2026-02-12-stockholm
```

Use a root-relative Hugo content path, such as `/blog/2024/france` for `content/blog/2024/france/index.md`. Use the full path from the content root, omitting the extension and the leaf bundle's `index`. You can also use the canonical URL path of an entry. Hugo takes the title, description, and other stream details from the referenced entry. Add a short plain-text `note` when the reason for the connection would help a reader.

The heading defaults to **Connections**. Set `connections_heading` to give a particular group an editorial heading. An optional `onward` reference provides a single next step in the article navigation. Choose a different entry from those in `connections` if you want both links to appear.

```yaml
connections_heading: More from this trip
connections:
  - ref: /photos/2026-02-12-stockholm/
    note: Photographs from the same visit.
onward: /blog/2024/france/
```

Omit `connections` or use `connections: []` to leave the section out. References must resolve to another regular entry with an HTML representation in the current build. A draft target is available only in a build that includes drafts. A Silver Birch build reports unresolved, ambiguous, duplicate, or self-referential Connections with the source content path and frontmatter field. If a canonical URL conflicts with another entry's content path, use a distinct full content path or canonical URL.
