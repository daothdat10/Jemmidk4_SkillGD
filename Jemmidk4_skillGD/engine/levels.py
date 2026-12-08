"""Stage 5: find level data (TextAssets, loose asset files, MonoBehaviour typetrees), flatten to metrics, write levels_summary.csv."""
import collections, csv, json, os, re, statistics

from . import log, progress

LEVEL_NAME = re.compile(r"(?i)(level|lvl|stage|puzzle|board|chapter|wave|round|campaign|map)")
LEVEL_CLASS = re.compile(r"(?i)level|stage|puzzle|board|chapter|wave|map|campaign")
UI_CLASS = re.compile(r"(?i)popup|view|panel|button|hud|\bui|ui$|item$|controller|mediator|leaderboard|quest|banner|tooltip|indicator|manager|cheat|tutorial|animation|serialized|effect")
LEVEL_OBJECT = re.compile(r"(?i)^(level|lvl|stage|puzzle)[ _\-]?[a-z]{0,3}\d+([_\-][a-z]{0,2}\d+)?$")
LOOSE_EXT = (".json", ".csv", ".txt", ".bytes", ".xml", ".tmx", ".lua", ".tsv")


def natural_key(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", str(s))]


def parse_text(name, text):
    """-> list of (id, dict) records from a JSON / CSV document, [] when not tabular."""
    text = text.strip().lstrip("﻿")
    if not text:
        return []
    if text[0] in "[{":
        try:
            d = json.loads(text)
        except Exception:
            return []
        if isinstance(d, list):
            return [(i + 1, x if isinstance(x, dict) else {"value": x}) for i, x in enumerate(d)] if d and all(isinstance(x, (dict, list)) for x in d[:5]) else []
        if isinstance(d, dict):
            best = None
            for k, v in d.items():
                if isinstance(v, list) and len(v) >= 3 and all(isinstance(x, dict) for x in v[:5]):
                    if best is None or len(v) > len(best[1]):
                        best = (k, v)
            if best:
                return [(i + 1, x) for i, x in enumerate(best[1])]
            vals = list(d.values())
            if len(d) >= 3 and all(isinstance(v, dict) for v in vals[:5]):
                return [(k, v) for k, v in d.items()]
            return [(name, d)]
    if "," in text.split("\n", 1)[0] or "\t" in text.split("\n", 1)[0]:
        try:
            dialect = csv.Sniffer().sniff(text[:2000], delimiters=",;\t")
            rows = list(csv.DictReader(text.splitlines(), dialect=dialect))
            return [(i + 1, r) for i, r in enumerate(rows)] if len(rows) >= 3 else []
        except Exception:
            return []
    return []


def flatten(obj, prefix="", out=None, depth=0):
    """numeric / bool leaf -> value; list -> <k>_n (+ <k>_distinct, <k>_sum); dict -> recurse."""
    out = {} if out is None else out
    if depth > 4:
        return out
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k).startswith("m_"):          # Unity internals (m_Name, m_Script, m_GameObject ...)
                continue
            flatten(v, f"{prefix}{k}." if isinstance(v, dict) else f"{prefix}{k}", out, depth + 1)
    elif isinstance(obj, bool):
        out[prefix] = int(obj)
    elif isinstance(obj, (int, float)):
        out[prefix] = obj
    elif isinstance(obj, str):
        if re.fullmatch(r"-?\d+(\.\d+)?", obj.strip()):
            out[prefix] = float(obj)
    elif isinstance(obj, list):
        out[prefix + "_n"] = len(obj)
        if obj and all(isinstance(x, (int, float, str)) for x in obj):
            out[prefix + "_distinct"] = len({str(x) for x in obj})
            nums = [x for x in obj if isinstance(x, (int, float)) and not isinstance(x, bool)]
            if len(nums) == len(obj):
                out[prefix + "_sum"] = sum(nums)
        elif obj and all(isinstance(x, dict) for x in obj):
            keys = collections.Counter(k for x in obj[:50] for k, v in x.items() if isinstance(v, (int, float, str)) and not isinstance(v, bool))
            for k, c in keys.most_common(3):
                vals = {str(x.get(k)) for x in obj if k in x}
                out[f"{prefix}.{k}_distinct"] = len(vals)
    return out


