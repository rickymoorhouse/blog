---
title: "From 2026 to Silver Birch"
date: 2026-12-08
slug: silver-birch
layout: blog
category: technical
summary: "A before-and-after look at Silver Birch, my new blog theme, from the homepage and article layout to the Hugo templates they share."
featured: silver-birch-home.jpg
hideImages: true
draft: true
---

If you came here for an API post, would you also find the photos from the Netherlands? And if you landed on a photo gallery, would you know there was a journal here too? Those are the questions I've been looking at whilst working on Silver Birch, the new theme for this site.

## Starting at the homepage

The 2026 theme put four featured posts in a grid alongside a separate column for recent posts. Silver Birch puts three featured posts across the top and gives the recent entries the whole width underneath. It's still a mix of things I've written here, links to articles elsewhere and short notes. The topic filters let you narrow that list to photos, travel or reading when that's what you've come for.

**2026 homepage**

[![The 2026 homepage has a green vertical navigation bar, a grid of four featured posts and a separate recent posts column.](2026-home.jpg)](2026-home.jpg)

**Silver Birch homepage**

[![The Silver Birch homepage has an ink drawing of a birch on the left, horizontal navigation, three featured cards and a single stream with topic filters.](silver-birch-home.jpg)](silver-birch-home.jpg)

The navigation moves from the green sidebar into a masthead, and an ink drawing of a birch runs down the left edge on desktop. I've used a warm paper colour for the light appearance and a darker palette for evenings. There's a control in the masthead to choose light or dark, or follow your device setting.

On a phone, there's a small twig beside the site name that changes with the seasons. The featured posts stack vertically with thumbnails beside their titles, and you can swipe through the topic filters in a single row. The link to all entries sits just below.

**Silver Birch on a phone**

[![The mobile homepage shows a winter twig in the masthead, three stacked featured posts and a row of topic filters.](silver-birch-mobile.jpg)](silver-birch-mobile.jpg)

## Reading the same post

I used my [GitOps Deployment of API Connect post](/blog/2026/gitops-deployment-of-api-connect/) for this comparison because it's a page you might reach directly from a search or a link. In the old theme, the coloured title and section headings do most of the work. In Silver Birch, the date sits above the title and the title, headings and body use serif type, with the navigation and date set apart from the article. You can see how the first few paragraphs sit on the page in both versions.

**2026 article**

[![The GitOps article in 2026 has a blue title, green section headings and the vertical site navigation.](2026-article.jpg)](2026-article.jpg)

**Silver Birch article**

[![The same GitOps article in Silver Birch has a small date above a dark serif title and the birch illustration beside the text.](silver-birch-article.jpg)](silver-birch-article.jpg)

## What the themes share

Both themes now use the same Hugo base for common templates, components and output formats. That gives me one place to maintain things like RSS and JSON Feed whilst keeping room to change how a page is laid out. Hugo also generates WebP thumbnails at the sizes used by the featured cards and recent entries, so those lists can use smaller images. I built both themes from the same content for the screenshots.

If you'd like to see more of the design, the [style guide](/style-guide/) has the colours, type and icons together on one page. I'd be interested to hear where you tend to start when you visit and whether the new layout makes it easier to find something to read.
