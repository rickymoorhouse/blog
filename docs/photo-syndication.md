# Publishing photographs from the blog

**Draft for review · 20 December 2026**  
[Try the Kinderdijk prototype](photo-preview.html) · [Existing authoring guide](authoring-photographs.md) · [Publishing workflow](atmosphere-publishing.md)

## The experience

Publish a photo page once. Share a gallery on **Grain** and, independently, a selection on **Bluesky**. Both lead back to the canonical photo page. A one-photo post goes through exactly the same steps as a collection.

Kinderdijk has six photographs on the blog and five on Grain. The existing Grain selection is complete. Keep the sixth local unless explicitly selected. A Bluesky selection can be different and should have its own preview and confirmation.

The prototype uses real local photographs and illustrative selections. It keeps changes in the tab and makes no requests to publishing services. The [read-only dashboard and image tracking](atmosphere-publishing.md#photo-inventory) are implemented. Single-photo publishing is available with explicit confirmation. The interactive editor and multi-photo publishing remain proposals.

## What the archive tells us

| Current source | Design consequence |
| --- | --- |
| 49 Hugo photo bundles, 128 JPEGs | One dashboard row per bundle. Expand it to see individual photographs. |
| 35 single photographs and 14 sets, the largest with 17 files | A short social selection must never imply the whole gallery was shared. |
| 43 bundles with a featured image | Suggest it first for Bluesky. Ask for a choice when a set has no cover. |
| Two standalone Instagram link posts | Keep their original links. Show **External** and never download the linked images for republication. |
| 74 JPEGs carry GPS tags and 13 have EXIF descriptions | Strip embedded metadata on export. Offer descriptions as editable suggestions. |
| Six existing public Grain galleries, 16 photos, 16 memberships and 16 EXIF records | Reconcile before creating. Preserve gallery identity, image identity and membership as separate things. |

The initial inventory covers `content/photos/` only. An image in a travel article, show or blog post does not independently enter the publishing queue. A photo page connected to an article keeps its own URL. Preserve the current Hugo connections and onward links.

### Confirmed selective syndication

| Blog bundle | Grain gallery | Blog only |
| --- | --- | --- |
| London · 5 images | [Photos from London](https://grain.social/profile/rickymoorhouse.uk/gallery/3mwzvrc6dyz6s) · 4 images | `IMG_2658.jpeg` |
| Kinderdijk · 6 images | [Kinderdijk mills](https://grain.social/profile/rickymoorhouse.uk/gallery/3mspjbhc5hr23) · 5 images | `IMG_2269.jpeg` |

Both associations were confirmed manually. The map records individual sources in Grain order. These existing galleries have `backlinkRequired: false` so the dashboard reports the missing backlink separately. New deliveries should require a backlink. The blog footer links to each verified gallery.

### Read-only cross-posting preview

Start with a read-only plan for one live bundle and one destination. On first use, explicitly select images in outgoing order. On later runs, load the last confirmed selection for that destination. List unselected files separately. A changed or missing selected source requires review. An added photo never expands a selection automatically.

Show the exported images, alt text, outgoing copy, canonical URL and proposed operations before confirmation. For an existing gallery, distinguish a backlink-only edit from image changes. Preserve the original description, facets, metadata and memberships. Skip an unchanged delivery. Block writes on ambiguous associations or an incomplete scan.

Pilot one new single-image Grain gallery, verify its public records and save its receipt before adding multiple images or a separate Bluesky adapter. Use London and Kinderdijk as regression cases for a no-op preview.

## Dashboard and review

Add **Photos** to the content filter and a **Grain** destination filter. Keep website status, Bluesky and search independent. Standard.site and Sifa show **Not applicable**. Examples below illustrate the intended UI, including hypothetical progress.

| Photo page | Website | Grain | Bluesky |
| --- | --- | --- | --- |
| Kinderdijk · 6 photos | Live | Review · 5 possible matches | 1 of 6 selected |
| Eclipse · 2 photos | Live | Matched · 2 of 2 | Shared · 1 of 2 |
| Zaanse Schans · 17 photos | Changed | Changed · order | Shared · 4 of 17 |
| Lone Tree | External | Not applicable | Not applicable |

- **Local only** means a successful scan found no association or plausible match. **Grain only** lists unmatched remote galleries separately.
- **Review** shows differences side by side. Allow match, keep separate or defer. A human decision is required for ambiguous images, multiple candidates or missing mapped records.
- **Matched** means the approved selection and order match the remote gallery. Display both the number selected and total available. An intentional selection of five out of six can be complete.
- **Changed** identifies the difference, such as a new export, changed alt text, missing backlink or reordered images. **Partial** indicates an interrupted operation with confirmed progress. **Unknown** covers an unavailable or incomplete scan and blocks writes.
- **Not shared** is an explicit decision for a destination. A new image added later prompts review without silently expanding the last selection.

The expanded view shows a filmstrip in publication order, an uncropped preview, per-photo alt text and caption, inclusion controls, and the proposed changes for each service. Display the actual outgoing text, image sizes, link targets and any location disclosure. Offer keyboard-accessible move earlier/later controls alongside pointer interaction. Keep the static dashboard read-only. A future review editor can export a selection for the CLI to validate.

## Authoring and publication

1. Continue using `content/photos/<slug>/index.md` plus the images beside it. Accept existing `Title`, `Images` and lowercase keys. Ignore empty legacy placeholders. Use the rendered gallery’s order as the starting point. Explicit author ordering must be honoured by both Hugo and the publisher.
2. Extend the existing image list with optional author-written alt text and captions. Use the platform-neutral `social` field for outgoing copy. Keep delivery IDs, hashes and timestamps out of front matter. A title or filename alone is insufficient alt text.
3. Add photos to the Hugo publication marker and build inventory. Include ordered image identities, original file digests and authored text in the page fingerprint. Use the image URLs Hugo actually renders. Exclude generated previews and delivery receipts. Image-only changes must move the website state to **Changed**.
4. Verify the deployed inventory, HTML marker and selected public image versions before upload. Resolve exactly the local resources shown on the page. Reject missing, ambiguous, untracked or changed files. A successful local build alone cannot make a page **Live**.
5. Before sending, preview the crop-free, orientation-corrected derivatives. Strip GPS, EXIF, IPTC and XMP. Default to no location, address or photo EXIF records. Show visible place names in text and warn if an existing remote record already contains location data. Do not remove existing public metadata automatically.
6. Keep separate, ordered selections per destination. Require reviewed alt text for each outgoing image and explicit inclusion for photographs credited to someone else. For example, the Butser Hill bundle credits one photograph to Abi. Never infer permission from its presence in a bundle.

Example author input, extending the existing image list:

```yaml
social: A day among the windmills of Kinderdijk.
images:
  - src: IMG_2281.jpg
    alt: "<author-written visual description>"
    caption: "Kinderdijk, August 2026"
```

Inventory all displayed photos even with partial annotations. Keep the current originals untouched. Publishing a sanitised derivative does not remove metadata from originals already linked on the website. A separate audit of publicly served originals is advisable.

## Destination behaviour

### Grain

A [gallery](https://tangled.org/grain.social/grain/raw/main/lexicons/social/grain/gallery/gallery.json) holds title and description. A [photo](https://tangled.org/grain.social/grain/raw/main/lexicons/social/grain/photo/photo.json) holds the image blob, aspect ratio and alt text. A [gallery item](https://tangled.org/grain.social/grain/raw/main/lexicons/social/grain/gallery/item.json) connects a photo to a gallery at a position. Use a gallery even for a single photo. Verify this behaviour with a one-photo pilot before enabling batch delivery.

- Validate the current schema limits at preview time. The inspected limits are 100 bytes for the gallery title, 1,000 bytes for its description and 1,000,000 bytes per image. Three current JPEGs exceed the image limit before conversion. Reduce quality or dimensions with a visible preview. Never crop or upscale automatically.
- Include a clickable canonical backlink in the description using the supported link facet. Validate rendering in Grain during the pilot. Keep actual delivery timestamps separate from the date the photograph was taken.
- Preserve existing gallery descriptions, labels, location and unrelated memberships unless the user approves a change. Never update a shared photo’s alt text across galleries without showing all affected uses. Reordering changes membership positions, without uploading a second copy.
- Verify Grain’s current application-level gallery size and ordering rules before publishing the 17-image set. Do not silently split or truncate a gallery.

### Bluesky

Use a native [image embed](https://github.com/bluesky-social/bsky-docs/blob/main/docs/advanced-guides/posts.md) with one to four images, individual alt text and aspect ratios. Validate the current 2,000,000-byte per-image limit and the existing text and facet limits. Suggest a single featured image when available. Add the canonical photo-page link. No automatic thread, cross-post from Grain or separate Flashes write.

The current text publisher rejects embedded posts. Add a dedicated photo adapter that verifies the ordered image list, alt text, copy and backlink. Treat an existing post with a different selection or a manual edit as **Review**. Never replace an unrelated image post just because it links to the same page.

## Identity, retries and cross-links

Extend `data/syndication.json` using the existing source-path key. The following is illustrative. Private notes, credentials, raw EXIF, unpublished selections and incomplete operations stay outside public Hugo data.

```json
{
  "photos/2026-08-08-kinderdijk/index.md": {
    "destinations": {
      "grain": {
        "uri": "<gallery AT URI>",
        "url": "<verified public gallery URL>",
        "items": [
          {
            "source": "IMG_2281.jpg",
            "sourceHash": "<original digest>",
            "blobCid": "<exported image CID>",
            "photoUri": "<photo AT URI>",
            "itemUri": "<membership AT URI>",
            "position": 0
          }
        ]
      },
      "bluesky": {
        "uri": "<post AT URI>",
        "url": "<public post URL>",
        "selection": ["IMG_2281.jpg"]
      }
    }
  }
}
```

1. Read all pages of each public collection. Resolve saved URIs first. Check gallery membership, photo blob CIDs, positions and canonical backlinks. Use timestamps, title similarity and dimensions only to suggest candidates. Matching bytes identify an image, not its intended gallery. Never equate matching filenames with identity.
2. Compare a source digest and an exported blob CID separately. Reuse verified unchanged blobs. Preserve multiple memberships for one photo. A rename with identical bytes should prompt reassociation. The two Zaanse Schans files named `IMG_2128.jpg` and `IMG_2128.jpeg` must stay distinct unless confirmed.
3. Before confirmation show creates, updates, unchanged items and conflicts. Check the signed-in DID and recheck live content and remote revisions immediately before writing. Use conditional updates. No remote deletion during reconciliation or publication.
4. Reserve record keys before sending. Keep a private pending receipt and use a single repository transaction for related records where supported. After a timeout, read back those exact keys. Resume only missing operations. Verify all relationships before marking a gallery complete.
5. The Hugo photo footer uses verified map URLs for **View on Grain** and **Discuss on Bluesky**, with `u-syndication`. Open the canonical blog page from either service. Do not invent gallery URLs or link to partial uploads.

## Proposed commands and rollout

Status and Grain preview are available. The Bluesky photo example is a proposal.

```sh
venv/bin/python scripts/syndication.py status
venv/bin/python scripts/syndication.py publish --post content/photos/2026-08-08-kinderdijk/index.md --to grain --preview
venv/bin/python scripts/syndication.py publish --post content/photos/2026-08-08-kinderdijk/index.md --to bluesky --image IMG_2281.jpg --preview
```

Repeat `--image` to specify order. Omit it to use a saved selection. For new JPEGs, the preview generates orientation-corrected derivatives with metadata removed. Open the printed local HTML path to inspect the images. For one new photo follow the [confirmed upload workflow](atmosphere-publishing.md#publish-one-photo-to-grain). Never publish to a second service implicitly.

**First release** — image-aware website tracking, read-only Grain reconciliation and both manually confirmed associations are in place. Verify that an incomplete remote scan yields Unknown, changing one JPEG blocks publication, and adding a receipt leaves the website version unchanged.

**Second release** — add the selection editor, sanitised exports, alt-text checks and one confirmed single-photo delivery. Verify the visible gallery, captions, order, public backlink, absence of GPS and the dashboard read-back.

**Third release** — add Bluesky selections and multi-photo Grain delivery. Test a gallery with more than four images, a photo shared by two galleries, a reordered set, a lost response after a successful write and a retry with zero duplicate records.


## Adding a photo destination

Reuse `photo_delivery.py` for ordered filename selection, source verification and metadata-free JPEG exports. Supply the destination’s size and dimension limits. The immutable Photo object holds the exact reviewed bytes, source digest, filename and alt text.

Keep service-specific copy, record formats, credentials, duplicate detection, retry logic and read-back in a separate adapter. Grain uses a gallery and membership even for one image. A Bluesky adapter could use a single image embed and its own selection. Each adapter should return a verified receipt for its own destination only. Require a separate confirmation for every upload.
