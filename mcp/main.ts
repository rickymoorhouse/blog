// Read-only MCP server for rickymoorhouse.uk.
//
// Speaks the MCP Streamable HTTP transport in stateless JSON mode: every
// request is a single POST of a JSON-RPC message, answered with JSON. All data
// comes from the published site (search.json and the per-page index.md files),
// so it needs no access to anything other than the public site.

import * as BunnySDK from "https://esm.sh/@bunny.net/edgescript-sdk@0.11.2";
import MiniSearch from "https://esm.sh/minisearch@7.1.2";

// The site build reads this JSON literal to publish the legacy card offline.
// Keep the literal valid JSON; the server uses it as its card and version source.
const PUBLIC_SERVER_METADATA = /* BEGIN PUBLIC SERVER CARD */ {
  "modernVersions": [
    "2026-07-28"
  ],
  "legacyVersions": [
    "2025-11-25",
    "2025-06-18",
    "2025-03-26",
    "2024-11-05"
  ],
  "card": {
    "$schema": "https://static.modelcontextprotocol.io/schemas/v1/server-card.schema.json",
    "name": "uk.rickymoorhouse/blog",
    "version": "0.2.1",
    "title": "Ricky Moorhouse's blog",
    "description": "Search and read Ricky Moorhouse's posts on API architecture, API Connect, SRE, AI and travel.",
    "websiteUrl": "https://rickymoorhouse.uk",
    "repository": {
      "url": "https://github.com/rickymoorhouse/blog",
      "source": "github",
      "subfolder": "mcp"
    },
    "icons": [
      {
        "src": "https://rickymoorhouse.uk/rmlogo-512.png",
        "mimeType": "image/png",
        "sizes": [
          "512x512"
        ]
      }
    ],
    "remotes": [
      {
        "type": "streamable-http",
        "url": "https://mcp.rickymoorhouse.uk/mcp"
      }
    ]
  }
} /* END PUBLIC SERVER CARD */;

const PUBLIC_SERVER_CARD = PUBLIC_SERVER_METADATA.card;
const SITE_URL = (Deno.env.get("SITE_URL") ?? PUBLIC_SERVER_CARD.websiteUrl).replace(/\/+$/, "");
const INDEX_TTL_MS = Number(Deno.env.get("INDEX_TTL_SECONDS") ?? "600") * 1000;
// Modern versions are stateless. Other advertised versions negotiate with initialize.
const MODERN_VERSIONS = PUBLIC_SERVER_METADATA.modernVersions;
const LEGACY_VERSIONS = PUBLIC_SERVER_METADATA.legacyVersions;
const ALL_VERSIONS = [...MODERN_VERSIONS, ...LEGACY_VERSIONS];
const { name, title, version } = PUBLIC_SERVER_CARD;
const SERVER_INFO = { name, title, version };
const INSTRUCTIONS = "Read-only access to Ricky Moorhouse's personal site. Use search_posts to find posts, " +
  "list_recent for the latest ones and get_post with the local url. Cite sourceUrl when present, otherwise url.";

type Item = {
  title: string;
  url: string;
  md: string;
  date: string;
  section: string;
  type: string | string[];
  category: string;
  tags: string[];
  description: string;
  content: string;
  sourceUrl?: string;
  publication?: string;
  contentType?: string;
  archive?: "link" | "summary" | "full";
  archivedAt?: string;
};

type Index = { items: Item[]; search: MiniSearch<Item>; publicHost: string; loadedAt: number };

// ---------------------------------------------------------------------------
// Search index, loaded from SITE_URL/search.json and refreshed after INDEX_TTL.

let index: Promise<Index> | undefined;