# ------------------------------------------------------------------ record collection
def docs_from_textassets(scan, work):
    docs = []
    for t in (scan or {}).get("textassets", []):
        if t.get("saved") and LEVEL_NAME.search(t["name"]) and t["size"] > 20:
            try:
                docs.append((t["name"], open(os.path.join(work, t["saved"]), encoding="utf8", errors="replace").read(), "TextAsset"))
            except OSError:
                pass
    return docs


def docs_from_loose(ext):
    docs = []
    for root, _, files in os.walk(os.path.join(ext, "assets")):
        for fn in files:
            if not fn.lower().endswith(LOOSE_EXT):
                continue
            p = os.path.join(root, fn)
            rel = os.path.relpath(p, ext).replace("\\", "/")
            if LEVEL_NAME.search(rel) and 20 < os.path.getsize(p) < 8_000_000 and not re.search(r"(?i)(ad-viewer|node_modules|license|/lib/)", rel):
                try:
                    docs.append((os.path.splitext(fn)[0], open(p, encoding="utf8", errors="strict").read(), rel))
                except Exception:
                    pass
    return docs


def export_mb_levels(ext, info, scan, work, cap=4000):
    """MonoBehaviour level objects -> typetree dicts (bundles carry type trees; player data needs the IL2CPP generator)."""
    classes = [(k, v) for k, v in (scan or {}).get("mb_by_class", {}).items()
               if LEVEL_CLASS.search(k.split(".")[-1]) and not UI_CLASS.search(k.split(".")[-1]) and k != "?" and (str(v["asm"]).startswith("Assembly-CSharp") or v["count"] >= 3)]
    classes.sort(key=lambda kv: -kv[1]["bytes"])
    classes = classes[:3]
    unresolved = (scan or {}).get("mb_by_class", {}).get("?", {})
    if not classes and unresolved.get("count", 0) < 50:
        return []
    import UnityPy
    gen = None
    dlls = os.path.join(work, "dump", "dll")
    if info.get("libil2cpp") and info.get("metadata") and str(info.get("metadata_status", "")).startswith("OK"):
        try:
            from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator
            gen = TypeTreeGenerator((scan or {}).get("unity_version") or "2022.3.0f1")
            if os.path.isdir(dlls) and len(os.listdir(dlls)) > 5:
                gen.load_local_dll_folder(dlls); log("  TypeTreeGenerator từ dummy DLL: sẵn sàng")
            else:
                gen.load_il2cpp(open(info["libil2cpp"], "rb").read(), open(info["metadata"], "rb").read()); log("  TypeTreeGenerator từ IL2CPP: sẵn sàng")
        except Exception as e:
            log(f"  TypeTreeGenerator không dùng được ({str(e)[:70]}); chỉ đọc typetree có sẵn")
            gen = None
    fails = collections.Counter()
    want = {k.split(".")[-1] for k, _ in classes}
    docs, seen_files = [], set()
    for k, v in classes:
        for rel in v["files"]:
            if rel in seen_files:
                continue
            seen_files.add(rel)
            try:
                env = UnityPy.load(os.path.join(ext, rel.replace("/", os.sep)))
                cache, sel = {}, []
                for o in env.objects:             # pass 1: resolve classes BEFORE a type-tree generator is attached (it breaks plain reads)
                    if o.type.name != "MonoBehaviour":
                        continue
                    try:
                        d = o.read(check_read=False); s = d.m_Script
                        key = (o.assets_file.name, getattr(s, "file_id", 0), s.path_id)
                        if key not in cache:
                            cache[key] = s.read().m_ClassName
                        if cache[key] in want:
                            sel.append((o, cache[key], getattr(d, "m_Name", "") or f"{cache[key]}_{o.path_id}"))
                    except Exception:
                        continue
                use_gen = False
                for o, cn, nm in sel:             # pass 2: read type trees
                    if len(docs) >= cap:
                        break
                    try:
                        tree = o.read_typetree()
                    except Exception:
                        if not gen or fails[cn] >= 3:
                            continue
                        try:
                            if not use_gen:
                                env.typetree_generator = gen; use_gen = True
                            tree = o.read_typetree()
                        except Exception:
                            fails[cn] += 1
                            continue
                    docs.append((nm, tree, cn))
            except Exception as e:
                log(f"  ! {rel}: {str(e)[:80]}")
    log(f"  MonoBehaviour level: {len(docs)} object từ {[k for k, _ in classes]}")
    if len(docs) < 20 and unresolved.get("files"):
        docs = by_object_name(UnityPy, ext, unresolved["files"], gen, cap) or docs
    return docs


