#!/usr/bin/env python3
"""Inventory a Unity player's serialized data without type trees (IL2CPP builds).

    py -3 inventory.py <extracted/assets/bin/Data> --out ./teardown [--bundles <extracted/assets/aa>]

Writes <out>/inventory.json and <out>/mb_index.json, prints:
  * object counts per Unity type, TextAssets (name/size), Addressables bundle contents
  * every MonoScript class in the game assembly (Assembly-CSharp*) -> where gameplay data classes hide
  * MonoBehaviours grouped by script class with count, total bytes, example m_Name values
    (resolved by parsing the 28-byte header + name even when read() fails with
     "Expected to read N bytes" - that error just means no type tree, which is normal for IL2CPP)

The biggest MonoBehaviour class by total bytes with level-like names IS the level data in most games.
Requires: uv pip install UnityPy
"""
import argparse, collections, json, os, struct, sys
import UnityPy


def load_all(data_dir):
    files = [f for f in os.listdir(data_dir) if os.path.isfile(os.path.join(data_dir, f))
             and (f.startswith(("sharedassets", "level", "resources", "globalgamemanagers")) and not f.endswith((".resource", ".resS")) or len(f) == 32)]
    envs = {}
    for f in files:
        try:
            envs[f] = UnityPy.load(os.path.join(data_dir, f))
        except Exception as e:
            print("skip", f, e)
    return envs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data_dir"); ap.add_argument("--out", required=True); ap.add_argument("--bundles")
    ap.add_argument("--top", type=int, default=60)
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    envs = load_all(a.data_dir)
    types = collections.Counter(); text_assets = []; scripts = {}; game_classes = set()
    for f, env in envs.items():
        for o in env.objects:
            types[o.type.name] += 1
            if o.type.name == "MonoScript":
                d = o.read(); scripts[(f, o.path_id)] = (d.m_ClassName, d.m_Namespace, d.m_AssemblyName)
                if d.m_AssemblyName.startswith("Assembly-CSharp"):
                    game_classes.add(f"{d.m_Namespace}.{d.m_ClassName}" if d.m_Namespace else d.m_ClassName)
            elif o.type.name == "TextAsset":
                try:
                    d = o.read(); text_assets.append(dict(file=f, path_id=o.path_id, name=d.m_Name, size=len(d.m_Script)))
                except Exception as e:
                    text_assets.append(dict(file=f, path_id=o.path_id, name="ERR " + str(e)[:60], size=-1))

    def resolve(sf, fid, pid):
        fname = os.path.basename(sf.name) if fid == 0 else os.path.basename(sf.externals[fid - 1].path)
        return scripts.get((fname, pid))

    rows = []
    for f, env in envs.items():
        for o in env.objects:
            if o.type.name != "MonoBehaviour": continue
            raw = o.get_raw_data()
            try:
                d = o.read(check_read=False); fid, pid, name = d.m_Script.m_FileID, d.m_Script.m_PathID, d.m_Name
            except Exception:
                fid, pid = struct.unpack_from("<iq", raw, 16); ln = struct.unpack_from("<i", raw, 28)[0]
                name = raw[32:32 + ln].decode("utf8", "replace") if 0 <= ln < 512 else ""
            sc = resolve(o.assets_file, fid, pid)
            rows.append(dict(file=f, path_id=o.path_id, size=len(raw), name=name,
                             script=(f"{sc[1]}.{sc[0]}" if sc and sc[1] else (sc[0] if sc else "?")), asm=sc[2] if sc else "?"))
    json.dump(rows, open(os.path.join(a.out, "mb_index.json"), "w"), indent=0)

    by_cls = collections.defaultdict(lambda: dict(count=0, bytes=0, examples=[], asm=""))
    for r in rows:
        c = by_cls[r["script"]]; c["count"] += 1; c["bytes"] += r["size"]; c["asm"] = r["asm"]
        if r["name"] and len(c["examples"]) < 5 and r["name"] not in c["examples"]: c["examples"].append(r["name"])

    bundles = {}
    if a.bundles and os.path.isdir(a.bundles):
        for root, _, files in os.walk(a.bundles):
            for f in files:
                if not f.endswith(".bundle"): continue
                try:
                    env = UnityPy.load(os.path.join(root, f)); cnt = collections.Counter(o.type.name for o in env.objects); names = []
                    for o in env.objects:
                        if o.type.name in ("Texture2D", "TextAsset", "GameObject", "Mesh", "MonoBehaviour"):
                            try: names.append(o.read(check_read=False).m_Name)
                            except Exception: pass
                    bundles[f] = dict(types=dict(cnt), names=sorted(set(n for n in names if n))[:40])
                except Exception as e:
                    bundles[f] = dict(error=str(e))

    inv = dict(types=dict(types.most_common()), text_assets=sorted(text_assets, key=lambda t: -t["size"]),
               game_classes=sorted(game_classes), monobehaviours_by_class=dict(sorted(by_cls.items(), key=lambda kv: -kv[1]["bytes"])), bundles=bundles)
    json.dump(inv, open(os.path.join(a.out, "inventory.json"), "w"), indent=1)

    print("== object types =="); print(", ".join(f"{k}:{v}" for k, v in types.most_common(25)))
    print(f"\n== TextAssets ({len(text_assets)}) =="); [print(f"  {t['size']:>9,d}  {t['name']}") for t in inv["text_assets"][:25]]
    print(f"\n== game assembly classes ({len(game_classes)}) =="); print("  " + "\n  ".join(sorted(game_classes)))
    print(f"\n== MonoBehaviours by class (top {a.top} by bytes; game assembly marked *) ==")
    for k, v in list(inv["monobehaviours_by_class"].items())[:a.top]:
        star = "*" if v["asm"].startswith("Assembly-CSharp") else " "
        print(f" {star}{v['count']:6d} {v['bytes']:12,d}  {k}  {v['examples']}")
    if bundles:
        print("\n== Addressables bundles ==")
        for k, v in bundles.items(): print(f"  {k}: {v.get('types')} {v.get('names', [])[:8]}")
    print(f"\nwrote {a.out}/inventory.json and mb_index.json")
    print("next: py -3 export_mb.py", a.data_dir, "--index", os.path.join(a.out, "mb_index.json"), "--class <ClassName> --out", os.path.join(a.out, "export"))


if __name__ == "__main__":
    main()
