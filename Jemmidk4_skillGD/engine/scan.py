"""Stage 2 (Unity): walk every serialized file / bundle, inventory classes, TextAssets and named assets.
Handles player data (globalgamemanagers, sharedassets*), data.unity3d, Addressables / custom bundles."""
import collections, json, os, re, struct, time

from . import log, progress

NAME_TYPES = {"Texture2D": "texture", "Sprite": "sprite", "AudioClip": "audio", "AnimationClip": "animation",
              "GameObject": "gameobject", "Font": "font", "Material": "material", "Shader": "shader", "Mesh": "mesh",
              "AnimatorController": "animator", "ParticleSystem": "particle", "VideoClip": "video"}
SKIP_NAME = re.compile(r"^(unity|default|builtin|sprites-default)", re.I)


def is_unity_file(path):
    try:
        with open(path, "rb") as f:
            h = f.read(16)
    except OSError:
        return False
    if h[:7] in (b"UnityFS", b"UnityWe", b"UnityRa", b"UnityAr"):
        return True
    return False


def candidate_files(ext):
    out = []
    for root, _, files in os.walk(ext):
        for fn in files:
            p = os.path.join(root, fn)
            low = fn.lower()
            if low.endswith((".resource", ".ress", ".dat", ".so", ".png", ".jpg", ".ogg", ".mp3", ".wav", ".mp4", ".ttf", ".otf", ".js", ".dex", ".json", ".xml", ".txt", ".atlas", ".html", ".css")):
                continue
            rel = os.path.relpath(p, ext).replace("\\", "/")
            in_data = "/bin/data/" in ("/" + rel.lower())
            plain = low.startswith(("globalgamemanagers", "sharedassets", "level", "resources.assets", "data.unity3d")) or re.fullmatch(r"[0-9a-f]{32}", low)
            if (in_data and plain) or is_unity_file(p):
                out.append(p)
    return sorted(out, key=lambda p: (0 if "bin/Data" in p.replace("\\", "/") else 1, p))


def safe(s):
    return re.sub(r"[^A-Za-z0-9_\-.]", "_", str(s))[:80] or "unnamed"