def by_object_name(UnityPy, ext, files, gen, cap):
    """Objects called 'Level 12' whose script class could not be resolved file by file (script in another bundle)."""
    try:
        from .scan import candidate_files
        paths = {os.path.normpath(os.path.join(ext, f)) for f in files}
        for c in candidate_files(ext):          # the scripts of these objects live in sibling files
            c = c if isinstance(c, str) else c[0]
            full = os.path.normpath(c if os.path.isabs(c) else os.path.join(ext, c))
            if os.path.isfile(full):
                paths.add(full)
        env = UnityPy.load(*sorted(paths))
        sel = []
        for o in env.objects:
            if o.type.name != "MonoBehaviour":
                continue
            try:
                nm = o.peek_name() or ""
            except Exception:
                continue
            if LEVEL_OBJECT.match(nm):
                sel.append((o, nm))
        if len(sel) < 20:
            return []
        out, failed, use_gen = [], 0, False
        for o, nm in sel[:cap]:
            try:
                tree = o.read_typetree()
            except Exception:
                if not gen or failed > 20:
                    continue
                try:
                    if not use_gen:
                        env.typetree_generator = gen; use_gen = True
                    tree = o.read_typetree()
                except Exception:
                    failed += 1
                    continue
            out.append((nm, tree, "object tên Level N"))
        log(f"  Tìm theo tên object: {len(out)}/{len(sel)} level đọc được")
        return out
    except Exception as e:
        log(f"  ! tìm theo tên object: {str(e)[:80]}")
        return []


def docs_numbered(scan, work):
    """Many TextAssets named only by number ('1', '2', ...) are usually one level per file."""
    docs = []
    for t in (scan or {}).get("textassets", []):
        if t.get("saved") and re.fullmatch(r"\d+", t["name"]) and t["size"] > 60:
            try:
                docs.append((t["name"], json.loads(open(os.path.join(work, t["saved"]), encoding="utf-8-sig").read())))
            except Exception:
                pass
    docs = [(n, d if isinstance(d, dict) else {"value": d}) for n, d in docs]
    docs.sort(key=lambda x: int(x[0]))
    return docs


def richness(obj, depth=0):
    """how much board-like content one record holds (leaf values, capped)."""
    if depth > 6:
        return 0
    if isinstance(obj, dict):
        return min(400, sum(richness(v, depth + 1) for k, v in obj.items() if not str(k).startswith("m_")))
    if isinstance(obj, list):
        return min(400, sum(richness(v, depth + 1) for v in obj[:100]))
    return 1


