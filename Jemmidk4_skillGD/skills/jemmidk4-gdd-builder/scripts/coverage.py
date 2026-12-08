#!/usr/bin/env python3
"""Coverage check: every fact the teardown extracted must appear in the filled GDD.

usage: coverage.py <inventory.json> <"[Game] GDD" folder> [--json out.json]

inventory.json
{
  "game": "Parking Loop",
  "categories": [
    {"name": "boosters", "file": "Core Gameplay", "sheet": "Booster", "cols": ["A"], "start_row": 3,
     "items": ["Extra Capacity", "Shuffle", {"name": "Merge", "skip": "dead config, listed in note"}]},
    {"name": "features", "file_per_item": "Feature & Liveops/* - {item}.xlsx",
     "items": ["Golden Pass", "Bloom Race"]}
  ]
}
- An item is found when its name (case-insensitive) appears in one of `cols` from `start_row` down
  (or anywhere in the sheet when cols is omitted). Use `match` to give a different text to look for.
- An item with "skip" is not searched; the reason is printed so it reaches the user.
- Exit code 1 while anything is missing or template sample text is left.
"""
import sys, json, glob, os, re
import openpyxl

SAMPLES = ['Battle Pass', 'Screen 1', 'Screen ...', 'com.your.game', 'your_game_premium_pack', 'your_game_remove_ads',
           'package của game', 'pack id', 'tên gói', 'Ở đây sẽ có flow', 'Ở đây có flow', 'viết theo định dạng hour',
           'Premium Pack', 'Unlocks premium coins', 'Get 1000 coins', 'TODO']


def norm(s):
    return re.sub(r'\s+', ' ', str(s)).strip().lower()


def find_book(root, name):
    hits = [p for p in glob.glob(os.path.join(glob.escape(root), '**', '*.xlsx'), recursive=True)
            if os.path.basename(p).endswith(f'] {name}.xlsx') or os.path.basename(p) == f'{name}.xlsx']
    return hits[0] if hits else None


def column_text(ws, cols, start):
    out = []
    for row in ws.iter_rows(min_row=start):
        for c in row:
            if c.value is None:
                continue
            if cols and c.column_letter not in cols:
                continue
            v = c.value
            if isinstance(v, float) and v.is_integer(): v = int(v)
            out.append(norm(v))
    return out


def main():
    inv = json.load(open(sys.argv[1])); root = sys.argv[2]
    report, bad = [], 0
    cache = {}
    for cat in inv['categories']:
        items = cat['items']; miss, skipped, found = [], [], 0
        if 'file_per_item' in cat:
            for it in items:
                name = it if isinstance(it, str) else it['name']
                if isinstance(it, dict) and it.get('skip'):
                    skipped.append((name, it['skip'])); continue
                pat = os.path.join(glob.escape(root), '**', cat['file_per_item'].replace('{item}', glob.escape(name)))
                (found := found + 1) if glob.glob(pat, recursive=True) else miss.append(name)
        else:
            path = find_book(root, cat['file'])
            if not path:
                report.append((cat['name'], len(items), 0, ['<workbook missing: ' + cat['file'] + '>'], [])); bad += 1; continue
            if path not in cache:
                cache[path] = openpyxl.load_workbook(path, read_only=False)
            ws = cache[path][cat['sheet']]
            text = column_text(ws, cat.get('cols'), cat.get('start_row', 1))
            for it in items:
                name = it if isinstance(it, str) else it['name']
                if isinstance(it, dict) and it.get('skip'):
                    skipped.append((name, it['skip'])); continue
                key = norm(it.get('match', name) if isinstance(it, dict) else name)
                if (key in text) if cat.get('exact') else any(key in t for t in text):
                    found += 1
                else:
                    miss.append(name)
        bad += len(miss)
        report.append((cat['name'], len(items), found, miss, skipped))

    leftovers = []
    for p in glob.glob(os.path.join(glob.escape(root), '**', '*.xlsx'), recursive=True):
        wb = cache.get(p) or openpyxl.load_workbook(p)
        for ws in wb.worksheets:
            for row in ws.iter_rows():
                for c in row:
                    if isinstance(c.value, str) and any(s == c.value.strip() or (len(s) > 12 and norm(s) in norm(c.value)) for s in SAMPLES):
                        leftovers.append(f'{os.path.basename(p)} / {ws.title}!{c.coordinate}: {c.value[:60]!r}')
    bad += len(leftovers)

    w = max(len(r[0]) for r in report)
    print(f"{'category'.ljust(w)}  found/expected  missing")
    for name, n, f, miss, sk in report:
        print(f"{name.ljust(w)}  {f:>5}/{n - len(sk):<8}  {', '.join(miss[:12])}{' …' if len(miss) > 12 else ''}")
        for s, why in sk:
            print(f"{' ' * w}  skipped: {s} — {why}")
    if leftovers:
        print('\nTemplate sample text still present:'); print('\n'.join('  ' + x for x in leftovers[:40]))
    total = sum(r[1] - len(r[4]) for r in report); got = sum(r[2] for r in report)
    print(f'\nCOVERAGE {got}/{total} = {100 * got / max(1, total):.1f}%  · leftovers {len(leftovers)}  → {"DONE" if bad == 0 else "KEEP FILLING"}')
    if '--json' in sys.argv:
        json.dump({'report': report, 'leftovers': leftovers, 'coverage': got / max(1, total)}, open(sys.argv[sys.argv.index('--json') + 1], 'w'), ensure_ascii=False, indent=1)
    sys.exit(0 if bad == 0 else 1)


if __name__ == '__main__':
    main()
