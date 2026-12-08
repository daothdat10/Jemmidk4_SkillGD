#!/usr/bin/env python3
"""Survey and export AssetBundles (Addressables, YooAsset, custom) one file at a time.

    py -3 bundles.py <dir with .bundle files> --out <out>/bundles [--decrypt auto] [--unity-version 2022.3.62f3]
    py -3 bundles.py <dir> --out ... --export --classes Block,Command,LevelConfig     # also dump those MonoBehaviours to JSON
    py -3 bundles.py <dir> --out ... --textassets                                    # dump every TextAsset (json/csv/bytes)

Writes <out>/bundles.jsonl (one row per bundle: types, MonoBehaviour class tally, GameObject/TextAsset
names, error) and <out>/summary.txt (coverage, class frequency across all bundles). Each bundle is loaded in
its own UnityPy Environment and read through env.objects (env.container is unreliable), so a failure in one
file never poisons the rest. Coverage = rows without error / total; put that number in the report.

--decrypt auto : if a file does not start with UnityFS/UnityWeb/UnityRaw, derive a single-byte or short
                 repeating XOR key from the expected header and decode to <out>/decrypted/ before loading.
--pattern      : glob for bundle files (default *.bundle; use "*" for extension-less files)
"""
import argparse, collections, glob, io, json, os, re, sys
import UnityPy

MAGICS = (b"UnityFS", b"UnityWeb", b"UnityRaw", b"UnityArchive")


def try_decrypt(data):
    """Return (decoded_bytes, description) or (None, reason)."""
    if data[:7] in (m[:7] for m in MAGICS) or data.startswith(MAGICS):
        return data, "plain"
    target = b"UnityFS\x00"
    for klen in (1, 2, 4, 8, 16):
        key = bytes(data[i] ^ target[i] for i in range(klen))
        if all(data[i] ^ key[i % klen] == target[i] for i in range(8)):
            out = bytes(b ^ key[i % klen] for i, b in enumerate(data))
            return out, f"xor key {key.hex()} (len {klen})"
    return None, "unknown encryption (no XOR key reproduces UnityFS header)"


def load_env(path, data, unity_version):
    if unity_version:
        # header-scrubbed bundles ("No valid Unity version found"): UnityPy reads this module-level fallback
        UnityPy.config.FALLBACK_UNITY_VERSION = unity_version
    env = UnityPy.Environment()
    env.load_file(io.BytesIO(data), name=path) if hasattr(env, "load_file") else env.load(data)
    return env


def script_name(o):
    try:
        d = o.read(check_read=False); s = d.m_Script.read(); return s.m_ClassName
    except Exception:
        return "?"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir"); ap.add_argument("--out", required=True); ap.add_argument("--pattern", default="*.bundle")
    ap.add_argument("--decrypt", choices=["no", "auto"], default="no"); ap.add_argument("--unity-version")
    ap.add_argument("--export", action="store_true", help="dump MonoBehaviours of --classes to JSON via typetree")
    ap.add_argument("--classes", default="", help="comma list of MonoBehaviour class names to export")
    ap.add_argument("--textassets", action="store_true", help="dump every TextAsset to <out>/textassets/")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    files = sorted(glob.glob(os.path.join(a.dir, "**", a.pattern), recursive=True))
    files = [f for f in files if os.path.isfile(f)]
    if a.limit: files = files[:a.limit]
    want = {c.strip() for c in a.classes.split(",") if c.strip()}
    rows = []; total_classes = collections.Counter(); ok = 0
    with open(os.path.join(a.out, "bundles.jsonl"), "w", encoding="utf8") as jl:
        for i, f in enumerate(files):
            row = dict(file=os.path.relpath(f, a.dir), size=os.path.getsize(f), error=None, decrypt=None, types={}, classes={}, gameobjects=[], textassets=[])
            try:
                data = open(f, "rb").read()
                if a.decrypt == "auto":
                    dec, how = try_decrypt(data); row["decrypt"] = how
                    if dec is None: raise RuntimeError(how)
                    if how != "plain":
                        dd = os.path.join(a.out, "decrypted"); os.makedirs(dd, exist_ok=True)
                        open(os.path.join(dd, os.path.basename(f)), "wb").write(dec); data = dec
                env = load_env(f, data, a.unity_version)
                types = collections.Counter(); classes = collections.Counter()
                for o in env.objects:
                    types[o.type.name] += 1
                    if o.type.name == "MonoBehaviour":
                        cls = script_name(o); classes[cls] += 1
                        if a.export and cls in want:
                            try:
                                d = o.read_typetree(); ed = os.path.join(a.out, "export", cls); os.makedirs(ed, exist_ok=True)
                                json.dump(d, open(os.path.join(ed, f"{re.sub(r'[^A-Za-z0-9_-]', '_', os.path.basename(f))}__{o.path_id}.json"), "w"), indent=0, default=str)
                            except Exception as e:
                                row.setdefault("export_errors", []).append(f"{cls}#{o.path_id}: {str(e)[:80]}")
                    elif o.type.name == "GameObject" and len(row["gameobjects"]) < 200:
                        try: row["gameobjects"].append(o.read(check_read=False).m_Name)
                        except Exception: pass
                    elif o.type.name == "TextAsset":
                        try:
                            d = o.read(); row["textassets"].append(dict(name=d.m_Name, size=len(d.m_Script)))
                            if a.textassets:
                                td = os.path.join(a.out, "textassets"); os.makedirs(td, exist_ok=True)
                                blob = d.m_Script if isinstance(d.m_Script, (bytes, bytearray)) else str(d.m_Script).encode("utf8", "replace")
                                open(os.path.join(td, re.sub(r"[^A-Za-z0-9_.-]", "_", d.m_Name) or f"ta_{o.path_id}"), "wb").write(blob)
                        except Exception as e:
                            row["textassets"].append(dict(name="ERR " + str(e)[:60], size=-1))
                row["types"] = dict(types); row["classes"] = dict(classes.most_common()); total_classes.update(classes); ok += 1
            except Exception as e:
                row["error"] = str(e)[:200]
            rows.append(row); jl.write(json.dumps(row) + "\n")
            if (i + 1) % 25 == 0: print(f"  {i + 1}/{len(files)} bundles, {ok} ok", file=sys.stderr)
    lines = [f"bundles: {len(files)}  decoded: {ok}  failed: {len(files) - ok}  coverage: {ok / max(1, len(files)):.1%}"]
    fails = collections.Counter(r["error"] for r in rows if r["error"])
    if fails: lines.append("failure reasons: " + "; ".join(f"{n}x {e}" for e, n in fails.most_common(5)))
    decs = collections.Counter(r["decrypt"] for r in rows if r["decrypt"]); lines.append("decrypt: " + str(dict(decs)))
    lines.append("\nMonoBehaviour classes across all bundles (count):")
    lines += [f"  {n:7d}  {c}" for c, n in total_classes.most_common(60)]
    lines.append("\nbundles by MonoBehaviour count (top 15):")
    lines += [f"  {sum(r['classes'].values()):6d}  {r['file']}  GOs={len(r['gameobjects'])}" for r in sorted(rows, key=lambda r: -sum(r["classes"].values()))[:15]]
    open(os.path.join(a.out, "summary.txt"), "w", encoding="utf8").write("\n".join(lines))
    print("\n".join(lines[:4])); print(f"wrote {a.out}/bundles.jsonl and summary.txt")
    print("next: pick the classes that define a level (commands, draggables, config), rerun with --export --classes A,B; join per-bundle counts to the play order and build levels_summary.csv")


if __name__ == "__main__":
    main()
