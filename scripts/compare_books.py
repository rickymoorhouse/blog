import json, re, glob, os

with open('/Users/rickymoorhouse/blog/data/books.json') as f:
    data = json.load(f)

def norm(t):
    t = t.lower()
    t = re.sub(r'[^\w\s]', '', t)
    return re.sub(r'\s+', ' ', t).strip()

json_norm = {}
for b in data['books']:
    json_norm[norm(b['title'])] = b

def parse_entries(path):
    entries = []
    with open(path) as f:
        for line in f.readlines():
            line = line.strip()
            if not line.startswith('-'):
                continue
            line = line.lstrip('-').strip()
            if line:
                entries.append(line)
    return entries

def extract_title(entry):
    title_part = entry.split(' - ')[0].strip()
    title_part = re.sub(r'\s*\(.*\)', '', title_part)
    title_part = title_part.split(':')[0].strip()
    title_part = title_part.split('#')[0].strip()
    return title_part.lower()

for path in sorted(glob.glob('/Users/rickymoorhouse/blog/content/reading/*.md')):
    if path.endswith('_index.md'):
        continue
    year = os.path.basename(path)[:4]
    for e in parse_entries(path):
        t = norm(extract_title(e))
        if t in json_norm:
            print(f"[OK] {year}: {e}")
        else:
            print(f"[MISSING] {year}: {e}")