async function loadIndex(): Promise<Index> {
  const res = await fetch(`${SITE_URL}/search.json`);
  if (!res.ok) throw new Error(`Fetching search.json failed: HTTP ${res.status}`);
  const data = await res.json() as { site: string; items: Item[] };
  const items = data.items.map((item, id) => ({ ...item, id, tags: item.tags ?? [] }));
  const search = new MiniSearch<Item>({
    fields: ["title", "tags", "description", "content"],
    extractField: (doc, field) => {
      const value = (doc as Record<string, unknown>)[field];
      return Array.isArray(value) ? value.join(" ") : value as string;
    },
    searchOptions: { boost: { title: 3, tags: 2, description: 1.5 }, prefix: true, fuzzy: 0.2 },
  });
  search.addAll(items);
  return { items, search, publicHost: new URL(data.site).host, loadedAt: Date.now() };
}

async function getIndex(): Promise<Index> {
  if (index) {
    const current = await index.catch(() => undefined);
    if (current && Date.now() - current.loadedAt < INDEX_TTL_MS) return current;
    if (current) {
      // Refresh in the background and keep serving the old index meanwhile.
      const next = loadIndex();
      next.then(() => index = next, () => {});
      return current;
    }
  }
  index = loadIndex();
  return index;
}

// ---------------------------------------------------------------------------
// Tools

const summary = (item: Item) => ({
  title: item.title,
  url: item.url,
  markdown: item.md || undefined,
  date: item.date,
  section: item.section,
  category: item.category || undefined,
  tags: item.tags,
  description: item.description,
  sourceUrl: item.sourceUrl,
  publication: item.publication,
  contentType: item.contentType,
  archive: item.archive,
  archivedAt: item.archivedAt,
});

const clampLimit = (limit: unknown, fallback = 10) =>
  Math.min(Math.max(Math.trunc(Number(limit ?? fallback)) || fallback, 1), 50);

const sectionSchema = {
  type: "string",
  enum: ["blog", "microblog", "talks", "projects"],
  description: "Only return posts from this section.",
};

const publicationSchema = {
  type: "string",
  description: "Exact publication name, ignoring case (for example IBM Community).",
};

function matchesPublication(item: Item, publication: unknown) {
  return publication === undefined || item.publication?.toLowerCase() === String(publication).trim().toLowerCase();
}

const TOOLS = [
  {
    name: "search_posts",
    title: "Search posts",
    description:
      "Full-text search across Ricky Moorhouse's blog posts, microblog notes, talks and projects. " +
      "Covers API architecture, IBM API Connect, SRE, observability and AI agents, plus travel, photography and walking. " +
      "Includes external articles. Pass url to get_post and cite sourceUrl when present. Archive coverage is link, summary or full.",
    inputSchema: {
      type: "object",
      properties: {
        query: { type: "string", description: "Search terms." },
        section: sectionSchema,
        publication: publicationSchema,
        tag: { type: "string", description: "Only return posts with this tag." },
        limit: { type: "integer", minimum: 1, maximum: 50, default: 10 },
      },
      required: ["query"],
    },
    annotations: { readOnlyHint: true, openWorldHint: false },
  },
  {
    name: "get_post",
    title: "Get post",
    description: "Read local Markdown using the result url. External articles provide a link, summary or full snapshot.",
    inputSchema: {
      type: "object",
      properties: { url: { type: "string", description: "URL of a page on rickymoorhouse.uk." } },
      required: ["url"],
    },
    annotations: { readOnlyHint: true, openWorldHint: false },
  },
  {
    name: "list_recent",
    title: "List recent posts",
    description: "List the most recent posts, newest first, optionally filtered by section and publication. Cite sourceUrl when present.",
    inputSchema: {
      type: "object",
      properties: {
        section: sectionSchema,
        publication: publicationSchema,
        limit: { type: "integer", minimum: 1, maximum: 50, default: 10 },
      },
    },
    annotations: { readOnlyHint: true, openWorldHint: false },
  },
];

class ToolError extends Error {}

async function searchPosts(args: Record<string, unknown>) {
  const query = String(args.query ?? "").trim();
  if (!query) throw new ToolError("query is required");
  const section = args.section as string | undefined;
  const tag = (args.tag as string | undefined)?.toLowerCase();
  const { items, search } = await getIndex();
  const results = search.search(query, {
    filter: (result) => {
      const item = items[result.id as number];
      return matchesPublication(item, args.publication) && (!section || item.section === section) &&
        (!tag || item.tags.some((t) => t.toLowerCase() === tag));
    },
  });
  return results.slice(0, clampLimit(args.limit)).map((result) => ({
    ...summary(items[result.id as number]),
    score: Math.round(result.score * 100) / 100,
  }));
}

