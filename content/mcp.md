---
title: Search this site with an AI assistant
layout: page
description: "Connect an AI assistant to my read-only MCP server to search the blog, find recent posts and read full articles."
connections:
 - ref: /blog/2026/machine-readability/
   note: Other machine readable ways to access my site
---

If you remember a post I wrote about API Connect but can’t remember the title, you can ask your AI assistant to find it. My [Model Context Protocol (MCP)](https://modelcontextprotocol.io/) server lets assistants search and read the public content on this site.

## Connect your assistant

In an assistant that supports remote MCP servers, add a connector and paste this URL into the server field.

```text
https://mcp.rickymoorhouse.uk/mcp
```

Choose **Streamable HTTP** if asked for a transport. You don’t need an account or an API key. The server is read-only.

## Try asking

- “Find Ricky’s posts about API Connect and link me to the most recent one.”
- “What has Ricky written about travel lately? Give me a sentence about each post.”
- “Read the full post and quote the paragraph that answers my question. Include the original link.”

## For agents

Use `https://mcp.rickymoorhouse.uk/mcp` for MCP requests. The [MCP server card](https://mcp.rickymoorhouse.uk/mcp/server-card) provides machine-readable connection details.

- `search_posts` finds matching posts by keyword.
- `list_recent` lists the newest posts, optionally filtered by section.
- `get_post` takes a page URL and returns the full text as Markdown.

Use the original page URLs when citing posts.

[View the server code on GitHub](https://github.com/rickymoorhouse/blog/tree/main/mcp)
