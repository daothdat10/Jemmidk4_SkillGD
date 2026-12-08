"""Stage 4: turn dump + scan + metadata literals into game facts (boosters, blockers, screens, features, IAP, ads, keys)."""
import collections, json, os, re

from . import log
from .dump import metadata_literals, metadata_identifiers

CLASS_RE = re.compile(r"^\s*(?:\[[^\]]*\]\s*)*(?:public |internal |private |protected )?(?:static |abstract |sealed |partial |readonly )*"
                      r"(class|struct|enum|interface)\s+([\w`<>]+)\s*(?::\s*([^/{]+?))?\s*// TypeDefIndex: (\d+)")
IMG_RE = re.compile(r"// Image \d+: (Assembly-CSharp\.dll) .*Types (\d+)-(\d+)")
FIELD_RE = re.compile(r"^\t\t?(?:\[[^\]]*\]\s*)?(?:public|private|protected|internal)[^;(=]*?\s(\w+)\s*(?:=\s*[^;]+)?;\s*// 0x")
METHOD_RE = re.compile(r"^\t\t?(?:public|private|protected|internal)[^;=]*?\s(\w+)\(([^)]*)\);\s*// 0x")
ENUMV_RE = re.compile(r"^\t(\w+) = (-?\d+),?\s*$")
NOISE = re.compile(r"(__c|_d__|DisplayClass|<|>|^Il2Cpp|\$)")

PAT = dict(
    booster=re.compile(r"(?i)booster|power_?up|(^|_)(hint|undo|shuffle|hammer|magnet|freeze|bomb|rocket|swap|extra|reveal|skip)(s|er)?$"),
    blocker=re.compile(r"(?i)blocker|obstacle|barrier|hindrance|(^|_)(lock|ice|chain|cage|rope|web|glue|fog|box|stone|wall)(ed|s)?$"),
    screen=re.compile(r"(?i)(popup|page|dialog|panel|screen|window|menu|view|scene|canvas)$"),
    feature=re.compile(r"(?i)(event|pass|quest|mission|daily|spin|wheel|season|collection|tournament|leaderboard|achievement|streak|piggy|lucky|"
                       r"gift|calendar|challenge|race|battle|rank|chest|vip|subscription|login|reward|bonus|mystery|treasure|album|clan|team|friend)"),
    ads=re.compile(r"(?i)(interstitial|rewarded|banner|appopen|app_open|aoa|ad_?break|admob|applovin|ironsource|ads?manager)"),
    iap=re.compile(r"(?i)(product|sku|iap|purchase|bundle|pack|offer|noads|removeads|starter|premium)"),
)
FEATURE_CANON = {k.lower(): v for k, v in {
    "quest": "Quest", "mission": "Mission", "daily": "Daily", "spin": "Spin", "wheel": "Lucky Wheel", "season": "Season", "pass": "Pass",
    "collection": "Collection", "tournament": "Tournament", "leaderboard": "Leaderboard", "achievement": "Achievement", "streak": "Streak",
    "piggy": "Piggy Bank", "lucky": "Lucky", "gift": "Gift", "calendar": "Calendar", "challenge": "Challenge", "race": "Race",
    "battle": "Battle", "chest": "Chest", "vip": "VIP", "subscription": "Subscription", "treasure": "Treasure", "album": "Album",
    "clan": "Clan", "league": "League"}.items()}
FEATURE_RE = re.compile(r"(?i)(" + "|".join(sorted(FEATURE_CANON, key=len, reverse=True)) + r")")
SKIP_VAL = re.compile(r"(?i)^(none|count|max|min|length|size|all|default|unknown|invalid|total|num|__)$")
SYSTEMS = re.compile(r"(?i)manager|controller|system|service|handler|director|spawner|pool|factory|provider|data|config|settings|helper|util")
KEYWORD_KEY = re.compile(r"(?i)(enable|interval|cooldown|delay|level|price|cost|count|limit|start|max|min|rate|reward|time|day|hour|ads?|inter|"
                         r"banner|rewarded|config|variant|show|unlock|amount|chance|prob|percent|threshold|lives|heart|coin|gem|bonus|multiplier)")