async function getPost(args: Record<string, unknown>) {
  const { publicHost } = await getIndex();
  let url: URL;
  try {
    url = new URL(String(args.url ?? ""), `https://${publicHost}/`);
  } catch {
    throw new ToolError("url is not a valid URL");
  }
  const site = new URL(SITE_URL);
  if (url.host !== publicHost && url.host !== site.host) {
    throw new ToolError(`url must be a page on ${publicHost}`);
  }
  let path = url.pathname;
  if (!path.endsWith("index.md")) path = path.replace(/\/?$/, "/") + "index.md";
  // Assign the path separately so a leading double slash cannot change the host.
  site.pathname = path;
  const res = await fetch(site, { redirect: "error" });
  if (res.status === 404) throw new ToolError(`No Markdown version found for ${url.href}`);
  if (!res.ok) throw new ToolError(`Fetching ${url.href} failed: HTTP ${res.status}`);
  return await res.text();
}

async function listRecent(args: Record<string, unknown>) {
  const section = args.section as string | undefined;
  const { items } = await getIndex();
  return items
    .filter((item) => matchesPublication(item, args.publication) && (!section || item.section === section))
    .slice(0, clampLimit(args.limit))
    .map(summary);
}

async function callTool(name: string, args: Record<string, unknown>) {
  try {
    let result: unknown;
    if (name === "search_posts") result = await searchPosts(args);
    else if (name === "get_post") result = await getPost(args);
    else if (name === "list_recent") result = await listRecent(args);
    else throw new RpcError(-32602, `Unknown tool: ${name}`);
    const text = typeof result === "string" ? result : JSON.stringify(result, null, 2);
    return { content: [{ type: "text", text }] };
  } catch (err) {
    if (err instanceof ToolError) return { content: [{ type: "text", text: err.message }], isError: true };
    throw err;
  }
}

// ---------------------------------------------------------------------------
// JSON-RPC over Streamable HTTP

class RpcError extends Error {
  constructor(public code: number, message: string, public status = 200, public data?: unknown) {
    super(message);
  }
}

type RpcMessage = { jsonrpc?: string; id?: string | number | null; method?: string; params?: Record<string, unknown> };
type Reply = { status: number; body?: unknown };

const META_VERSION = "io.modelcontextprotocol/protocolVersion";
const META_CAPABILITIES = "io.modelcontextprotocol/clientCapabilities";
const META_SERVER_INFO = "io.modelcontextprotocol/serverInfo";

const meta = (message: RpcMessage) => (message.params?._meta ?? {}) as Record<string, unknown>;

// A request uses modern (2026-07-28+) semantics if it carries a protocol version in _meta, or names a
// non-legacy version in its header. Everything else, including initialize and header-less requests
// (which the spec lets us treat as 2025-03-26), takes the legacy path.
function isModern(message: RpcMessage, headers: Headers) {
  if (message.method === "initialize") return false;
  const header = headers.get("mcp-protocol-version");
  return meta(message)[META_VERSION] !== undefined || (header !== null && !LEGACY_VERSIONS.includes(header));
}

// Checks the per-request _meta and the optional routing headers a modern request carries.
function checkModern(message: RpcMessage, headers: Headers) {
  const m = meta(message);
  const version = m[META_VERSION];
  if (typeof version !== "string" || m[META_CAPABILITIES] === undefined) {
    throw new RpcError(-32602, `Missing _meta "${META_VERSION}" or "${META_CAPABILITIES}"`, 400);
  }
  const header = headers.get("mcp-protocol-version");
  if (header !== null && header !== version) {
    throw new RpcError(-32020, `MCP-Protocol-Version header ${header} does not match _meta version ${version}`, 400);
  }
  if (!MODERN_VERSIONS.includes(version)) {
    throw new RpcError(-32022, `Unsupported protocol version: ${version}`, 400, { supported: ALL_VERSIONS, requested: version });
  }
  const method = headers.get("mcp-method");
  if (method !== null && method !== message.method) {
    throw new RpcError(-32020, `Mcp-Method header ${method} does not match method ${message.method}`, 400);
  }
  const name = headers.get("mcp-name");
  if (name !== null && message.method === "tools/call" && name !== message.params?.name) {
    throw new RpcError(-32020, `Mcp-Name header ${name} does not match tool ${message.params?.name}`, 400);
  }
}