def scan(ext, out_dir, max_text=3_000_000):
    import UnityPy
    os.makedirs(out_dir, exist_ok=True)
    tdir = os.path.join(out_dir, "textassets"); os.makedirs(tdir, exist_ok=True)
    files = candidate_files(ext)
    log(f"Quét {len(files)} file Unity …")
    res = dict(files=[], types={}, classes=[], mb_by_class={}, textassets=[], names={v: [] for v in NAME_TYPES.values()},
               unity_version="", scenes=[])
    types = collections.Counter(); classes = {}; mb = {}
    for i, fp in enumerate(files):
        rel = os.path.relpath(fp, ext).replace("\\", "/")
        progress(10 + 25 * i / max(1, len(files)), f"quét {os.path.basename(fp)}")
        rec = dict(file=rel, size=os.path.getsize(fp), objects=0, error=None)
        t0 = time.time()
        try:
            env = UnityPy.load(fp)
            ver = getattr(env.file, "version_engine", None) or getattr(env.file, "unity_version", None)
            if ver and not res["unity_version"] and re.match(r"\d", str(ver)):
                res["unity_version"] = str(ver)
            objs = list(env.objects)
            rec["objects"] = len(objs)
            scripts = {}
            for o in objs:
                types[o.type.name] += 1
                if o.type.name == "MonoScript":
                    try:
                        d = o.read(); scripts[(o.assets_file.name, o.path_id)] = (d.m_ClassName, d.m_Namespace, d.m_AssemblyName)
                        full = f"{d.m_Namespace}.{d.m_ClassName}" if d.m_Namespace else d.m_ClassName
                        classes[full] = dict(name=d.m_ClassName, ns=d.m_Namespace, asm=d.m_AssemblyName)
                    except Exception:
                        pass
            pcache = {}
            for o in objs:
                tn = o.type.name
                if tn == "MonoBehaviour":
                    cls, mname, size = "?", "", 0
                    try:
                        raw = o.get_raw_data(); size = len(raw)
                        try:
                            d = o.read(check_read=False); mname = getattr(d, "m_Name", "") or ""
                            s = d.m_Script; key = (o.assets_file.name, getattr(s, "file_id", 0), s.path_id)
                            if key not in pcache:
                                try:
                                    ms = s.read(); pcache[key] = (ms.m_ClassName, ms.m_Namespace, ms.m_AssemblyName)
                                except Exception:
                                    pcache[key] = scripts.get((o.assets_file.name, s.path_id))
                            sc = pcache[key]
                        except Exception:
                            fid, pid = struct.unpack_from("<iq", raw, 16)
                            ln = struct.unpack_from("<i", raw, 28)[0]
                            mname = raw[32:32 + ln].decode("utf8", "replace") if 0 <= ln < 512 else ""
                            sc = scripts.get((o.assets_file.name, pid))
                        if sc:
                            cls = f"{sc[1]}.{sc[0]}" if sc[1] else sc[0]
                            asm = sc[2]
                        else:
                            asm = "?"
                    except Exception:
                        asm = "?"
                    m = mb.setdefault(cls, dict(count=0, bytes=0, examples=[], asm=asm, files=[]))
                    m["count"] += 1; m["bytes"] += size
                    if mname and len(m["examples"]) < 6 and mname not in m["examples"]:
                        m["examples"].append(mname)
                    if rel not in m["files"] and len(m["files"]) < 6:
                        m["files"].append(rel)
                elif tn == "TextAsset":
                    try:
                        d = o.read(); name = d.m_Name or f"text_{o.path_id}"
                        body = d.m_Script
                        if isinstance(body, str):
                            body = body.encode("utf8", "surrogateescape")
                        ent = dict(file=rel, path_id=o.path_id, name=name, size=len(body), saved=None)
                        if len(body) <= max_text:
                            fn = f"{safe(name)}__{o.path_id}.txt"
                            with open(os.path.join(tdir, fn), "wb") as f:
                                f.write(body)
                            ent["saved"] = os.path.join("textassets", fn)
                        res["textassets"].append(ent)
                    except Exception as e:
                        res["textassets"].append(dict(file=rel, path_id=o.path_id, name="ERR " + str(e)[:50], size=-1, saved=None))
                elif tn in NAME_TYPES and len(res["names"][NAME_TYPES[tn]]) < 6000:
                    try:
                        nm = o.peek_name() if hasattr(o, "peek_name") else o.read(check_read=False).m_Name
                        if nm and not SKIP_NAME.match(nm):
                            res["names"][NAME_TYPES[tn]].append(nm)
                    except Exception:
                        pass
            log(f"  {rel}: {len(objs)} object ({time.time() - t0:.1f}s)")
        except Exception as e:
            rec["error"] = str(e)[:160]
            log(f"  ! {rel}: {rec['error']}")
        res["files"].append(rec)
    # scenes (level0..N files in Data)
    res["scenes"] = sorted({os.path.basename(f["file"]) for f in res["files"] if re.fullmatch(r"level\d+", os.path.basename(f["file"]), re.I)},
                           key=lambda s: int(re.sub(r"\D", "", s) or 0))
    for k in res["names"]:
        res["names"][k] = sorted(set(res["names"][k]))
    res["types"] = dict(types.most_common())
    res["classes"] = sorted(classes.values(), key=lambda c: (c["asm"], c["name"]))
    res["mb_by_class"] = dict(sorted(mb.items(), key=lambda kv: -kv[1]["bytes"]))
    json.dump(res, open(os.path.join(out_dir, "scan.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    game = [c for c in res["classes"] if str(c["asm"]).startswith("Assembly-CSharp")]
    log(f"Kết quả: {sum(types.values()):,} object · {len(game)} class game · {len(res['textassets'])} TextAsset · "
        f"{len(res['names']['sprite'])} sprite · {len(res['names']['audio'])} audio")
    return res