SNAKE = re.compile(r"^[a-z][a-z0-9]*(?:_[a-z0-9]+){1,7}$")
PID = re.compile(r"^[a-z][a-z0-9_]*(?:\.[a-z0-9_]+){2,}$")


# ------------------------------------------------------------------ il2cpp.cs parsing
def parse_dump(cs_path):
    """Game-assembly classes with fields / methods / enum values."""
    lines = open(cs_path, encoding="utf8", errors="replace").read().split("\n")
    lo, hi = None, None
    for ln in lines[:2500]:
        m = IMG_RE.search(ln)
        if m:
            lo, hi = int(m.group(2)), int(m.group(3)); break
    if lo is None:
        return []
    out, cur = [], None
    for ln in lines:
        m = CLASS_RE.match(ln)
        if m:
            idx = int(m.group(4))
            if lo <= idx <= hi:
                cur = dict(name=m.group(2), kind=m.group(1), base=(m.group(3) or "").strip(), index=idx, fields=[], methods=[], values=[],
                           nested=ln.startswith("\t"))
                out.append(cur)
            else:
                cur = None
            continue
        if cur is None:
            continue
        if cur["kind"] == "enum":
            e = ENUMV_RE.match(ln)
            if e:
                cur["values"].append((e.group(1), int(e.group(2))))
            continue
        f = FIELD_RE.match(ln)
        if f:
            cur["fields"].append(f.group(1)); continue
        mt = METHOD_RE.match(ln)
        if mt:
            cur["methods"].append(mt.group(1))
    return out


def clean(n):
    return re.sub(r"[`<>].*", "", n)


def pretty(n):
    s = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", n.replace("_", " ")).strip()
    return s[:1].upper() + s[1:]


# ------------------------------------------------------------------ config JSON in TextAssets
def flatten_json(obj, prefix="", out=None, depth=0):
    out = {} if out is None else out
    if isinstance(obj, dict) and depth < 4:
        for k, v in obj.items():
            if isinstance(v, dict):
                flatten_json(v, f"{prefix}{k}.", out, depth + 1)
            else:
                out[f"{prefix}{k}"] = json.dumps(v, ensure_ascii=False)[:120] if isinstance(v, list) else v
    return out


def read_config_assets(scan, out_dir):
    """JSON TextAssets that look like remote/default config -> {asset: {key: value}}."""
    cfg = {}
    for t in scan.get("textassets", []) if scan else []:
        if not t.get("saved") or not re.search(r"(?i)config|setting|remote|default|param|ads|iap|shop|price|reward|tutorial|boost", t["name"]):
            continue
        try:
            txt = open(os.path.join(out_dir, t["saved"]), encoding="utf8", errors="replace").read().strip()
            if not txt.startswith(("{", "[")):
                continue
            data = json.loads(txt)
        except Exception:
            continue
        if isinstance(data, dict):
            cfg[t["name"]] = flatten_json(data)
        elif isinstance(data, list) and data and isinstance(data[0], dict):
            cfg[t["name"]] = {f"[{i}]": json.dumps(x, ensure_ascii=False)[:160] for i, x in enumerate(data[:60])}
    return cfg


