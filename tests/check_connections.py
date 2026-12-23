#!/usr/bin/env python3
"""Exercise site-level Connections diagnostics with disposable Hugo content."""

import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def main():
    root = Path(__file__).resolve().parents[1]
    with TemporaryDirectory(prefix="blog-connections-") as directory:
        temp = Path(directory)
        content = temp / "content"
        content.mkdir()
        config = temp / "mounts.yaml"
        config.write_text(json.dumps({"module": {"mounts": [
            {"source": "content", "target": "content"},
            {"source": str(content), "target": "content"},
        ]}}))
        (content / "collision.md").write_text(
            "---\ntitle: Collision\nurl: /test-collision/\n---\n"
        )
        (content / "test-collision.md").write_text(
            "---\ntitle: Content path collision\nurl: /test-distinct-url/\n---\n"
        )
        (content / "test-invalid.md").write_text(
            "---\ntitle: Invalid references\nconnections:\n"
            "  - ref: /test-missing\n  - ref: /test-collision\n---\n"
        )
        (content / "test-other.md").write_text(
            "---\ntitle: Invalid onward link\nonward: /test-other\n---\n"
        )
        result = subprocess.run(
            [
                os.getenv("HUGO_BIN", "hugo"), "--theme", "silver-birch",
                "--config", f"config.yaml,{config}", "--destination", str(temp / "public"),
                "--noBuildLock",
            ],
            cwd=root,
            env=os.environ | {"HUGO_RESOURCEDIR": str(temp / "resources")},
            capture_output=True, text=True,
        )
        output = result.stdout + result.stderr
        expected = (
            '/test-invalid: unresolved connections[0] reference "/test-missing"',
            '/test-invalid: ambiguous connections[1] reference "/test-collision" matches /collision, /test-collision',
            '/test-other: onward reference "/test-other" must point to another entry with an HTML output',
        )
        if result.returncode == 0 or any(message not in output for message in expected):
            raise SystemExit(output)
        print("The Silver Birch build reports unresolved and ambiguous Connections.")


if __name__ == "__main__":
    main()
