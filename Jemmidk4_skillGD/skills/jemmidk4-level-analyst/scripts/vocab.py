#!/usr/bin/env python3
"""Find the game's own words and numbers for juice, economy, features and level elements in unpacked files (any engine).

    py -3 vocab.py <dir> [<dir> ...] --out <out>/vocab        # unpacked APK, decrypted/split JS, il2cpp dump, configs
    py -3 vocab.py <dir> --out <out> --only economy,features   # subset
    py -3 vocab.py <dir> --out <out> --exclude "thirdparty|sdk" # extra path filter (engine/SDK paths are skipped already)

Writes <out>/vocab.md (+ vocab.json), four parts:
  1. VOCABULARY per category: identifiers and string literals whose camelCase/snake words hit a keyword
     (useHammerBooster, REVIVE_COST, 'sfx_bus_full'), counted over game files only.
  2. CALL SITES with numbers: tween/ease/shake/vibrate/sound/particle calls and price/cost/reward assignments,
     as short snippets with file names. In readable code (Cocos/JS, Lua, Godot, decompiled Mono) this is where the
     exact durations, easings and prices are. IL2CPP stubs have no constants: measure on video instead (feel.py).
  3a. SMALL FLAT TABLES, whatever their keys: JSON dict/list of records and CSV files with <= 300 rows, printed in
     full. Constant tables ({id, des, value}), item lists, ad rules and shop rows live here even when their keys or
     descriptions (often Chinese) contain no keyword. Read every one of them.
  3. CONFIG TABLES: JSON leaves grouped by key path with numeric segments collapsed (shop.#.price x12: 1500..6000).
     The economy table, unlock levels and booster counts usually sit here.
  4. ASSETS: audio files with seconds (names = SFX list; UUID names mean look up the call sites instead),
     animation/spine/particle files by folder, spine animation names (win, fly, idle...).
Spine skeleton JSON and glTF files are asset data: they feed part 4 only, never parts 1-3.
Tip: run it once over code + configs, and once over the decoded config folder alone for a short part 3a.
Every line is a lead, not a finding: open the file and confirm before it goes in the report.
"""
import argparse, csv, io, json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import setup as deps  # finds a tool, or installs it when missing
from collections import Counter, defaultdict
from functools import lru_cache

# word-level keywords: "x" = exact word, "x*" = word prefix
KW = {
    "feel": "tween* ease easing* punch* shake* vibrat* haptic* taptic impact particle* confetti* sparkle* firework* glow* "
            "flash* squash* stretch* bounce* elastic* overshoot sfx sound* audio* music voice* anim* animator spine "
            "skeleton* timescale slowmo hitstop combo* praise great perfect amazing excellent awesome fly* trail* "
            "jelly wobble pulse* juice fx vfx emoji emotion* fade* dissolve* zoom* recoil* kick*",
    "economy": "coin* gold gem* diamond* cash currency* wallet price* cost* buy purchase* sku* iap billing pay "
               "payment* rewarded interstitial* banner* ad ads advert* heart* life lives energy stamina refill* regen "
               "regenerate recover* reward* bonus* claim* chest* gift* prize* revive* discount* offer* pack shop* "
               "store noads vip subscription*",
    "features": "daily signin checkin login calendar spin* wheel* lucky piggy bank pass season* event* race* "
                "tournament* streak* leaderboard* rank* league* collection* album* sticker* skin* theme* decor* room* "
                "starter tutorial* guide* unlock* notification* push rate review friend* invite* share* team* club* "
                "quest* mission* task* achievement* chapter* journey map world setting* mail* inbox*",
    "elements": "booster* boost* powerup* prop* tool* hammer* bomb* rocket* magnet* shuffle* undo hint* freeze* "
                "swap* lightning* slot* blocker* obstacle* ice lock* key* chain* crate* box* stone* wall* mystery* "
                "hidden frozen cage* rope* tape* bubble* tunnel* bridge* barrier* goal* target* move* moves timer* "
                "countdown* hard difficult* difficulty super",
}
SKIP_PATH = re.compile(r"cocos-js|jsb-adapter|[\\/]internal[\\/]|node_modules|ad-viewer|[\\/]res[\\/](layout|drawable|anim|values|xml)|"
                       r"kunpo-inspector|[\\/]UnityEngine|[\\/]Unity\.|[\\/]System\.|[\\/]Mono\.|com[\\/]google|firebase|applovin|"
                       r"facebook|admob|ironsource|mintegral|pangle|bytedance|vungle|liftoff|chartboost|inmobi|bigo|moloco|"
                       r"appsflyer|adjust|gameanalytics|DOTween[\\/]|Spine[\\/]Runtime|TextMesh|polyfill|regenerator|"
                       r"\.min\.js$|[\\/]META-INF[\\/]|omid|omsdk|local-deps|[\\/]effects?[\\/]|shader", re.I)