async function dispatch(method: string, params: Record<string, unknown>, modern: boolean) {
  switch (method) {
    case "initialize": {
      const requested = String(params.protocolVersion ?? "");
      return {
        protocolVersion: LEGACY_VERSIONS.includes(requested) ? requested : LEGACY_VERSIONS[0],
        capabilities: { tools: {} },
        serverInfo: SERVER_INFO,
        instructions: INSTRUCTIONS,
      };
    }
    case "server/discover":
      return {
        supportedVersions: ALL_VERSIONS,
        capabilities: { tools: {} },
        instructions: INSTRUCTIONS,
        ttlMs: 3_600_000,
        cacheScope: "public",
      };
    case "tools/list":
      return modern ? { tools: TOOLS, ttlMs: 86_400_000, cacheScope: "public" } : { tools: TOOLS };
    case "tools/call":
      return await callTool(String(params.name ?? ""), (params.arguments ?? {}) as Record<string, unknown>);
    case "ping": // Removed in modern versions.
      if (!modern) return {};
  }
  throw new RpcError(-32601, `Method not found: ${method}`, modern ? 404 : 200);
}

async function handleMessage(message: RpcMessage, headers: Headers, modern = isModern(message, headers)): Promise<Reply> {
  const isRequest = message.id !== undefined && message.id !== null;
  if (message?.jsonrpc !== "2.0" || typeof message.method !== "string") {
    return { status: modern ? 400 : 200, body: { jsonrpc: "2.0", id: message?.id ?? null, error: { code: -32600, message: "Invalid request" } } };
  }
  if (!isRequest) return { status: 202 }; // Notifications, such as notifications/initialized, need no reply.
  try {
    if (modern) checkModern(message, headers);
    const result = await dispatch(message.method, message.params ?? {}, modern);
    // Legacy callers get server/discover in its modern shape too; other legacy results are unchanged.
    const wrap = modern || message.method === "server/discover";
    const body = wrap ? { resultType: "complete", ...result, _meta: { [META_SERVER_INFO]: SERVER_INFO } } : result;
    return { status: 200, body: { jsonrpc: "2.0", id: message.id, result: body } };
  } catch (err) {
    const code = err instanceof RpcError ? err.code : -32603;
    const text = err instanceof Error ? err.message : String(err);
    if (code === -32603) console.error(err);
    const error = { code, message: text, ...(err instanceof RpcError && err.data ? { data: err.data } : {}) };
    return { status: err instanceof RpcError ? err.status : modern ? 500 : 200, body: { jsonrpc: "2.0", id: message.id, error } };
  }
}

// ---------------------------------------------------------------------------
// Server Card: pre-connection discovery metadata, served at <endpoint>/server-card.
// https://github.com/modelcontextprotocol/ext-server-card (SEP-2127, experimental)
// Cards deliberately leave out tools; clients get those from tools/list.

function serverCard(origin: string) {
  return {
    ...PUBLIC_SERVER_CARD,
    websiteUrl: SITE_URL,
    icons: [{ ...PUBLIC_SERVER_CARD.icons[0], src: `${SITE_URL}/rmlogo-512.png` }],
    remotes: [{ ...PUBLIC_SERVER_CARD.remotes[0], url: `${origin}/mcp`, supportedProtocolVersions: ALL_VERSIONS }],
  };
}

const CARD_HEADERS = {
  "access-control-allow-origin": "*",
  "access-control-allow-methods": "GET",
  "access-control-allow-headers": "Content-Type, If-None-Match",
  "access-control-expose-headers": "ETag",
  "cache-control": "public, max-age=3600",
};

