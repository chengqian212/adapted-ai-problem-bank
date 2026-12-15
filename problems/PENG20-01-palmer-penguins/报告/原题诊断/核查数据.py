from pathlib import Path
import urllib.request, hashlib, json, csv, io, collections

p = Path(__file__).parent / '核查证据'
p.mkdir(exist_ok=True)
base = 'https://raw.githubusercontent.com/allisonhorst/palmerpenguins/'
try:
    commit = json.loads(urllib.request.urlopen('https://api.github.com/repos/allisonhorst/palmerpenguins/commits/main', timeout=30).read())
    sha = commit['sha']
    (p / 'repo_commit.json').write_text(json.dumps(commit, ensure_ascii=False, indent=2), encoding='utf-8')
except Exception as exc:
    sha = 'main'
    (p / '版本限制.txt').write_text('GitHub commit API unavailable: ' + str(exc) + '\nDownloaded from main; file SHA256 identifies the inspected bytes. Commit remains unverified.', encoding='utf-8')
paths = {'penguins.csv': 'inst/extdata/penguins.csv', 'penguins_raw.csv': 'inst/extdata/penguins_raw.csv', 'DESCRIPTION.txt': 'DESCRIPTION', 'LICENSE.md': 'LICENSE.md'}
manifest = []
for name, remote in paths.items():
    url = base + sha + '/' + remote
    b = urllib.request.urlopen(url, timeout=30).read()
    (p / name).write_bytes(b)
    manifest.append(dict(file=name, url=url, sha256=hashlib.sha256(b).hexdigest(), bytes=len(b)))
(p / '来源清单.json').write_text(json.dumps({'checked_date': '2026-12-14', 'commit': sha, 'files': manifest}, ensure_ascii=False, indent=2), encoding='utf-8')
rows = list(csv.DictReader(io.StringIO((p / 'penguins.csv').read_text(encoding='utf-8-sig'))))
feats = ['bill_length_mm', 'bill_depth_mm', 'flipper_length_mm', 'body_mass_g']
valid = [r for r in rows if all(r[k] not in ('', 'NA') for k in feats)]
keys = collections.defaultdict(set)
for r in valid:
    keys[tuple(r[k] for k in feats)].add(r['species'])
stats = {'rows': len(rows), 'columns': list(rows[0]), 'species': dict(collections.Counter(r['species'] for r in rows)), 'missing': {k: sum(r[k] in ('', 'NA') for r in rows) for k in rows[0]}, 'complete_four_measurements': len(valid), 'complete_species': dict(collections.Counter(r['species'] for r in valid)), 'island_species': {i: dict(collections.Counter(r['species'] for r in rows if r['island'] == i)) for i in sorted(set(r['island'] for r in rows))}, 'four_feature_keys': len(keys), 'conflicting_four_feature_keys': sum(len(v) > 1 for v in keys.values())}
(p / '数据核查统计.json').write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({'commit': sha, 'stats': stats}, ensure_ascii=False, indent=2))
