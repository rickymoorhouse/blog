# Reading journal reconciliation

Audit baseline [7dc3aac](https://github.com/rickymoorhouse/blog/commit/7dc3aac21ac42f176d8fd102dc3295e002a0f951). The sources are the 13 annual Markdown logs (2014–2026, 355 list items including collection headings and nested items), `data/books.json` (340 catalogue rows and 399 year values including repetitions), `data/reading/2023.yaml` (11 rows), and 12 microblog posts. The microblog scan covered reading phrases, book emoji and star glyphs, with a second pass for prose mentions and reading tags. Each selected post describes a finished book. No current-reading claim was found. The post timestamp records when the note was published.

The [catalogue](../data/reading/catalogue.json) has 338 work records. The [history](../data/reading/events.json) has 363 book/year records. Both files carry source pointers. A pointer such as `2026.md:24` means the original annual file and one-based line. `books.json#338/yearRead/1` means row 338 of the original books array and its first year value, both one-based. `2023.yaml#11` points to the 11th structured row, Intruders. Microblog pointers use repository paths, and the history stores their published permalinks and original timestamp strings.

Source files remain intact. Canonical display titles use title case, with source spelling and styling retained in the original files. Clear title variants are reconciled at work level. Longer source author credits are retained where other sources omit coauthors. Reported ISBNs are bibliographic leads only. A valid checksum cannot establish an edition, and the journal uses no cover images. Collection headings and members both remain represented. The Sam Reilly Collection and the duplicate Last Airship line share the 2016 work record for The Last Airship, with both original positions in its evidence. Alexander Hamilton retains the explicitly unfinished status. Blank bullets are formatting, with no reading claim.

Each work has one reading record per year. Repeated source rows and repeated values are individually traceable on that record. Each recorded year after the first is treated as a reread. Year claims from the legacy JSON are valid even where an annual Markdown list omits them. Catalogue rows without a year supply no event on their own. All works identified in the sources are represented in the canonical catalogue, including the five absent from the legacy JSON.

The original Sixth Factor claims now point to The Sixth Faction. The 2026 history record retains the dated post and both sets of source pointers. The previous archive fragment still resolves to the merged entry. Both reported ISBNs remain leads for edition review.

### Questions still open

- Which editions were read where the sources disagree or a collection and a volume share an ISBN? Cover enrichment can follow once an edition and reuse rights are documented.
- The asterisk after Wayne Stinnett in the Elusive Charity entry has no meaning and remains in the source transcription.

### The Armchair Detective

The 2014 Markdown log specifies Ian Shimwell’s *The Armchair Detective: ‘The Pilot’*. Lulu’s listing in Apple Books shows the same main title with *‘The Pilot’* as the subtitle and dates the 30-page ebook to 25 March 2014. The setup has local reporter Trench meeting Old Tom, who helps investigate a secret at the Mayflower Court Flats from his armchair. The short JSON title could refer to this work. Its recorded ISBN, `9781912184704`, fails the checksum and does not identify a format or edition. The reader recognised the pilot and recalled reading it on Kindle. The two 2014 records now share the pilot’s catalogue and event IDs, and the old archive fragment still resolves. Kindle is recorded at the event level. The exact Kindle ASIN remains unknown. [Apple Books listing and sample](https://books.apple.com/gb/book/the-armchair-detective/id849082063).

### Edition lookup and review

The [edition review list](reading-edition-review.md) brings together the candidate ISBNs, Kindle identifiers and remaining lookups.

The work and edition audit found 123 checksum failures. The original values remain source evidence. Reader-confirmed corrections are stored as `isbn13` on the canonical work, alongside the original `reportedISBNs`. Search by title and author and compare format, publisher and publication date with the reading record. Preserve the reported ISBN as source evidence. Add a publisher-backed ISBN as an edition candidate and use it as the edition read only when there is evidence from the reader’s copy, library or purchase history. The publication date can rule out an edition released after the reading year.

Initial publisher lookup results are below. Career of Evil is also listed as an ebook in Goodreads and has no ISBN in the export.

| Work | Publisher-listed candidate |
| --- | --- |
| A Murder of Crows | Embla ebook, `9781471412424` ([Bonnier Books](https://www.bonnierbooks.co.uk/books/embla-books/a-murder-of-crows/)) |
| A Cast of Falcons | Embla ebook, `9781471412875` ([Bonnier Books](https://www.bonnierbooks.co.uk/books/embla-books/a-cast-of-falcons/)) |
| A Generation of Vipers | Embla ebook, `9781471414312` ([Bonnier Books](https://www.bonnierbooks.co.uk/books/embla-books/a-generation-of-vipers/)) |
| Career of Evil | UK paperback, `9780751563597`, published after the 2016 read and excluded for that event ([Hachette UK](https://www.hachette.co.uk/titles/robert-galbraith/career-of-evil/9780751563597/)) |
| Lethal White | UK ebook, `9780751572841` ([Hachette UK](https://www.hachette.co.uk/titles/robert-galbraith/lethal-white/9780751572841/)), or UK paperback, `9780751572872` ([Hachette UK](https://www.hachette.co.uk/titles/robert-galbraith/lethal-white/9780751572872/)) |

Send edition evidence as **title · reading year · ISBN, exact edition link or photo of the barcode or copyright page**. A Kindle ASIN, Kobo or Apple Books listing, or library record with edition details is useful when there is no accessible ISBN. If only the format or platform is remembered, record that and leave the exact edition open. One reading year per line helps when rereads used different editions.

### Goodreads edition evidence

The Goodreads export matched 187 read-shelf rows to 186 works already in the journal, using title and author and checking clear spelling variants. The [edition leads](../data/reading/goodreads-edition-leads.json) retain public Goodreads book IDs, bindings, publication years and checksum-valid ISBNs for 80 works with failed legacy ISBNs. Of these, 44 works have a valid ISBN lead and 42 have at least one dated ISBN lead compatible with a recorded read. The Goodreads editions for The Invisible Library and The Secret Chapter with an ISBN were published after the corresponding archive entries. Around the World in Eighty Days has both a compatible paperback and a Kindle edition published after the recorded read. Use the ISBN leads as candidates only.

The export contains neither a row for the Armchair Detective pilot nor an identifier for its Kindle edition. Its confirmation comes from the reader. The export, private fields, additional reads and shelf lists were kept outside the repository. Reading years and ratings continue to come from the existing journal sources.

### Maintenance

Use explicit stable IDs for new works and event records. Keep IDs when display titles or credits change. Use one event record per work per year and add repeated source evidence to that record. The journal derives the reread label from earlier recorded years. Store the post's published path and timestamp, plus the stated rating if present. The reading pages derive excerpts from the source post and display them as plain text. The post permalink remains in the event data for provenance. Leave the legacy Markdown route data in place for published Markdown and RSS compatibility. When using `scripts/add_book.py` to update the older sources, also record the catalogue/event changes and provenance in the same commit. Avoid reordering legacy source arrays or shifting cited lines while these pointers are in use.

## Accepted JSON year claims previously held for review

- `blue-fall` — 2022: books.json#149/yearRead/1
- `graceless-a-tropical-authors-novella` — 2023: books.json#206/yearRead/1
- `jet` — 2016: books.json#123/yearRead/1, books.json#123/yearRead/2
- `kings-of-the-yukon-an-alaskan-river-journey` — 2015: books.json#44/yearRead/1
- `ruthless-charity` — 2019: books.json#210/yearRead/1
- `the-amber-spyglass` — 2015: books.json#161/yearRead/1
- `the-armchair-detective-the-pilot` — 2014: books.json#265/yearRead/1, books.json#265/yearRead/2
- `the-cove` — 2015: books.json#180/yearRead/1
- `timeless-a-tropical-authors-novella` — 2023: books.json#207/yearRead/1

## Work identity and editions

- `a-cast-of-falcons` — Reader confirmed ISBN `9781471412875`. The original invalid ISBN `9781913333247` remains in the source evidence.
- `a-clean-kill` — Reader confirmed ISBN `9781662509254`. The original invalid ISBN `9781957899035` remains in the source evidence.
- `a-generation-of-vipers` — Reader confirmed ISBN `9781471414312`. The original invalid ISBN `9781913333278` remains in the source evidence.
- `a-hired-kill` — Reported ISBN 9781957899042 fails ISBN-13 validation.
- `a-killer-s-game` — Reported ISBN 9781641971198 fails ISBN-13 validation.
- `a-mischief-of-rats` — Reported ISBN 9781913333209 fails ISBN-13 validation.
- `a-murder-of-crows` — Reported ISBN 9781913333216 fails ISBN-13 validation.
- `a-thyme-to-die` — Reported ISBN 9781944747003 fails ISBN-13 validation.
- `august-origins` — Reported ISBN 9781947756017 fails ISBN-13 validation.
- `black-nowhere` — Reported ISBN 9781642100214 fails ISBN-13 validation.
- `career-of-evil` — Reported ISBN 9780316207101 fails ISBN-13 validation.
- `chamber-of-ghosts` — Reported ISBN 9780998867957 fails ISBN-13 validation.
- `coming-dawn` — Reported ISBN 9781974497121 fails ISBN-13 validation.
- `dam-keeper` — Reported ISBN 9781913333223 fails ISBN-13 validation.
- `dark-tomorrow` — Reported ISBN 9781642100221 fails ISBN-13 validation.
- `dead-man-s-grave` — Reported ISBN 9780008254701 fails ISBN-13 validation.
- `death-by-a-honeybee` — Reported ISBN 9780983843427 fails ISBN-13 validation.
- `deep-blue` — Reported ISBN 9781641972300 fails ISBN-13 validation.
- `deep-sleep` — Reported ISBN 9781974497114 fails ISBN-13 validation.
- `dying-declaration` — Reported ISBN 9781401685455 fails ISBN-13 validation.
- `enemies-of-my-country` — Reported ISBN 9798986632305 fails ISBN-13 validation.
- `everyone-on-this-train-is-a-suspect` — Post link contains 9781405954808. JSON records 9780143779940. Keep the linked edition as source evidence only.
- `exiles` — Reported ISBN 9781944120058 fails ISBN-13 validation.
- `fallen-series, fallen-out` — ISBN 9781517338039 is shared by multiple work or collection records.
- `fatal-exchange` — Reported ISBN 9781502939298 fails ISBN-13 validation.
- `five-minutes-late` — Reported ISBN 9781682305574 fails ISBN-13 validation.
- `friends-of-the-devil` — Reported ISBN 9781641971433 fails ISBN-13 validation.
- `graceless-a-tropical-authors-novella` — Reported ISBN 9781519299186 fails ISBN-13 validation.
- `habitat-zero` — Reported ISBN 9781641970023 fails ISBN-13 validation.
- `hazardous-duty` — Reported ISBN 9781625261047 fails ISBN-13 validation.
- `heat-wave` — Reported ISBN 9781451682476 fails ISBN-13 validation.
- `how-stella-saved-the-farm-a-tale-about-making-innovation-happen` — Reported ISBN 9780133123899 fails ISBN-13 validation.
- `inked` — Reported ISBN 9781957899004 fails ISBN-13 validation.
- `insatiable` — Reported ISBN 9780983806217 fails ISBN-13 validation.
- `interference` — Reported ISBN 9780751551850 fails ISBN-13 validation.
- `intrusion` — Reported ISBN 9781642100245 fails ISBN-13 validation.
- `jet` — The reader confirmed the 2016 standalone Kindle read and the later reread in the three-book Kindle bundle recorded in 2017. The separately logged Ops Files prequel remains its own work.
- `jet` — Reported ISBN 9781500176109 fails ISBN-13 validation.
- `jinxed` — Reported ISBN 9781957899011 fails ISBN-13 validation.
- `lake-of-spirits` — Reported ISBN 9780998867933 fails ISBN-13 validation.
- `lethal-white` — Reported ISBN 9780316449135 fails ISBN-13 validation.
- `linked` — Reported ISBN 9781957899028 fails ISBN-13 validation.
- `list-of-secrets` — Reported ISBN 9781732275714 fails ISBN-13 validation.
- `mark-for-blood` — Reported ISBN 9781944131474 fails ISBN-13 validation.
- `maze-of-spies` — Reported ISBN 9798988686176 fails ISBN-13 validation.
- `murder-in-the-caribbean` — Reported ISBN 9780008191663 fails ISBN-13 validation.
- `on-the-attack` — Reported ISBN 9781912634116 fails ISBN-13 validation.
- `on-the-defensive` — Reported ISBN 9781912634109 fails ISBN-13 validation.
- `on-the-edge` — Reported ISBN 9781912634130 fails ISBN-13 validation.
- `on-the-hunt` — Reported ISBN 9781912634154 fails ISBN-13 validation.
- `on-the-money` — Reported ISBN 9781912634123 fails ISBN-13 validation.
- `on-the-outside` — Reported ISBN 9781912634161 fails ISBN-13 validation.
- `on-the-rocks` — Reported ISBN 9781912634093 fails ISBN-13 validation.
- `on-the-run` — Reported ISBN 9781912634086 fails ISBN-13 validation.
- `on-the-wing` — Reported ISBN 9781912634147 fails ISBN-13 validation.
- `perfect-record` — Reported ISBN 9781912634178 fails ISBN-13 validation.
- `priceless` — Reported ISBN 9781947018163 fails ISBN-13 validation.
- `ready-player-one` — Post link contains 9781446493830. JSON ISBN is blank. The link does not establish the edition read.
- `reykjavik` — The dated review and one annual line give both authors. The Kobo link and JSON ISBN do not establish the same edition.
- `roads-of-madness` — Reported ISBN 9780998867940 fails ISBN-13 validation.
- `shadow-game` — Reported ISBN 9798988686107 fails ISBN-13 validation.
- `sinister-roots` — Reported ISBN 9780998867988 fails ISBN-13 validation.
- `skystorm` — Reported ISBN 9781530919469 fails ISBN-13 validation.
- `smoke-and-summons` — Reported ISBN 9781944144313 fails ISBN-13 validation.
- `spartan-gold` — Reported ISBN 9780451417982 fails ISBN-13 validation.
- `steady-she-goes` — Reported ISBN 9781641971457 fails ISBN-13 validation.
- `summer-crush` — Reported ISBN 9781946506140 fails ISBN-13 validation.
- `surveillance` — Reported ISBN 9781642100252 fails ISBN-13 validation.
- `tapas-carrot-cake-and-a-corpse` — Reported ISBN 9781530534495 fails ISBN-13 validation.
- `the-adversary` — Reported ISBN 9781642100238 fails ISBN-13 validation.
- `the-amazon-code` — Reported ISBN 9781944131450 fails ISBN-13 validation.
- `the-apollo-muders` — Reported ISBN 9780316552602 fails ISBN-13 validation.
- `the-armchair-detective-the-pilot` — Reported ISBN 9781912184704 fails ISBN-13 validation.
- `the-burning-page` — Reported ISBN 9781447242725 fails ISBN-13 validation.
- `the-burning-throne` — Reported ISBN 9789356291851 fails ISBN-13 validation.
- `the-chase` — Competing catalogue ISBNs: 9780425197730, 9780425224427.
- `the-chase` — Reported ISBN 9780425197730 fails ISBN-13 validation.
- `the-cosega-sequence, cosega-search` — ISBN 9781935070078 is shared by multiple work or collection records.
- `the-courbet-connection` — Reported ISBN 9781492310227 fails ISBN-13 validation.
- `the-cove` — Reported ISBN 9781785075471 fails ISBN-13 validation.
- `the-cuckoo-s-calling` — Reported ISBN 9780316206845 fails ISBN-13 validation.
- `the-dark-archive` — Reported ISBN 9781447242886 fails ISBN-13 validation.
- `the-eagle-tree` — Reported ISBN 9780998627118 fails ISBN-13 validation.
- `the-elias-network` — Reported ISBN 9781639362482 fails ISBN-13 validation.
- `the-falcon` — Reported ISBN 9781641971181 fails ISBN-13 validation.
- `the-flinck-connection` — Reported ISBN 9781492329274 fails ISBN-13 validation.
- `the-holly-lin-series` — Reported ISBN 9781940233324 fails ISBN-13 validation.
- `the-invisible-library` — Reported ISBN 9781447242640 fails ISBN-13 validation.
- `the-island-murder` — Reported ISBN 9781910914230 fails ISBN-13 validation.
- `the-lady-who-sang-high` — Reported ISBN 9781943522044 fails ISBN-13 validation.
- `the-law-of-the-heart` — Reported ISBN 9780755347455 fails ISBN-13 validation.
- `the-leger-connection` — Reported ISBN 9781492329311 fails ISBN-13 validation.
- `the-lost-plot` — Reported ISBN 9781447242763 fails ISBN-13 validation.
- `the-love-code` — Reported ISBN 9781647421232 fails ISBN-13 validation.
- `the-mahogany-ship` — Reported ISBN 9781519739805 fails ISBN-13 validation.
- `the-masked-city` — Reported ISBN 9781447242688 fails ISBN-13 validation.
- `the-mayan-secrets` — Reported ISBN 9780451418002 fails ISBN-13 validation.
- `the-mortal-word` — Reported ISBN 9781447242800 fails ISBN-13 validation.
- `the-mountain` — Reported ISBN 9781530919452 fails ISBN-13 validation.
- `the-mystery-of-the-clockwork-sparrow` — Reported ISBN 9780399167048 fails ISBN-13 validation.
- `the-paradise-key` — Reported ISBN 9781944131467 fails ISBN-13 validation.
- `the-phantom-of-new-york-volume-i-peter-and-the-crown` — Reported ISBN 9781943634068 fails ISBN-13 validation.
- `the-phantom-of-new-york-volume-ii-the-sword-and-the-circus` — Reported ISBN 9781943634075 fails ISBN-13 validation.
- `the-pucelle-connection` — Reported ISBN 9781492336982 fails ISBN-13 validation.
- `the-quantum-curators-and-the-enemy-within` — Reported ISBN 9781912374340 fails ISBN-13 validation.
- `the-quantum-curators-and-the-faberge-egg` — Reported ISBN 9781912374333 fails ISBN-13 validation.
- `the-quantum-curators-and-the-missing-codex` — Reported ISBN 9781912374357 fails ISBN-13 validation.
- `the-raid` — Reported ISBN 9781530919445 fails ISBN-13 validation.
- `the-rescue` — Reported ISBN 9781530919438 fails ISBN-13 validation.
- `the-sam-reilly-collection, the-last-airship` — ISBN 9781517360917 is shared by multiple work or collection records.
- `the-secret-chapter` — Reported ISBN 9781447242848 fails ISBN-13 validation.
- `the-shape-of-water` — Reported ISBN 9780141032671 fails ISBN-13 validation.
- `the-silkworm` — Reported ISBN 9780316206937 fails ISBN-13 validation.
- `the-sixth-faction` — The merged records report ISBNs 9780008790431 and 9780008848859. The edition read remains unverified.
- `the-snack-thief` — Reported ISBN 9780141032688 fails ISBN-13 validation.
- `the-three-musketeers` — Reported ISBN 9780141192459 fails ISBN-13 validation.
- `the-tombs` — Reported ISBN 9780451417999 fails ISBN-13 validation.
- `the-voice-of-the-violin` — Reported ISBN 9780141032695 fails ISBN-13 validation.
- `thunder-point` — Reported ISBN 9780515119987 fails ISBN-13 validation.
- `tide-of-tricks` — Reported ISBN 9798988686190 fails ISBN-13 validation.
- `torch-scene` — Reported ISBN 9781943522037 fails ISBN-13 validation.
- `trial-by-fire` — Reported ISBN 9798988686206 fails ISBN-13 validation.
- `triple-trouble` — Reported ISBN 9781502853143 fails ISBN-13 validation.
- `troubled-blood` — Reported ISBN 9780316428963 fails ISBN-13 validation.
- `truth-or-dare` — Reported ISBN 9798988686213 fails ISBN-13 validation.
- `uncle-and-ants` — Reported ISBN 9781732716402 fails ISBN-13 validation.
- `unicorn-rescue` — Reported ISBN 9780998867971 fails ISBN-13 validation.
- `valley-of-monsters` — Reported ISBN 9780998867964 fails ISBN-13 validation.
- `way-of-the-sword` — Reported ISBN 9781593077821 fails ISBN-13 validation.
- `wayward-sons` — Reported ISBN 9781649340267 fails ISBN-13 validation.
- `what-happens-in-vegas` — Reported ISBN 9781540646890 fails ISBN-13 validation.
- `without-a-trace` — Reported ISBN 9798988686220 fails ISBN-13 validation.

## Repeated claims within a year

- `a-killer-s-game` — 2023: 2023.md:14, 2023.yaml#9, books.json#223/yearRead/1, books.json#223/yearRead/2
- `a-mischief-of-rats` — 2023: 2023.md:12, 2023.yaml#7, books.json#221/yearRead/1, books.json#221/yearRead/2
- `a-thyme-to-die` — 2017: 2017.md:23, books.json#280/yearRead/1, books.json#280/yearRead/2
- `around-the-world-in-eighty-days` — 2022: 2022.md:9, books.json#34/yearRead/1, books.json#34/yearRead/2
- `call-me-by-your-name` — 2024: 2024.md:12, books.json#1/yearRead/1, books.json#1/yearRead/2
- `conclave` — 2024: 2024.md:31, books.json#9/yearRead/1, books.json#9/yearRead/2
- `damascus-station` — 2024: 2024.md:30, books.json#10/yearRead/1, books.json#10/yearRead/2
- `doing-time` — 2020: 2020.md:19, books.json#167/yearRead/1, books.json#167/yearRead/2
- `double-agent` — 2021: 2021.md:15, books.json#85/yearRead/1, books.json#85/yearRead/2
- `dune` — 2025: 2025.md:20, books.json#2/yearRead/1, books.json#2/yearRead/2
- `dying-declaration` — 2016: 2016.md:24, books.json#270/yearRead/1, books.json#270/yearRead/2
- `enemies-of-my-country` — 2024: 2024.md:19, books.json#58/yearRead/1, books.json#58/yearRead/2
- `fallen-series` — 2017: 2017.md:10, books.json#208/yearRead/1, books.json#208/yearRead/2
- `fatal-intrusion` — 2024: 2024.md:20, 2024.md:24, books.json#73/yearRead/1, books.json#73/yearRead/2, books.json#73/yearRead/3
- `five-minutes-late` — 2015: 2015.md:22, books.json#266/yearRead/1, books.json#266/yearRead/2
- `hazardous-duty` — 2015: 2015.md:29, books.json#267/yearRead/1, books.json#267/yearRead/2
- `his-dark-materials-the-complete-trilogy` — 2020: 2020.md:9, books.json#5/yearRead/1, books.json#5/yearRead/2
- `interference` — 2020: 2020.md:20, books.json#166/yearRead/1, books.json#166/yearRead/2
- `interference` — 2021: 2021.md:12, books.json#166/yearRead/3, books.json#166/yearRead/4
- `jet` — 2016: books.json#123/yearRead/1, books.json#123/yearRead/2
- `jet` — 2017: 2017.md:7, books.json#123/yearRead/3, books.json#123/yearRead/4, books.json#123/yearRead/5, books.json#123/yearRead/6
- `list-of-secrets` — 2021: 2021.md:11, books.json#173/yearRead/1, books.json#173/yearRead/2
- `moscow-x` — 2025: 2025.md:6, books.json#12/yearRead/1, books.json#12/yearRead/2
- `mr-penumbra-s-24-hour-bookstore` — 2015: 2015.md:35, books.json#39/yearRead/1, books.json#39/yearRead/2
- `murder-in-paradise` — 2016: 2016.md:40, books.json#284/yearRead/1, books.json#284/yearRead/2
- `murder-on-lake-garda` — 2025: 2025.md:25, books.json#63/yearRead/1, books.json#63/yearRead/2
- `reykjavik` — 2026: 2026.md:23, 2026.md:26, books.json#335/yearRead/1, content/microblog/2026-10-15-reykjavik.md
- `secret-service` — 2020: 2020.md:18, books.json#86/yearRead/1, books.json#86/yearRead/2
- `the-apollo-muders` — 2021: 2021.md:36, books.json#257/yearRead/1, books.json#257/yearRead/2
- `the-armchair-detective-the-pilot` — 2014: books.json#265/yearRead/1, books.json#265/yearRead/2
- `the-chase` — 2016: 2016.md:9, books.json#42/yearRead/1, books.json#124/yearRead/1
- `the-eagle-tree` — 2016: 2016.md:12, books.json#178/yearRead/1, books.json#178/yearRead/2, books.json#179/yearRead/1, books.json#179/yearRead/2
- `the-elias-network` — 2024: 2024.md:28, books.json#57/yearRead/1, books.json#57/yearRead/2
- `the-family-experiment` — 2025: 2025.md:27, books.json#61/yearRead/1, books.json#61/yearRead/2, books.json#172/yearRead/1, books.json#172/yearRead/2
- `the-future-we-choose` — 2020: 2020.md:16, books.json#36/yearRead/1, books.json#36/yearRead/2
- `the-geronimo-breach` — 2016: 2016.md:14, books.json#120/yearRead/1, books.json#120/yearRead/2
- `the-holly-lin-series` — 2021: 2021.md:7, books.json#276/yearRead/1, books.json#276/yearRead/2
- `the-killer-collective` — 2019: 2019.md:5, books.json#53/yearRead/1, books.json#53/yearRead/2
- `the-last-airship` — 2016: 2016.md:21, 2016.md:33, books.json#143/yearRead/1
- `the-law-of-the-heart` — 2021: 2021.md:25, books.json#279/yearRead/1, books.json#279/yearRead/2
- `the-lost-bookshop` — 2024: 2024.md:27, books.json#6/yearRead/1, books.json#6/yearRead/2
- `the-love-code` — 2024: 2024.md:10, books.json#60/yearRead/1, books.json#165/yearRead/1
- `the-marlow-murder-club` — 2021: 2021.md:10, books.json#64/yearRead/1, books.json#64/yearRead/2, books.json#174/yearRead/1, books.json#174/yearRead/2
- `the-midnight-library` — 2024: 2024.md:18, 2024.md:25, books.json#3/yearRead/1, books.json#3/yearRead/2, books.json#3/yearRead/3, books.json#3/yearRead/4
- `the-murder-game` — 2025: 2025.md:23, books.json#62/yearRead/1, books.json#62/yearRead/2
- `the-mysterious-affair-at-styles` — 2018: 2018.md:10, books.json#29/yearRead/1, books.json#29/yearRead/2
- `the-phantom-of-new-york-volume-i-peter-and-the-crown` — 2019: 2019.md:36, books.json#273/yearRead/1, books.json#273/yearRead/2
- `the-phantom-of-new-york-volume-ii-the-sword-and-the-circus` — 2020: 2020.md:14, books.json#274/yearRead/1, books.json#274/yearRead/2
- `the-secret-commonwealth` — 2020: 2020.md:13, books.json#163/yearRead/1, books.json#163/yearRead/2
- `the-spy-coast` — 2024: 2024.md:29, books.json#11/yearRead/1, books.json#11/yearRead/2
- `the-three-musketeers` — 2014: 2014.md:8, books.json#43/yearRead/1, books.json#43/yearRead/2
- `the-voice-of-the-violin` — 2023: 2023.md:10, 2023.yaml#5, books.json#49/yearRead/1, books.json#49/yearRead/2
- `the-watchmaker-of-filigree-street` — 2016: 2016.md:5, books.json#41/yearRead/1, books.json#41/yearRead/2
- `triple-cross` — 2023: 2023.md:11, 2023.yaml#6, books.json#87/yearRead/1, books.json#87/yearRead/2
- `triple-trouble` — 2017: 2017.md:6, books.json#295/yearRead/1, books.json#295/yearRead/2
- `voyage-of-the-damned` — 2025: 2025.md:10, books.json#65/yearRead/1, books.json#65/yearRead/2
- `way-of-the-sword` — 2014: 2014.md:20, books.json#181/yearRead/1, books.json#181/yearRead/2

## Rereads across years

- `all-ahead-full` — 2021, 2024
- `blue-fall` — 2017, 2022
- `fallen-hunter` — 2017, 2019
- `fallen-mangrove` — 2019, 2022
- `fallen-out` — 2017, 2022
- `fallen-palm` — 2017, 2019
- `graceless-a-tropical-authors-novella` — 2022, 2023
- `hard-kill` — 2020, 2022
- `inferno` — 2019, 2026
- `interference` — 2020, 2021
- `jet` — 2016, 2017
- `kings-of-the-yukon-an-alaskan-river-journey` — 2015, 2021
- `la-belle-sauvage` — 2020, 2023, 2026
- `legion` — 2018, 2026
- `rogue` — 2015, 2026
- `ruthless-charity` — 2019, 2022
- `soldier` — 2016, 2026
- `talon` — 2015, 2026
- `the-amber-spyglass` — 2015, 2020
- `the-cove` — 2015, 2021
- `the-marlow-murder-club` — 2021, 2025
- `the-moscow-brief` — 2025, 2026
- `the-secret-commonwealth` — 2020, 2026
- `timeless-a-tropical-authors-novella` — 2022, 2023

## Title and author variants

- `call-me-by-your-name` — Call me by your name / Andre Aciman; Call Me by Your Name / Andre Aciman
- `exiles` — Exiles / Ashley & Leslie Saunders; Exiles / Ashley Saunders
- `fatal-intrusion` — Fatal Intrusion / Jeffery Deaver & Isabella Maldonado; Fatal Intrusion / Jeffery Deaver
- `friends-of-the-devil` — Friends of the Devil / Wayne Stinnett & Stewart Matthews; Friends of the Devil / Wayne Stinnett
- `graceless-a-tropical-authors-novella` — Graceless: A Tropical Authors Novella / Wayne Stinnett; Graceless / Wayne Stinnett
- `his-dark-materials-the-complete-trilogy` — His Dark Materials: The Complete Trilogy / Philip Pullman; His Dark Materials / Philip Pullman
- `how-stella-saved-the-farm-a-tale-about-making-innovation-happen` — How Stella Saved the Farm: A Tale about making Innovation Happen / Vijay Govindarajan; How Stella Saved the Farm / Vijay Govindarajan
- `kings-of-the-yukon-an-alaskan-river-journey` — Kings of the Yukon: An Alaskan River Journey / Adam Weymouth; Kings of the Yukon / Adam Weymouth
- `la-belle-sauvage` — La Belle Sauvage / Philip Pullman; Belle Sauvage / Phillip Pullman
- `liable-charity` — Liable Charity / Wayne Stinnett & Kimberli Bindschatel; Liable Charity / Wayne Stinnett
- `murder-in-paradise` — Murder In Paradise / Greg Wilson; Murder in Paradise / Greg Wilson
- `murder-on-the-marlow-belle` — Murder on the Marlow Belle -Robert Thorogood / Robert Thorogood; Murder on the Marlow Belle / Robert Thorogood
- `on-the-attack` — On the Attach / Kerry J Donovan; On the Attack / Kerry J Donovan
- `on-the-edge` — On The Edge / Kerry J Donovan; On the Edge / Kerry J Donovan
- `reykjavik` — Reykjavík / Ragnar Jónasson, Katrín Jakobsdóttir; Reykjavík / Ragnar Jónasson
- `rip-tide` — Rip Tide / (no author); Rip Tide / Stella Rimington
- `rogue-wave` — Rogue Wave / Christopher Cartwright, Kris Densley; Rogue Wave / Christopher Cartwright
- `the-cassidy-project` — The Cassidy Project / Christopher Cartwright, Kris Densley; The Cassidy Project / Christopher Cartwright
- `the-cuckoo-s-calling` — The Cuckoo's Calling: / Robert Galbraith; The Cuckoo's Calling / Robert Galbraith
- `the-future-we-choose` — Future We Choose / Christiana Figueres; The Future We Choose / Christiana Figueres
- `the-grave-artist` — The Grave Artist / Isabella Maldonado & Jeff Deaver; The Grave Artist / Isabella Maldonado & Jeffery Deaver
- `the-mayan-secrets` — The Mayan Secrets / Clive Cussler, Thomas Perry; The Mayan Secrets / Clive Cussler
- `the-moscow-brief` — The Moscow Brief / K J Kalis; The Moscow Brief / KJ Kalis
- `the-phantom-of-new-york-volume-i-peter-and-the-crown` — The Phantom of New York: Volume I - Peter and the Crown / A.L. Janney; The Phantom of New York Volume I / A.L. Janney
- `the-phantom-of-new-york-volume-ii-the-sword-and-the-circus` — The Phantom of New York: Volume II - The Sword and the Circus / A.L. Janney; The Phantom of New York Volume II / A.L. Janney
- `the-rose-field` — The Rose Field / Phillip Pullman; The Rose Field / Philip Pullman
- `the-secret-commonwealth` — The Secret Commonweath / Phillip Pullman; The Secret Commonwealth / Phillip Pullman; The Secret Commonwealth / Philip Pullman
- `the-sixth-faction` — The Sixth Faction / Veronica Roth; The Sixth Factor / Veronica Roth
- `the-solomon-curse` — The Solomon Curse / Clive Cussler, Russell Blake; The Solomon Curse / Clive Cussler
- `the-thief` — The Thief / Clive Cussler, Justin Scott; The Thief / Clive Cussler
- `the-third-temple` — The Third Temple / Christopher Cartwright, Kris Densley; The Third Temple / Christopher Cartwright
- `the-tombs` — The Tombs / Clive Cussler, Thomas Perry; The Tombs / Clive Cussler
- `timeless-a-tropical-authors-novella` — Timeless: A Tropical Authors Novella / Wayne Stinnett; Timeless / Wayne Stinnett
- `vigilent-charity` — Vigilent Charity / Wayne Stinnett, Kimberli A. Bindschatel; Vigilent Charity / Wayne Stinnett
- `what-happens-in-vegas` — What Happens In Vegas... / Mike Faricy; What Happens In Vegas / Mike Faricy

## Series variants

- `all-ahead-full` — Jesse McDermitt #22; Caribbean Adventure #22
- `inferno` — Talon #5; Talon Saga, #5
- `legion` — Talon #4; Talon Saga, #4
- `soldier` — Talon Saga, Book 3; Talon Saga, #3

## Additional year claims absent from Markdown

- `deep-blue` — 2022: books.json#218/yearRead/1
- `intruders` — 2023: 2023.yaml#11
- `the-burning-throne` — 2016: books.json#282/yearRead/1
- `the-devil-s-code` — 2024: books.json#281/yearRead/1
- `the-immortal-hindus` — 2019: books.json#283/yearRead/1

## Works absent from the annual Markdown list

- `deep-blue` — books.json#218
- `intruders` — 2023.yaml#11
- `the-burning-throne` — books.json#282
- `the-devil-s-code` — books.json#281
- `the-immortal-hindus` — books.json#283

## Works added to the canonical catalogue from other sources

- `intruders` — 2023.yaml#11
- `jet-betrayal` — 2017.md:8
- `jet-ops-files-prequel` — 2016.md:10
- `jet-vengeance` — 2017.md:9
- `the-armchair-detective-the-pilot` — 2014.md:12
