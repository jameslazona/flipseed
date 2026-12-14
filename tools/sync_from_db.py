"""Update the FLIPSEED student website from the copy FLIPSEED keeps in its artifact database.
Usage: python3 tools/sync_from_db.py <site-meta file> <acts file> [<acts file> ...]

The files are what db_list (as_file) saved for the "site" and "acts" collections.
FLIPSEED writes them each time James saves, so the website needs no copy of the big page.
This writes activities/<code>.json and activities/journey.json, removes activities that are
no longer published, and puts James's settings (classes, sounds, tracking address) into index.html.
The app code in index.html is left alone: Claude updates it when the code changes."""
import json, os, re, sys

def rows(path):
    """Read a db_list file: one JSON object per line, or one JSON document holding a list."""
    text = open(path, encoding='utf-8').read().strip()
    out = []
    try:
        obj = json.loads(text)
        items = obj if isinstance(obj, list) else (obj.get('docs') or obj.get('documents') or [obj])
        out.extend(items)
    except json.JSONDecodeError:
        for line in text.splitlines():
            line = line.strip()
            if line.startswith('{'):
                out.append(json.loads(line))
    docs = {}
    for r in out:
        if not isinstance(r, dict): continue
        rid = r.get('id') or (r.get('path') or '').split('/')[-1]
        data = r.get('data')
        if isinstance(data, str):
            data = json.loads(data)
        if rid and isinstance(data, dict):
            docs[rid] = data
    return docs

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
meta = rows(sys.argv[1]).get('meta')
if not meta:
    sys.exit('No site/meta document found: open FLIPSEED once as the teacher so it can fill the database.')
acts = {}
for f in sys.argv[2:]:
    acts.update(rows(f))

act_dir = os.path.join(root, 'activities'); os.makedirs(act_dir, exist_ok=True)
keep, missing = {'journey.json'}, []
for code, info in (meta.get('acts') or {}).items():
    code = str(code).lower()
    if not re.fullmatch(r'[a-z0-9]{3,8}', code): continue
    parts = [acts.get('%s_%d' % (code, i)) for i in range(int(info.get('n', 1)))]
    if any(p is None or p.get('h') != info.get('h') for p in parts):
        missing.append(code)
        if os.path.exists(os.path.join(act_dir, code + '.json')): keep.add(code + '.json')   # keep the old copy rather than lose it
        continue
    a = json.loads(''.join(p['s'] for p in parts))
    body = json.dumps(a, ensure_ascii=False, separators=(',', ':'))
    path = os.path.join(act_dir, code + '.json'); keep.add(code + '.json')
    if not os.path.exists(path) or open(path, encoding='utf-8').read() != body:
        open(path, 'w', encoding='utf-8').write(body)

settings = meta.get('settings') or {}
pub = {str(c).lower() for c in (meta.get('acts') or {})}
missions = [m for m in settings.get('jmeta') or [] if str(m.get('code', '')).lower() in pub]
body = json.dumps({'missions': missions}, ensure_ascii=False, separators=(',', ':'))
jpath = os.path.join(act_dir, 'journey.json')
if not os.path.exists(jpath) or open(jpath, encoding='utf-8').read() != body:
    open(jpath, 'w', encoding='utf-8').write(body)
for f in os.listdir(act_dir):
    if f.endswith('.json') and f not in keep:
        os.remove(os.path.join(act_dir, f))

# James's settings into the page (the page has no activities; links point at the website)
ipath = os.path.join(root, 'index.html')
html = open(ipath, encoding='utf-8').read()
m = re.search(r'(<script id="fs-data" type="application/json">)(.*?)(</script>)', html, re.S)
data = json.loads(m.group(2))
data['settings'] = dict(settings, link=(data.get('settings') or {}).get('link') or 'https://jameslazona.github.io/flipseed/')
data['activities'] = []; data['site'] = True
js = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
new = html[:m.start(2)] + js + html[m.end(2):]
if new != html:
    open(ipath, 'w', encoding='utf-8').write(new)
print('published:', len(pub), '| missions on the map:', len(missions), '| not ready yet:', missing or 'none')
