"""Publish the MCP app's card at the site's historical discovery URL."""

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    source = args.source.read_text(encoding="utf-8")
    start = "/* BEGIN PUBLIC SERVER CARD */"
    end = "/* END PUBLIC SERVER CARD */"
    if source.count(start) != 1 or source.count(end) != 1:
        parser.error("expected one public server card JSON block in the MCP app")
    _, _, after = source.partition(start)
    payload, _, _ = after.partition(end)
    try:
        metadata = json.loads(payload)
        card = metadata["card"]
        card["remotes"][0]["supportedProtocolVersions"] = (
            metadata["modernVersions"] + metadata["legacyVersions"]
        )
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        parser.error(f"invalid public server card JSON: {exc}")
    args.destination.parent.mkdir(parents=True, exist_ok=True)
    args.destination.write_text(json.dumps(card, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
