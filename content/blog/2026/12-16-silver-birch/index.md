---
title: "Making the archive easier to explore"
date: 2026-12-16T07:30:00Z
slug: redesign
layout: blog
category: technical
summary: "A look at the redesign of my site, making two decades of content easier to explore"
featured: silver-birch-home.jpg

connections:
 - ref: /blog/2026/machine-readability/
 - ref: /photos/2026-02-12-stockholm
   note: The photo gallery that was way too big
---

I was beginning to feel like my site was getting a bit cluttered. I’ve been writing here since 2003, and somewhere along the way it got harder to find an old post or follow a thread through the archive. That’s what I wanted to fix with the redesign. I’ve kept the featured posts and chronological stream, and given both more room on the homepage alongside clearer ways into the archive.

{{< photopair src1="2026-home.jpg" alt1="The previous homepage design" caption1="Previous homepage" src2="silver-birch-home.jpg" alt2="The new homepage" caption2="New homepage" >}}

## Exploring possibilities with AI

I started with a rough sketch and used AI to help refactor the site, build the theme and restructure the data. That gave me more time to try out design choices. When I was choosing a shade of green, Codex set up URL parameters so I could switch between colours and see how each one looked on the page. 

{{< fig "options.png" >}}
{{< fig "secondary-colours.png" >}}

Searching for “Allan King Way” used to bring up a post about Tortuguero in Costa Rica. Neither of my write-ups of the walk appeared. Once we fixed the search index, both parts came up.

{{< photopair src1="old-search.png" alt1="Incorrect search results" caption1="Before the redesign" src2="new-search.png" alt2="Proper search results" caption2="Now" >}}


## Make connections more intentional

I wanted it to be easier to follow a thread across years of writing, travel and photos. I’ve started choosing related posts by hand and will add more connections over time. You’ll find the Stockholm photo gallery and my post on making the blog machine readable under Connections at the bottom of this post.

## Give it a personality

The birch trunk along the edge of the page and the site’s icons started as pen and ink on paper. There are a few icons I’ll probably come back to, but I like the feel of them. I also drew seasonal versions of the tree, with a branch on mobile, so it changes with what’s happening outside.

{{< fig "artwork.jpg" >}}
{{< fig "icons.png" >}}

I’ve used a warm paper colour for the light appearance and a dark green that reminds me of a forest at night. You can choose either in the masthead or follow your device setting.

## Practical improvements

One of my photo galleries was downloading 60 MB of full-size images. Gallery previews now use WebP and are capped at 1,000 pixels on the longest edge. You can still open the originals in the lightbox. I’ve also moved the homepage selections into the site configuration so I can change what’s featured without editing older posts.

## Keep it on the open web

I want to keep what I share on a site I control and make it available through web standards such as feeds and microformats. This time I’ve brought my [reading history](/reading/) together in one place, with older lists and recent reading notes in the same journal.

You can follow the site in an RSS reader, open posts as Markdown or use the MCP server to search and read the blog.

There are still things to improve, articles to connect and new things to experiment with, but that's part of the joy of having a personal website. It is somewhere to play and to build that is never really finished.
