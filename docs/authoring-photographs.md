# Authoring photographs

Put the photographs beside the article’s `index.md` in its Hugo page bundle. Use the exact filenames, including case. Put each shortcode on its own line with blank lines around it. In VS Code, type `photofull`, `photopair`, `photorow` or `photoinline` in a Markdown file, choose the snippet and Tab through its fields.

## One photograph at article width

```markdown
{{< photofull src="stage.jpg" alt="The cast taking a bow beneath blue lights" caption="The final curtain call" >}}
```

## Two photographs side by side

```markdown
{{< photopair src1="stage-left.jpg" alt1="The singer at the microphone" caption1="Opening song" src2="stage-right.jpg" alt2="The drummer under amber lights" caption2="The encore" >}}
```

The photographs stack in the same order on narrow screens. Each has its own alt text, caption and link to the original.

## Justified rows of photographs

Silver Birch groups adjacent `fig` shortcodes in rows of up to four. Text, headings and explicitly laid-out photographs break a run. Photographs share a display height while keeping their proportions and stack in order on narrow screens when a row contains three or four photographs.

```markdown
{{< fig "landscape.jpg" >}}
{{< fig "portrait.jpg" >}}
```

Use `photorow` to set the grouping explicitly. Supply `src1` and `src2`, then add `src3` and `src4` as needed. Each photograph accepts a matching `altN` and `captionN`.

```markdown
{{< photorow src1="landscape.jpg" alt1="A path through open fields" src2="portrait.jpg" alt2="A gate beneath a beech tree" caption2="The entrance to the wood" >}}
```

## A compact photograph within the article

```markdown
{{< photoinline src="programme.jpg" alt="The illustrated programme cover" caption="The programme for the evening" >}}
```

Use alt text to describe what the photograph shows and a caption to add context. Captions are optional. The HTML version can use the photo’s EXIF description when the caption is omitted. The Markdown export represents the shortcodes as individual Markdown images with any supplied captions underneath.

## Mount an individual photograph with tape

Add `tape=true` to a `photofull` or `photoinline` shortcode. Silver Birch adds translucent ochre tape at the upper corners. The photograph keeps its proportions and opens in the same lightbox. The tape is decorative and is omitted from the Markdown export.

```markdown
{{< photoinline src="programme.jpg" alt="The illustrated programme cover" caption="The programme for the evening" tape=true >}}
```

Use `photofull-tape` or `photoinline-tape` in VS Code to insert a mounted photograph.

## Closing gallery for theatre and concert articles

Silver Birch adds a **Photographs** section after the article when bundle images are still available. Images shown with these shortcodes, the existing `fig` shortcode, or ordinary Markdown image syntax pointing to the same bundle image are omitted. A linked filename in the prose can still appear in the gallery. The reserved `featured-card.png` is excluded. If every photograph is already embedded, the section is omitted.

To suppress the automatic gallery, put this in the article’s front matter. Photographs inserted in the prose still appear.

```yaml
hideImages: true
```