# ------------------------------------------------------------------ main
def build_facts(info, scan, dump_cs, out_dir, work):
    F = dict(game={}, boosters=[], blockers=[], screens=[], features=[], iap=[], ads=[], remote_keys=[], config_assets={},
             systems=[], sdks=info.get("sdks", []), literals=0, classes=0, source="")
    classes = parse_dump(dump_cs) if dump_cs and os.path.exists(dump_cs) else []
    lits = metadata_literals(info["metadata"]) if info.get("metadata") and str(info.get("metadata_status", "")).startswith("OK") else []
    F["literals"], F["classes"] = len(lits), len(classes)
    F["source"] = "dump" if classes else ("scan" if scan and scan.get("classes") else "none")
    top = [c for c in classes if not c["nested"] and not NOISE.search(c["name"])]
    if not top and scan:   # no dump: classes from MonoScripts of the game assembly
        top = [dict(name=c["name"], kind="class", base="MonoBehaviour", fields=[], methods=[], values=[], nested=False)
               for c in scan.get("classes", []) if str(c["asm"]).startswith("Assembly-CSharp") and not NOISE.search(c["name"])]
    if not top and info.get("metadata") and str(info.get("metadata_status", "")).startswith("OK"):
        ids = [i for i in metadata_identifiers(info["metadata"]) if re.fullmatch(r"[A-Z]\w{3,40}", i)]
        top = [dict(name=i, kind="class", base="", fields=[], methods=[], values=[], nested=False) for i in ids
               if any(p.search(i) for p in PAT.values())]
        F["source"] = "metadata-names"
    enums = [c for c in top if c["kind"] == "enum"]
    others = [c for c in top if c["kind"] != "enum"]
    blob = collections.Counter()
    for c in others:
        for n in c["methods"] + c["fields"] + [c["name"]]:
            blob[n.lower()] += 1
    allnames = " ".join(blob.keys())

    def used(name):
        return allnames.count(name.lower()) > 0

    # ---- generic enum -> items
    def from_enums(pat_enum, pat_val=None, limit=80):
        items, seen = [], set()
        for e in enums:
            if pat_enum.search(e["name"]):
                for v, n in e["values"]:
                    if SKIP_VAL.match(v) or v.startswith("_"):
                        continue
                    if v.lower() in seen:
                        continue
                    seen.add(v.lower()); items.append(dict(name=pretty(v), raw=v, enum=e["name"], value=n, live=used(v)))
        return items[:limit]

    F["boosters"] = from_enums(re.compile(r"(?i)booster|powerup|power_?up|(^|_)item(type)?$|tool"))
    F["blockers"] = from_enums(re.compile(r"(?i)blocker|obstacle|barrier|hindrance|cell(type)?|tile(type)?|element(type)?|special"))
    if not F["boosters"]:
        for c in others:
            if re.search(r"(?i)booster|powerup", c["name"]) and not SYSTEMS.search(c["name"]):
                F["boosters"].append(dict(name=pretty(c["name"]), raw=c["name"], enum="class", value="", live=True))
    if not F["blockers"]:
        for c in others:
            if PAT["blocker"].search(c["name"]) and not SYSTEMS.search(c["name"]):
                F["blockers"].append(dict(name=pretty(c["name"]), raw=c["name"], enum="class", value="", live=True))
    # ---- screens
    for c in others:
        if PAT["screen"].search(c["name"]) or re.fullmatch(r"(?i)(home|shop|setting|settings|win|lose|loading|gameplay|revive|pause|splash|rate|daily\w*|spin\w*)", c["name"]):
            kind = "Popup" if re.search(r"(?i)popup|dialog|panel|window", c["name"]) else "Page"
            F["screens"].append(dict(name=c["name"], kind=kind))
    # ---- features: group classes / enum values by feature word
    feats = collections.defaultdict(lambda: dict(classes=[], keys=[]))
    for c in others + enums:
        m = FEATURE_RE.search(c["name"])
        if not m or SYSTEMS.fullmatch(c["name"]):
            continue
        word = FEATURE_CANON[m.group(1).lower()]      # canonical name, never the raw matched slice ("Che St" bug)
        feats[word]["classes"].append(c["name"])
    for w, d in feats.items():
        cls = sorted(set(d["classes"]))
        screens = [x for x in cls if PAT["screen"].search(x)]
        if len(cls) < 2 and not screens:              # a single stray class is noise, not a live-ops feature
            continue
        F["features"].append(dict(name=w, classes=cls[:10], live=any(used(c) for c in cls)))
    # ---- systems (for core-loop hints)
    F["systems"] = sorted({c["name"] for c in others if SYSTEMS.search(c["name"])})[:80]
    # ---- IAP / ads / keys from enums + literals
    for e in enums:
        if re.search(r"(?i)product|sku|iap|shop(item|product)", e["name"]):
            F["iap"] += [dict(id=v, source=f"enum {e['name']}") for v, _ in e["values"] if not SKIP_VAL.match(v)]
        if re.search(r"(?i)^ad(s)?(type|placement|position|reward|format|kind)|reward(ed)?(type|placement)|placement", e["name"]):
            F["ads"] += [dict(name=v, source=f"enum {e['name']}") for v, _ in e["values"] if not SKIP_VAL.match(v)]
    pkg = (info.get("package") or "").lower()
    seen_pid, seen_key = {x["id"].lower() for x in F["iap"]}, set()
    for s in lits:
        sl = s.strip()
        if PID.match(sl) and (sl.lower().startswith(pkg.rsplit(".", 1)[0] if pkg else "\0") or re.search(r"(?i)coin|gem|pack|noads|removeads|starter|bundle|premium|vip|sub|offer|gold|gift|pass", sl)) \
                and not sl.startswith(("com.google", "com.unity", "com.facebook", "android.", "unity.", "system.")) and sl.lower() not in seen_pid and len(sl) < 80:
            seen_pid.add(sl.lower()); F["iap"].append(dict(id=sl, source="metadata string"))
        elif SNAKE.match(sl) and KEYWORD_KEY.search(sl) and sl not in seen_key and 6 <= len(sl) <= 48 and not sl.startswith(("m_", "on_", "get_", "set_")):
            seen_key.add(sl)
            F["remote_keys"].append(dict(key=sl, value="", source="metadata string"))
        if re.search(r"(?i)^(ca-app-pub-|[0-9a-f]{16}$)", sl) and "ca-app-pub" in sl.lower():
            F["ads"].append(dict(name=f"AdMob id {sl[:24]}…", source="metadata string"))
    F["remote_keys"] = F["remote_keys"][:400]
    # ---- config assets (real default values!)
    F["config_assets"] = read_config_assets(scan, work)
    for name, kv in F["config_assets"].items():
        for k, v in kv.items():
            if k.startswith("["):
                continue
            F["remote_keys"].insert(0, dict(key=str(k), value=str(v)[:120], source=f"TextAsset {name}"))
            if re.search(r"(?i)inter|reward|banner|aoa|appopen|ads?_", str(k)):
                F["ads"].append(dict(name=str(k), value=str(v)[:80], source=f"TextAsset {name}"))
    for key in ("iap", "ads"):
        seen, out = set(), []
        for x in F[key]:
            k = (x.get("id") or x.get("name")).lower()
            if k not in seen:
                seen.add(k); out.append(x)
        F[key] = out
    # ---- game block
    pkg_name = (info.get("package") or "game").split(".")[-1]
    F["game"] = dict(name=guess_name(info, scan), package=info.get("package", ""), version=info.get("version", ""),
                     build=f"{info.get('version', '')} ({info.get('version_code', '')})", engine=info.get("engine", ""),
                     scripting=info.get("scripting", ""), unity_version=(scan or {}).get("unity_version", ""), pkg_tail=pkg_name)
    F["class_index"] = {c["name"]: dict(name=c["name"], kind=c["kind"], base=c["base"][:60],
                                        methods=[m for m in dict.fromkeys(c["methods"]) if not m.startswith(("get_", "set_", "_", ".ctor"))][:14],
                                        fields=list(dict.fromkeys(c["fields"]))[:14]) for c in top[:900]}
    json.dump(F, open(os.path.join(out_dir, "facts.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log(f"Facts: {len(F['boosters'])} booster · {len(F['blockers'])} blocker · {len(F['screens'])} màn hình · {len(F['features'])} feature · "
        f"{len(F['iap'])} product · {len(F['remote_keys'])} key · nguồn: {F['source']}")
    return F


def guess_name(info, scan):
    dd = info.get("unity_data_dir")
    if dd:
        gm = os.path.join(dd, "globalgamemanagers")
        if os.path.exists(gm):
            try:
                import UnityPy
                for o in UnityPy.load(gm).objects:
                    if o.type.name == "PlayerSettings":
                        t = o.read_typetree()
                        if t.get("productName"):
                            return str(t["productName"])
            except Exception:
                pass
    tail = (info.get("package") or "Game").split(".")[-1]
    return pretty(tail).title()
