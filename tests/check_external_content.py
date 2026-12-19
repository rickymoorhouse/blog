"""Build isolated Hugo entries and exercise the real MCP endpoint on loopback."""
import json
import os
import socket
import subprocess
import tempfile
import threading
import time
import unittest
import xml.etree.ElementTree as ET
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "https://community.ibm.com/blog/example"


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.site = self.root / "public"
        self.content = self.root / "content"
        self.blog = self.content / "blog"
        self.blog.mkdir(parents=True)
        (self.content / "stream.md").write_text("---\ntitle: Stream\nmenu: main\nlayout: stream\n---\n")
        # Keep fixture builds independent of the current homepage selection.
        (self.root / "override.json").write_text(json.dumps({
            "params": {"silverBirch": {"featured": ["/blog/local"]}}
        }))
        (self.blog / "local.md").write_text("---\ntitle: Local\ndate: 2025-01-01\n---\nLocal text")

    def entry(self, name, mode="", body="", summary="Editorial summary", source=SOURCE):
        archive = f"archive: {mode}" if mode else ""
        path = self.blog / f"{name}.md"
        path.write_text(f"""---
title: {name}
date: 2024-01-01
layout: link
link: {source}
tags: [apiconnect]
summary: "{summary}"
{archive}
---
{body}""")

    def build(self, valid=True):
        result = subprocess.run([
            "hugo", "--config", f"config.yaml,{self.root / 'override.json'}",
            "--contentDir", self.content, "-d", self.site,
        ], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, valid, result.stdout + result.stderr)
        return result.stderr + result.stdout

    def test_validation(self):
        for mode, body, summary, source, reason in [
            ("other", "", "", SOURCE, "archive mode"),
            ("link", "private", "", SOURCE, "explicit summary"),
            ("full", "body", " ", SOURCE, "explicit summary"),
            ("full", "", "summary", SOURCE, "Markdown body"),
            ("full", "body", "summary", "http://example.org", "HTTPS"),
        ]:
            with self.subTest(reason=reason):
                self.entry("invalid", mode, body, summary, source)
                self.assertIn(reason, self.build(False))

    def test_outputs_and_tools(self):
        self.entry("full", "full\narchivedAt: 2025-02-01",
                   "quartzneedle [Guide](../guide) and `[Code](../code)`")
        self.entry("brief", "summary", "omitbody", source=SOURCE + "-brief")
        self.entry("legacy", summary="", source=SOURCE + "-legacy")
        (self.blog / "original.md").write_text(
            f"---\ntitle: Original\ndate: 2024-02-01\nlink: {SOURCE}-original\n---\nExisting local body")
        (self.blog / "copy.md").write_text(
            f"---\ntitle: Copy\ndate: 2023-02-01\nsourceUrl: {SOURCE}-copy\n"
            "archive: full\nkeepLocal: true\n---\nPreviously published text")
        self.build()
        index = json.loads((self.site / "search.json").read_text())
        items = {item["title"]: item for item in index["items"]}
        full = items["full"]
        self.assertEqual(full["publication"], "IBM Community")
        self.assertEqual(full["archivedAt"], "2025-02-01")
        self.assertEqual(full["sourceUrl"], SOURCE)
        self.assertIn("quartzneedle", full["content"])
        self.assertEqual(items["legacy"]["archive"], "link")
        self.assertEqual(items["brief"]["content"], "")
        self.assertIn("Existing local body", items["Original"]["content"])
        self.assertNotIn("archive", items["Local"])
        for file in [*self.site.rglob("*.html"), self.site / "feed.xml",
                     self.site / "feed.json", self.site / "llms-full.txt"]:
            self.assertNotIn("quartzneedle", file.read_text(), file)
        rss = ET.parse(self.site / "feed.xml")
        item = rss.find(".//item[title='full']")
        self.assertEqual(item.findtext("guid"), full["url"])
        self.assertEqual(item.findtext("link"), SOURCE)
        self.assertEqual(item.findtext("description"), "Editorial summary")
        stream = (self.site / "stream/index.html").read_text()
        self.assertIn(f'href="{SOURCE}"', stream)
        self.assertIn("Editorial summary", stream)
        self.assertEqual(items["Copy"]["sourceUrl"], SOURCE + "-copy")
        self.assertEqual(items["Copy"]["archive"], "full")
        self.assertIn("Previously published text", (self.site / "blog/2023/copy/index.html").read_text())
        self.assertIn(SOURCE + "-copy", (self.site / "blog/2023/copy/index.md").read_text())
        self.check_tools(items)

    def check_tools(self, items):
        address = "127.0.0.1"
        server = ThreadingHTTPServer((address, 0), partial(SimpleHTTPRequestHandler, directory=self.site))
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        with socket.socket() as sock:
            sock.bind((address, 0))
            port = sock.getsockname()[1]
        proc = subprocess.Popen(
            ["deno", "run", "--allow-env", "--allow-net", "main.ts"], cwd=ROOT / "mcp",
            env=dict(os.environ, PORT=str(port), SITE_URL=f"http://{address}:{server.server_port}"))
        self.addCleanup(proc.wait, timeout=5)
        self.addCleanup(proc.terminate)
        for _ in range(100):
            try:
                with socket.create_connection((address, port), timeout=0.1):
                    break
            except OSError:
                time.sleep(0.1)

        def call(name, **args):
            data = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                               "params": {"name": name, "arguments": args}}).encode()
            request = Request(f"http://{address}:{port}/mcp", data, {"Content-Type": "application/json"})
            with urlopen(request, timeout=5) as response:
                result = json.load(response)["result"]
            return result["content"][0]["text"]

        filters = dict(section="blog", publication="ibm COMMUNITY", limit=1)
        hits = json.loads(call("search_posts", query="quartzneedle", tag="apiconnect", **filters))
        self.assertEqual(hits[0]["sourceUrl"], SOURCE)
        self.assertEqual(json.loads(call("search_posts", query="quartzneedle", publication="IBM")), [])
        recent = json.loads(call("list_recent", **filters))
        self.assertEqual(recent[0]["publication"], "IBM Community")
        text = call("get_post", url=hits[0]["url"])
        self.assertIn("quartzneedle", text)
        self.assertIn("https://community.ibm.com/guide", text)
        self.assertIn("`[Code](../code)`", text)
        brief = call("get_post", url=items["brief"]["url"])
        self.assertIn("Editorial summary", brief)
        self.assertNotIn("omitbody", brief)
        self.assertIn("Link only", call("get_post", url=items["legacy"]["url"]))
        self.assertIn("url must be a page", call("get_post", url=SOURCE))


if __name__ == "__main__":
    unittest.main()
