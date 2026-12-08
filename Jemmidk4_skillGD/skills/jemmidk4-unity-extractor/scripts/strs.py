#!/usr/bin/env python3
"""Grep identifier-like strings out of a binary (global-metadata.dat, libil2cpp.so, .assets).

    py -3 strs.py global-metadata.dat "level|voxel|target"            # type/method/field names containing the words
    py -3 strs.py global-metadata.dat "grid|visib" --fields           # only lowercase/underscore-start names (fields, params)
    py -3 strs.py libil2cpp.so "https?://|\\.json" --min 8              # URLs, file names

global-metadata.dat holds every class, method, field and parameter name of an IL2CPP build even when
Il2CppDumper cannot parse the file (e.g. metadata version 39, Unity 6.3). Names are unordered, so use
this to learn vocabulary (what mechanics/systems exist), then confirm structure with a real dump.
"""
import argparse, re, sys

ap = argparse.ArgumentParser(); ap.add_argument("file"); ap.add_argument("pattern"); ap.add_argument("--min", type=int, default=4)
ap.add_argument("--fields", action="store_true", help="only identifiers starting lowercase or with _ (fields/params)")
ap.add_argument("--max", type=int, default=400)
ap.add_argument("--maxlen", type=int, default=48, help="drop identifiers longer than this (SDK const-folded blobs like 'purchaseTokenpushToken...' are 60+ chars)")
a = ap.parse_args()
data = open(a.file, "rb").read()
ident = re.compile(rb"[A-Za-z_<][A-Za-z0-9_.<>`]{%d,200}" % (a.min - 1))
kw = re.compile(a.pattern.encode(), re.I)
seen = set(); out = []
for m in ident.finditer(data):
    s = m.group()
    if s in seen or len(s) > a.maxlen or not kw.search(s): continue
    seen.add(s)
    if a.fields and not (s[:1].islower() or s.startswith(b"_")): continue
    out.append(s.decode("utf8", "replace"))
out.sort(key=str.lower)
print("\n".join(out[:a.max]))
if len(out) > a.max: print(f"... {len(out) - a.max} more (raise --max or tighten the pattern)", file=sys.stderr)