def score(cand):
    n, src, recs = cand
    sample = recs[::max(1, len(recs) // 40)]
    rich = statistics.median(richness(d) for _, _, d in sample)
    named = 3 if re.search(r"(?i)level", src) else 1
    return min(n, 3000) * min(rich, 150) * named, rich


def play_order(recs):
    """If records carry their own unique level number, use it for order and name."""
    for key in ("levelIndex", "levelNumber", "levelNo", "level", "LevelIndex", "Level"):
        vals = [d.get(key) if isinstance(d, dict) else None for _, _, d in recs]
        if all(isinstance(v, int) and not isinstance(v, bool) for v in vals) and len(set(vals)) == len(vals):
            return [(v, f"Level {v}", d) for v, (_, _, d) in sorted(zip(vals, recs), key=lambda t: t[0])]
    return recs


def collect(ext, info, scan, work):
    """Pick the best level collection. -> (rows, source description) where rows=[{id,name,data}]"""
    cands = []   # (n_records, source, records)
    for name, text, src in docs_from_textassets(scan, work) + docs_from_loose(ext):
        recs = parse_text(name, text)
        if recs:
            cands.append((len(recs), f"{src}:{name}", [(i, name, d) for i, d in recs]))
    # many single-file levels -> group by stem pattern
    singles = collections.defaultdict(list)
    for name, text, src in docs_from_textassets(scan, work) + docs_from_loose(ext):
        recs = parse_text(name, text)
        if len(recs) == 1:
            singles[re.sub(r"\d+", "#", name)].append((name, recs[0][1], src))
    for pat, items in singles.items():
        if len(items) >= 3:
            items.sort(key=lambda x: natural_key(x[0]))
            cands.append((len(items), f"{len(items)} file '{pat}'", [(i + 1, n, d) for i, (n, d, _s) in enumerate(items)]))
    numbered = docs_numbered(scan, work)
    if len(numbered) >= 30:
        cands.append((len(numbered), f"{len(numbered)} TextAsset đặt tên bằng số", [(i + 1, f"Level {n}", d) for i, (n, d) in enumerate(numbered)]))
    mbdocs = export_mb_levels(ext, info, scan, work)
    if mbdocs:
        trees = [(n, t) for n, t, _c in mbdocs]
        # one object holding a list of levels?
        flat = []
        for n, t in trees:
            sub = parse_text(n, json.dumps(t, default=str)) if isinstance(t, dict) else []
            if len(sub) >= 3:
                cands.append((len(sub), f"MonoBehaviour {n} (list)", [(i, f"{n}#{i}", d) for i, d in sub]))
            else:
                flat.append((n, t))
        if len(flat) >= 1:
            flat.sort(key=lambda x: natural_key(x[0]))
            cands.append((len(flat), f"{len(flat)} MonoBehaviour {mbdocs[0][2]}", [(i + 1, n, t) for i, (n, t) in enumerate(flat)]))
    if not cands:
        return [], "không tìm thấy dữ liệu level dạng đọc được"
    ranked = sorted(((score(c), c) for c in cands), key=lambda t: -t[0][0])
    for (sc, rich), c in ranked[:4]:
        log(f"    ứng viên: {c[1][:60]} · {c[0]} bản ghi · {rich:.0f} giá trị/bản ghi")
    (_, rich), (n, src, recs) = ranked[0]
    recs = play_order(recs)
    log(f"  Chọn nguồn level: {src} → {n} level")
    return [dict(order=i + 1, id=rid, name=str(nm), data=d) for i, (rid, nm, d) in enumerate(recs)], src


def join_boards(rows, scan, work):
    """An index record often only names the TextAsset that holds the board (seed / file name). Attach that board."""
    files = {t["name"]: os.path.join(work, t["saved"]) for t in (scan or {}).get("textassets", []) if t.get("saved")}
    joined = 0
    for r in rows:
        d = r["data"]
        if not isinstance(d, dict):
            continue
        ref = next((v for v in d.values() if isinstance(v, str) and v in files and v != r["name"]), None)
        if not ref:
            continue
        try:
            board = json.loads(open(files[ref], encoding="utf-8-sig").read())
        except Exception:
            continue
        if isinstance(board, dict):
            r["data"] = {**d, "board": board}
            joined += 1
    if joined:
        log(f"  Ghép bàn chơi vào mục lục level: {joined}/{len(rows)}")
    return joined


def summarise(rows, out_dir, max_metrics=14):
    """levels_summary.csv + metrics list. Keeps varying numeric columns, ordered by relative spread."""
    flat = [flatten(r["data"]) for r in rows]
    cols = collections.Counter(k for f in flat for k in f)
    keep = []
    for k, c in cols.items():
        if c < max(2, 0.4 * len(rows)):
            continue
        vals = [f[k] for f in flat if k in f and f[k] is not None]
        if len(set(vals)) < 2:
            continue
        try:
            mean = statistics.mean(vals); sd = statistics.pstdev(vals)
        except Exception:
            continue
        keep.append((sd / (abs(mean) + 1e-9), k))
    keep.sort(reverse=True)
    metrics = [k for _, k in keep[:max_metrics]]
    flags = [k for k in metrics if all(v in (0, 1) for f in flat for v in [f.get(k, 0)] if v is not None)]
    metrics_num = [k for k in metrics if k not in flags]
    path = os.path.join(out_dir, "levels_summary.csv")
    with open(path, "w", newline="", encoding="utf8") as fh:
        w = csv.writer(fh)
        w.writerow(["order", "id", "name"] + metrics)
        for r, f in zip(rows, flat):
            w.writerow([r["order"], r["id"], r["name"]] + [f.get(k, 0) for k in metrics])
    return path, metrics_num, flags, metrics


def encrypted_payloads(scan, work, sample=8):
    """Level TextAssets that are base64 of high-entropy bytes = encrypted/compressed payloads we cannot read (report, do not guess keys)."""
    import base64, math
    docs = [t for t in (scan or {}).get("textassets", []) if t.get("saved") and LEVEL_NAME.search(t["name"]) and t["size"] > 500]
    if len(docs) < 3:
        return ""
    step = max(1, len(docs) // sample); hi = 0; tried = 0
    for t in docs[::step][:sample]:
        try:
            raw = open(os.path.join(work, t["saved"]), "rb").read().lstrip(b"\xef\xbb\xbf").strip()
            dec = base64.b64decode(raw + b"=" * (-len(raw) % 4), validate=True)
        except Exception:
            continue
        tried += 1
        c = collections.Counter(dec)
        ent = -sum(v / len(dec) * math.log2(v / len(dec)) for v in c.values())
        hi += ent > 7.5
    if tried and hi >= tried * 0.7:
        return (f"{len(docs)} TextAsset level là base64 của dữ liệu entropy cao (mã hoá/nén có khoá) — nội dung bàn chơi không đọc được; "
                f"chỉ có chỉ mục level. Khoá nằm trong code game; tool không tự bẻ khoá.")
    return ""


def run(ext, info, scan, work, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    rows, src = collect(ext, info, scan, work)
    joined = join_boards(rows, scan, work)
    if joined:
        src += f" + bàn chơi ({joined} file)"
    res = dict(source=src, count=len(rows), csv=None, metrics=[], flags=[], rows=[])
    if rows:
        # raw level json for the export folder
        ld = os.path.join(out_dir, "json"); os.makedirs(ld, exist_ok=True)
        for r in rows[:5000]:
            with open(os.path.join(ld, f"{r['order']:04d}_{re.sub(r'[^A-Za-z0-9_.-]', '_', r['name'])[:50]}.json"), "w", encoding="utf8") as f:
                json.dump(r["data"], f, ensure_ascii=False, default=str)
        csv_path, nums, flags, allm = summarise(rows, out_dir)
        res.update(csv=csv_path, metrics=nums, flags=flags, rows=[dict(order=r["order"], id=r["id"], name=r["name"]) for r in rows])
        log(f"  levels_summary.csv: {len(rows)} dòng, {len(nums)} chỉ số số, {len(flags)} cờ")
    res["blocker"] = encrypted_payloads(scan, work)
    if rows and not res["blocker"]:
        full = json.load(open(os.path.join(out_dir, "json", sorted(os.listdir(os.path.join(out_dir, "json")))[len(rows[:5000]) // 2]), encoding="utf8"))
        if len(rows) < 30 or richness(full) < 12:
            res["warning"] = (f"nguồn level đáng ngờ ({res['source']}: {len(rows)} bản ghi, {richness(full)} giá trị/bản ghi): "
                              "có thể không phải dữ liệu bàn chơi; không rút nguyên lý từ nguồn này.")
            log("  ! " + res["warning"])
    if res["blocker"]:
        log("  ! " + res["blocker"])
    json.dump({k: v for k, v in res.items() if k != "rows"} | {"rows": res["rows"][:2000]}, open(os.path.join(out_dir, "levels_meta.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return res