# engine/shader tokens that look like words (CC_USE_BAKED_ANIMATION, a_jointAnimInfo, USE_OUTLINE_PASS)
ENGINE_TOKEN = re.compile(r"^(CC_|USE_|cc_|a_|u_|v_|_?native|__|regenerator)|jointMap|bindpose|morphTarget|skinning", re.I)
ENGINE_JSON = re.compile(r"passes\[|descriptors\[|depthStencil|blendState|rasterizerState|__type__|_native|jointMap|_joints|"
                         r"bindpose|primitives\[|accessors\[|bufferViews\[")
SHADER_KEY = re.compile(r"^[A-Z0-9]+(_[A-Z0-9]+){2,}$")  # only applied to JSON keys; in code MAX_LIVES_COUNT is gold
TEXT_EXT = {".js", ".ts", ".json", ".cs", ".lua", ".txt", ".xml", ".csv", ".plist", ".anim", ".prefab", ".fire",
            ".scene", ".ini", ".cfg", ".yaml", ".yml", ".properties", ".mjs", ".gd", ".tres", ".tscn", ".h", ".py"}
CODE_EXT = {".js", ".ts", ".cs", ".lua", ".mjs", ".gd", ".py", ".h"}
AUDIO_EXT = {".mp3", ".ogg", ".wav", ".m4a", ".aac", ".bank", ".wem"}
ANIM_EXT = {".anim", ".skel", ".atlas", ".controller", ".plist", ".particle", ".dbbin", ".spine", ".exportjson"}
IDENT = re.compile(r"[A-Za-z_$][A-Za-z0-9_$]{2,60}")
STRLIT = re.compile(r"[\"']([A-Za-z][^\"'\\\n]{2,58})[\"']")
CALLS = {
    "feel": re.compile(r"(\.to\(|\.by\(|tween\(|easing|SetEase|DO(Scale|Move|Punch\w*|Shake\w*|Fade|Jump|Rotate|Color)\w*\(|"
                       r"LeanTween\.|shake\w*\(|vibrat\w*\(|haptic\w*\(|play(Effect|Sound|Sfx|OneShot|Music)\w*\(|"
                       r"timeScale\s*=|particle\w*\.(play|emit)|confetti)", re.I),
    "economy": re.compile(r"(price|cost|reward|coin|gold|gem|revive|refill|regen|cooldown|lives|heart|stamina|energy|gift|bonus)\w*\s*[:=]\s*-?[\d.]+", re.I),
}
NUM = re.compile(r"\d")
MAX_FILE = 30 * 1024 * 1024


def kw_matcher(spec):
    exact = {w for w in spec.split() if not w.endswith("*")}; pre = tuple(w[:-1] for w in spec.split() if w.endswith("*"))
    return lambda word: word in exact or word.startswith(pre)


