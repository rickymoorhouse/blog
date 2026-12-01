#!/usr/bin/env python3
"""Check that Silver Birch preserves canonical routes and feed entry identities."""
import json
import sys
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree


def sitemap(site):
    root = ElementTree.parse(site / 'sitemap.xml')
    return {urlsplit(node.text).path for node in root.findall('./{*}url/{*}loc')}


def json_entries(site):
    items = json.loads((site / 'feed.json').read_text())['items']
    return [(item['id'], item['url']) for item in items]


def rss_entries(site):
    root = ElementTree.parse(site / 'feed.xml')
    return [(item.findtext('guid'), item.findtext('link')) for item in root.findall('./channel/item')]


def main():
    legacy, birch = map(Path, sys.argv[1:])
    legacy_routes, birch_routes = sitemap(legacy), sitemap(birch)
    missing = legacy_routes - birch_routes
    added = birch_routes - legacy_routes
    if missing or added:
        raise SystemExit(f'Sitemap mismatch. Missing: {sorted(missing)}. Added: {sorted(added)}.')
    for filename, entries in [('feed.json', json_entries), ('feed.xml', rss_entries)]:
        before, after = entries(legacy), entries(birch)
        if not before or before != after:
            raise SystemExit(f'{filename} entries changed or are empty. Legacy: {len(before)}. Silver Birch: {len(after)}.')
    print(f'Silver Birch preserves {len(legacy_routes)} canonical URLs and both home feeds.')


if __name__ == '__main__':
    main()
