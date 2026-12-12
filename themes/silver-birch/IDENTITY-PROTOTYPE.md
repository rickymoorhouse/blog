# Identity prototype

This is an opt-in experiment on real Silver Birch pages. The preferred woodland footer treatment is now the default on this branch. Use ?birch-identity=baseline for the previous design. Use the same parameters on the homepage and an article, e.g. /blog/2026/gitops-deployment-of-api-connect/.

| Treatment | Query |
| --- | --- |
| Baseline | ?birch-identity=baseline |
| A – green masthead | ?birch-identity=masthead |
| B – green navigation | ?birch-identity=navigation |
| C – green typography and footer | ?birch-identity=footer |

Append &birch-green=forest to use the original 2026 #006646; woodland #24543e is the default. The appearance switch remains independent. Query parameters are intentionally not persisted or propagated to links, so normal navigation returns to the preferred woodland footer.

Run `mise run preview-birch` and visit http://localhost:1314/ with each query. Compare desktop, tablet and mobile in light and dark. Inspect search, menus, focus and contrast, and check the seasonal artwork against the stronger green. These treatments change colour only; the welcome, signature, featured layout and footer content are subsequent passes.

Woodland footer is preferred, with a 60px left margin on desktop/tablet and full-width mobile footer. The article footer is excluded. No variant is released yet. Browser verification is required before adoption. Remove the prototype CSS and query script when the chosen design is promoted into the main stylesheet.