@lru_cache(maxsize=200000)
def words(tok):
    return [w.lower() for w in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|\d+", tok.replace("$", "_"))]


def strings_of(path, minlen=4):
    return "\n".join(m.decode("ascii", "replace") for m in re.findall(rb"[\x20-\x7e]{%d,}" % minlen, open(path, "rb").read()))


def walk_json(o, path, out, depth=0):
    if depth > 12: return
    if isinstance(o, dict):
        for k, v in o.items(): walk_json(v, f"{path}.{k}" if path else str(k), out, depth + 1)
    elif isinstance(o, list):
        for i, v in enumerate(o): walk_json(v, f"{path}[{i}]", out, depth + 1)
    elif isinstance(o, (int, float, str, bool)) and not (isinstance(o, str) and len(o) > 60):
        out.append((path, o))


def asset_json(o):  # spine skeleton / glTF / engine mesh: asset data, not game config
    return isinstance(o, dict) and ({"skeleton", "bones"} <= o.keys() or {"asset", "accessors"} <= o.keys()
                                    or "_jointMaps" in o or "jointMapIndex" in o)


def flat_table(o, depth=0):
    """dict-of-records or list-of-records, 2..300 rows, scalar or short scalar-list cells -> list of dict rows"""
    recs = list(o.values()) if isinstance(o, dict) else o if isinstance(o, list) else None
    def ok(v):
        if isinstance(v, list): return len(v) <= 200 and all(isinstance(x, (int, float, str, bool)) for x in v)
        return isinstance(v, (int, float, bool, type(None))) or (isinstance(v, str) and len(v) <= 200)
    if recs and 2 <= len(recs) <= 300 and all(isinstance(r, dict) and 1 <= len(r) <= 20 for r in recs) \
            and all(ok(v) for r in recs for v in r.values()):
        return recs
    if depth == 0 and isinstance(o, dict) and 1 <= len(o) <= 4:  # {"data": [...]} wrappers
        for v in o.values():
            t = flat_table(v, 1)
            if t: return t
    return None


def cell(v):
    s = json.dumps(v, ensure_ascii=False) if isinstance(v, list) else "" if v is None else str(v)
    return s.replace("|", "/").replace("\n", " ")[:70]


def norm_path(p):  # rewards[3].coin -> rewards[#].coin ; 1003.price -> #.price
    p = re.sub(r"\[\d+\]", "[#]", p)
    return ".".join("#" if re.fullmatch(r"-?\d+", seg) else seg for seg in p.split("."))


def audio_seconds(p):
    try:
        r = subprocess.run([deps.tool("ffprobe") or "ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p],
                           capture_output=True, text=True, timeout=10)
        return round(float(r.stdout.strip()), 2)
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dirs", nargs="+"); ap.add_argument("--out", required=True)
    ap.add_argument("--only", default=",".join(KW)); ap.add_argument("--top", type=int, default=80)
    ap.add_argument("--exclude", help="extra regex of paths to skip"); ap.add_argument("--snippets", type=int, default=150)
    ap.add_argument("--flat-files", type=int, default=40); ap.add_argument("--flat-rows", type=int, default=120)
    a = ap.parse_args()
    cats = [c for c in a.only.split(",") if c in KW]
    match = {c: kw_matcher(KW[c]) for c in cats}
    cfg_hit = lambda path: any(match[c](w) for c in cats if c != "feel" for w in words(path.split(".")[-1].split("[")[0]))
    extra = re.compile(a.exclude, re.I) if a.exclude else None
    idents = {c: Counter() for c in cats}; lits = {c: Counter() for c in cats}; where = {}
    calls = {c: [] for c in CALLS if c in cats}; groups = defaultdict(lambda: defaultdict(list))
    audio, anims, scanned, skipped = [], defaultdict(list), 0, 0
    flat, spine_anims = {}, {}

    for d in a.dirs:
        for root, _, files in os.walk(d):
            for f in files:
                p = os.path.join(root, f); rel = os.path.relpath(p, d); low = f.lower(); ext = os.path.splitext(low)[1]
                if ext in AUDIO_EXT: audio.append((d, p)); continue
                if SKIP_PATH.search(p) or (extra and extra.search(p)): skipped += 1; continue
                if ext in ANIM_EXT or low.endswith(("_ske.json", "_tex.json")): anims[os.path.dirname(rel) or "."].append(f)
                if low == "global-metadata.dat": text = strings_of(p)
                elif ext in TEXT_EXT and os.path.getsize(p) <= MAX_FILE: text = open(p, encoding="utf8", errors="replace").read()
                else: continue
                scanned += 1
                obj = None
                if ext == ".json" and os.path.getsize(p) < 8 * 1024 * 1024:
                    try: obj = json.loads(text.lstrip("\ufeff"))
                    except Exception: obj = None
                    if asset_json(obj):
                        anims[os.path.dirname(rel) or "."].append(f)
                        if isinstance(obj.get("animations"), dict): spine_anims[rel] = list(obj["animations"])[:40]
                        continue
                    t = flat_table(obj) if obj is not None and os.path.getsize(p) < 512 * 1024 else None
                    if t: flat[rel] = t
                elif ext == ".csv" and os.path.getsize(p) < 512 * 1024:
                    rows = list(csv.DictReader(io.StringIO(text.lstrip("\ufeff"))))
                    if 2 <= len(rows) <= 300 and len(rows[0]) <= 20: flat[rel] = rows
                for tok, n in Counter(IDENT.findall(text)).items():
                    if ENGINE_TOKEN.search(tok): continue
                    ws = words(tok)
                    for c in cats:
                        if any(match[c](w) for w in ws):
                            idents[c][tok] += n; where.setdefault((c, tok), rel)
                for s in set(STRLIT.findall(text)):
                    if s.startswith(("http", "/", "\\")) or " " in s.strip() and len(s.split()) > 6 or ENGINE_TOKEN.search(s): continue
                    ws = words(s)
                    for c in cats:
                        if any(match[c](w) for w in ws):
                            lits[c][s] += 1; where.setdefault((c, "'" + s), rel)
                if ext in CODE_EXT:
                    for c, rx in calls.items():
                        if len(rx) >= a.snippets * 4: continue
                        for m in CALLS[c].finditer(text):
                            snip = text[max(0, m.start() - 70): m.end() + 90].replace("\n", " ")
                            if NUM.search(snip): rx.append((rel, re.sub(r"\s+", " ", snip)))
                if obj is not None:
                    try:
                        leaves = []; walk_json(obj, "", leaves)
                        if leaves and leaves[0][0].startswith("[0][0]"): continue  # engine-serialized asset pack, not config
                        sp = [pth[:-len("skeleton.spine")] for pth, _ in leaves if pth.endswith("skeleton.spine")]
                        for pre in sp:  # spine skeletons packed inside engine import files: keep the anim names only
                            names = sorted({pth[len(pre) + 11:].split(".")[0] for pth, _ in leaves if pth.startswith(pre + "animations.")})
                            if names: spine_anims[f"{rel} {pre.rstrip('.')}"] = names[:40]
                        if sp: leaves = [(pth, v) for pth, v in leaves if not any(pth.startswith(pre) for pre in sp)]
                        for path, v in leaves:
                            key = path.split(".")[-1].split("[")[0]
                            if cfg_hit(path) and not (ENGINE_TOKEN.search(key) or SHADER_KEY.match(key) or ENGINE_JSON.search(path)):
                                groups[rel][norm_path(path)].append(v)
                    except Exception:
                        pass

    os.makedirs(a.out, exist_ok=True)
    audio_rows = [(os.path.relpath(p, d), audio_seconds(p)) for d, p in sorted(audio)[:400]]
    uuid_names = sum(1 for r, _ in audio_rows if re.search(r"[0-9a-f]{8}-[0-9a-f]{4}", r))
    tables = []
    for f, g in groups.items():
        rows = []
        for k, vs in g.items():
            nums = [v for v in vs if isinstance(v, (int, float)) and not isinstance(v, bool)]
            distinct = list(dict.fromkeys(map(str, vs)))
            rng = f"{min(nums):g}..{max(nums):g}" if len(set(nums)) > 1 else (f"{nums[0]:g}" if nums else "")
            rows.append((k, len(vs), rng, distinct[:10]))
        tables.append((f, rows))
    # files with many distinct game keys first: shop/item/level tables beat one-off flags
    tables.sort(key=lambda t: -(len(t[1]) + sum(1 for _, n, rng, _ in t[1] if rng and n > 1)))
    json.dump(dict(scanned=scanned, skipped=skipped,
                   vocabulary={c: dict(identifiers=idents[c].most_common(a.top), literals=lits[c].most_common(a.top)) for c in cats},
                   call_sites={c: v[: a.snippets] for c, v in calls.items()},
                   flat_tables=flat, config_tables={f: rows for f, rows in tables}, audio=audio_rows,
                   animation_files=dict(anims), spine_animations=spine_anims),
              open(os.path.join(a.out, "vocab.json"), "w", encoding="utf8"), indent=1, ensure_ascii=False, default=str)

    L = [f"# Vocabulary scan\n\n{scanned} files scanned, {skipped} engine/SDK files skipped, in: {', '.join(a.dirs)}\n"]
    L.append("\n# 1. Vocabulary (game files only)\n")
    for c in cats:
        L.append(f"\n## {c}\n\n| identifier | hits | first file |\n|---|---|---|")
        L += [f"| `{t}` | {n} | {where[(c, t)]} |" for t, n in idents[c].most_common(a.top)]
        L.append("\n| string literal | files | first file |\n|---|---|---|")
        L += [f"| `{s}` | {n} | {where[(c, chr(39) + s)]} |" for s, n in lits[c].most_common(a.top)]
    L.append("\n# 2. Call sites with numbers\n")
    for c, v in calls.items():
        L.append(f"\n## {c} ({len(v)} found, first {min(len(v), a.snippets)})\n")
        L += [f"- {f}: `{s}`" for f, s in v[: a.snippets]]
    L.append(f"\n# 3a. Small flat tables, any keys ({len(flat)} files; smallest first: constants, items, ad rules, shop)\n")
    for f, recs in sorted(flat.items(), key=lambda kv: (len(kv[1]), kv[0]))[:a.flat_files]:
        cols = list(dict.fromkeys(k for r in recs for k in r))[:12]
        L.append(f"\n**{f}** ({len(recs)} rows)\n\n| " + " | ".join(map(str, cols)) + " |\n|" + "---|" * len(cols))
        L += ["| " + " | ".join(cell(r.get(c)) for c in cols) + " |" for r in recs[:a.flat_rows]]
        if len(recs) > a.flat_rows: L.append(f"| ... {len(recs) - a.flat_rows} more rows in vocab.json |")
    L.append("\n# 3. Config tables (key paths with economy/feature/element words; # = any index)\n")
    for f, rows in tables[:60]:
        L.append(f"\n**{f}**\n\n| key path | n | range | values |\n|---|---|---|---|")
        L += [f"| `{k}` | {n} | {rng} | {', '.join(v)[:120]} |" for k, n, rng, v in sorted(rows)[:40]]
    L.append(f"\n# 4. Assets\n\n## Audio ({len(audio)} files{', ' + str(uuid_names) + ' with UUID names: map them through the sound call sites in part 2' if uuid_names else ''})\n\n| file | seconds |\n|---|---|")
    L += [f"| {p} | {s if s is not None else '?'} |" for p, s in audio_rows]
    L.append("\n## Animation / spine / particle files\n")
    L += [f"- **{k}** ({len(v)}): {', '.join(sorted(v)[:20])}{' ...' if len(v) > 20 else ''}" for k, v in sorted(anims.items())]
    if spine_anims:
        L.append("\n## Spine animation names (feel leads: win, fly, hit, idle...)\n")
        L += [f"- {k}: {', '.join(v)}" for k, v in sorted(spine_anims.items())]
    open(os.path.join(a.out, "vocab.md"), "w", encoding="utf8").write("\n".join(L))
    print(f"scanned {scanned} (skipped {skipped} engine/SDK) | " + " | ".join(f"{c}: {len(idents[c])} ids" for c in cats)
          + f" | call sites " + ", ".join(f"{c} {len(v)}" for c, v in calls.items())
          + f" | {len(flat)} flat tables | {len(tables)} config files | {len(audio)} audio | {sum(map(len, anims.values()))} anim -> {a.out}")


if __name__ == "__main__":
    main()