async function serveCard(req: Request, url: URL): Promise<Response> {
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: CARD_HEADERS });
  if (req.method !== "GET" && req.method !== "HEAD") {
    return new Response("Method not allowed", { status: 405, headers: { allow: "GET, HEAD, OPTIONS", ...CARD_HEADERS } });
  }
  // Behind Bunny the request may arrive as plain http; the public endpoint is always https.
  const local = url.hostname === "localhost" || url.hostname === "127.0.0.1";
  const body = JSON.stringify(serverCard(`${local ? url.protocol : "https:"}//${url.host}`), null, 2);
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(body));
  const etag = `"${[...new Uint8Array(digest).slice(0, 12)].map((b) => b.toString(16).padStart(2, "0")).join("")}"`;
  const headers = { "content-type": "application/mcp-server-card+json", etag, ...CARD_HEADERS };
  if (req.headers.get("if-none-match")?.split(/\s*,\s*/).includes(etag)) {
    return new Response(null, { status: 304, headers });
  }
  return new Response(req.method === "HEAD" ? null : body, { headers });
}

const CORS_HEADERS = {
  "access-control-allow-origin": "*",
  "access-control-allow-methods": "POST, GET, OPTIONS",
  "access-control-allow-headers": "content-type, accept, mcp-protocol-version, mcp-method, mcp-name, mcp-session-id, x-request-id, x-retry-attempt",
};

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json", ...CORS_HEADERS },
  });

export async function handler(req: Request): Promise<Response> {
  const url = new URL(req.url);
  const { pathname } = url;
  if (pathname === "/mcp/server-card" || pathname === "/server-card") return await serveCard(req, url);
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: CORS_HEADERS });
  if (pathname !== "/mcp" && pathname !== "/") return json({ error: "Not found" }, 404);
  if (req.method === "GET" && req.headers.get("accept")?.includes("text/html")) {
    return new Response(`MCP server for ${SITE_URL}. Point an MCP client at this URL.\n`, {
      headers: { "content-type": "text/plain; charset=utf-8", ...CORS_HEADERS },
    });
  }
  // Stateless server: no server-initiated SSE stream and no sessions to delete.
  if (req.method !== "POST") {
    return new Response("Method not allowed", { status: 405, headers: { allow: "POST, OPTIONS", ...CORS_HEADERS } });
  }

  // Log arrival before reading the body so interrupted uploads are visible.
  const requestId = req.headers.get("x-request-id")?.slice(0, 128);
  const retryAttempt = req.headers.get("x-retry-attempt")?.slice(0, 16);
  if (requestId || retryAttempt) {
    console.log(JSON.stringify({ event: "mcp.request", pathname, requestId, retryAttempt }));
  }

  let body: unknown;
  try {
    body = await req.json();
  } catch {
    return json({ jsonrpc: "2.0", id: null, error: { code: -32700, message: "Parse error" } }, 400);
  }
  // Any Mcp-Session-Id header is ignored: there are no sessions.
  if (Array.isArray(body)) {
    // Batches are a legacy feature; modern messages must be sent one per POST.
    if (body.some((m) => isModern(m ?? {}, req.headers))) {
      return json({ jsonrpc: "2.0", id: null, error: { code: -32600, message: "Invalid request: batches are not supported" } }, 400);
    }
    const replies = (await Promise.all(body.map((m) => handleMessage(m, req.headers, false))))
      .map((r) => r.body).filter(Boolean);
    return replies.length ? json(replies) : new Response(null, { status: 202, headers: CORS_HEADERS });
  }
  const reply = await handleMessage((body ?? {}) as RpcMessage, req.headers);
  return reply.body ? json(reply.body, reply.status) : new Response(null, { status: 202, headers: CORS_HEADERS });
}

// Bunny ignores the listener in production; PORT only matters when running locally (default 8080).
const port = Deno.env.get("PORT");
if (port) BunnySDK.net.http.serve({ port: Number(port), hostname: "127.0.0.1" }, handler);
else BunnySDK.net.http.serve(handler);
