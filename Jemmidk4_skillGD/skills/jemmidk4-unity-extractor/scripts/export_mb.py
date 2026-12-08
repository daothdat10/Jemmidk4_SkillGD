#!/usr/bin/env python3
"""Export MonoBehaviour objects of chosen classes: raw bytes always, JSON when type trees can be generated.

    py -3 export_mb.py <Data dir> --index <out>/mb_index.json --class SoLevelData --class SoLevelsData --out <out>/export
    py -3 export_mb.py <Data dir> --index ... --class SoLevelData --out ... --dll <dump>/dll --unity-version 6000.3.21f1

Output:
  <out>/raw/<Class>/<name>__<path_id>.bin      raw serialized bytes (always)
  <out>/json/<Class>/<name>__<path_id>.json    typetree dump (only with --dll and when UnityPy can build the tree)
  <out>/index.json                             one row per object: class, name, file, path_id, size, json ok/fail

--dll needs the dummy DLLs from Il2CppInspectorRedux (-d) or Il2CppDumper (DummyDll/), plus TypeTreeGeneratorAPI:
    uv pip install UnityPy TypeTreeGeneratorAPI
Known limit: classes that use [SerializeReference] (managed references) fail with "Failed to get ref type node";
for those fall back to sniff.py + a hand parser (see reference/serialization.md).
"""
import argparse, json, os, re
import UnityPy


def safe(s): return re.sub(r"[^A-Za-z0-9_\-]", "_", s) or "unnamed"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data_dir"); ap.add_argument("--index", required=True); ap.add_argument("--class", dest="classes", action="append", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--dll"); ap.add_argument("--unity-version")
    a = ap.parse_args()
    rows = json.load(open(a.index))
    want = {r["file"]: [] for r in rows}
    for r in rows:
        if r["script"].split(".")[-1] in a.classes or r["script"] in a.classes: want[r["file"]].append(r)
    gen = None
    if a.dll:
        from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator
        gen = TypeTreeGenerator(a.unity_version); gen.load_local_dll_folder(a.dll)
    index = []; ok = fail = 0
    for f, rs in want.items():
        if not rs: continue
        env = UnityPy.load(os.path.join(a.data_dir, f))
        if gen: env.typetree_generator = gen
        objs = {o.path_id: o for o in env.objects}
        for r in rs:
            o = objs[r["path_id"]]; cls = r["script"].split(".")[-1]; fn = f"{safe(r['name'])}__{r['path_id']}"
            rd = os.path.join(a.out, "raw", cls); os.makedirs(rd, exist_ok=True)
            raw = o.get_raw_data(); open(os.path.join(rd, fn + ".bin"), "wb").write(raw)
            row = dict(cls=cls, name=r["name"], file=f, path_id=r["path_id"], size=len(raw), raw=os.path.join("raw", cls, fn + ".bin"), json=None, error=None)
            if gen:
                try:
                    d = o.read_typetree(); jd = os.path.join(a.out, "json", cls); os.makedirs(jd, exist_ok=True)
                    json.dump(d, open(os.path.join(jd, fn + ".json"), "w"), indent=0, default=str); row["json"] = os.path.join("json", cls, fn + ".json"); ok += 1
                except Exception as e:
                    row["error"] = str(e)[:120]; fail += 1
            index.append(row)
    json.dump(index, open(os.path.join(a.out, "index.json"), "w"), indent=1)
    by = {}
    for r in index: by.setdefault(r["cls"], []).append(r)
    for cls, rs in by.items():
        sz = sorted(r["size"] for r in rs)
        print(f"{cls}: {len(rs)} objects, size min/med/max {sz[0]}/{sz[len(sz)//2]}/{sz[-1]}")
    if gen: print(f"typetree json: {ok} ok, {fail} failed" + (" -> use sniff.py on a small .bin and write a hand parser" if fail else ""))
    print("wrote", os.path.join(a.out, "index.json"))


if __name__ == "__main__":
    main()
