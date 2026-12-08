#!/usr/bin/env python3
"""Zoomable level-axis charts (levelchart.js) for teardown reports: no dependencies, no network, works offline.

Any chart whose x axis is levels goes through this: Ctrl+scroll / pinch / buttons zoom, drag pans, an overview
strip selects a range, hover shows every value for the level, Table lists the visible levels, click opens the
level in the explorer.

CLI, a standalone page from a per-level CSV (quick look, or to ship next to the report):
    py -3 levelchart.py --csv levels_summary.csv --category difficulty --names "0=normal,1=HARD,2=SUPER HARD" \
        --bar buses --line "sim_win=6 slots,sim_win_8slots=8 slots:pct:sim win rate" --bar sand_total:,d:sand \
        --markers "51=size step" --new-from difficulty.csv --ranges "1-30=onboarding" --presets "1-30,1-100" \
        --tooltip "colours,lanes" --link "levels.html#L{x}" --title "Buses per level" --out curve.html
    py -3 levelchart.py --spec spec.json --csv levels_summary.csv --out curve.html   (full spec, see levelchart.js)

From make_report.py (the library is inlined once per page; call reset() when you start a new page):
    sys.path.insert(0, r"<skill>/scripts"); import levelchart as lc
    html = lc.embed(spec, csv_path="levels_summary.csv")     # or spec["data"] = {...columns...}

--bar / --line take "COL[=NAME][,COL2[=NAME]...][:FORMAT[:LABEL]]", one panel each, in order; panels share the zoom and each
has its own y axis (one unit per panel). FORMAT: int ,d pct pct1 f1 f2. The first --bar is coloured by --category.
--overlay "COL[:LABEL]" draws a line on the first bar panel (same unit only, e.g. a rolling median).
--new-from reads difficulty.py's CSV and marks every first appearance ("+lock").
"""
import argparse, csv, html, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
_emitted = False
_count = 0


def reset():
    """Start a new page: the next embed() inlines the library again."""
    global _emitted, _count
    _emitted, _count = False, 0


def library():
    js = open(os.path.join(HERE, "levelchart.js"), encoding="utf-8").read()
    return js.replace("</script", "<\\/script")


def _num(v):
    if v is None or v == "":
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return v
    return int(f) if f.is_integer() else round(f, 6)


def fields(spec):
    """Every column the spec reads."""
    out = [spec.get("x", "order")]
    if spec.get("category"):
        out.append(spec["category"]["field"])
    for p in spec.get("panels", []):
        ys = p["y"] if isinstance(p["y"], list) else [p["y"]]
        out += ys + [l["y"] for l in p.get("lines", [])]
    for t in spec.get("tooltip", []):
        out.append(t if isinstance(t, str) else t["y"])
    return list(dict.fromkeys(out))


def load_csv(path, cols, x="order"):
    rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
    missing = [c for c in cols if rows and c not in rows[0]]
    if missing:
        sys.exit(f"levelchart: columns not in {path}: {', '.join(missing)}")
    rows = [r for r in rows if isinstance(_num(r.get(x)), (int, float))]
    rows.sort(key=lambda r: _num(r[x]))
    return {c: [_num(r.get(c)) for r in rows] for c in cols}


def embed(spec, csv_path=None, element_id=None, css_class="lc-mount"):
    """HTML for one chart: a div, its JSON spec, and the library the first time on a page."""
    global _emitted, _count
    spec = dict(spec)
    if "data" not in spec and "rows" not in spec:
        if not csv_path:
            raise ValueError("embed(): give spec['data'] or csv_path")
        spec["data"] = load_csv(csv_path, fields(spec), spec.get("x", "order"))
    _count += 1
    eid = element_id or f"lc{_count}"
    payload = json.dumps(spec, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    out = f'<div class="{html.escape(css_class)}" id="{html.escape(eid)}"></div>\n' \
          f'<script type="application/json" class="lc-spec" data-for="{html.escape(eid)}">{payload}</script>\n'
    if not _emitted:
        out += f"<script>\n{library()}\n</script>\n"
        _emitted = True
    return out


def page(title, body):
    """A standalone page around embed() output."""
    t = html.escape(title)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{t}</title>
<style>
:root{{--bg:#f7f7f5;--ink:#1c1c1a}}
@media (prefers-color-scheme:dark){{:root:not([data-theme="light"]){{--bg:#151514;--ink:#ecebe6}}}}
:root[data-theme="dark"]{{--bg:#151514;--ink:#ecebe6}}
body{{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 system-ui,sans-serif}}
main{{max-width:1200px;margin:0 auto;padding:16px}} h1{{font-size:20px;margin:4px 0 12px}}
</style></head><body><main><h1>{t}</h1>
{body}</main></body></html>
"""


def _panel(arg, kind):
    parts = arg.split(":", 2)
    cols = [c.strip().partition("=") for c in parts[0].split(",") if c.strip()]
    ys, names = [c[0].strip() for c in cols], [c[2].strip() or c[0].strip() for c in cols]
    p = {"type": kind, "y": ys if len(ys) > 1 else ys[0]}
    if len(parts) > 1 and parts[1]:
        p["format"] = parts[1]
    p["label"] = parts[2] if len(parts) > 2 else ", ".join(names)
    if len(ys) > 1 or names != ys:
        p["names"] = names
    return p


def _pairs(s):
    out = []
    for item in filter(None, (x.strip() for x in (s or "").split(","))):
        k, _, v = item.partition("=")
        out.append((k.strip(), v.strip()))
    return out


def markers_from_difficulty(path):
    """First appearances from difficulty.py's CSV -> [{"at": 6, "label": "+lock"}]."""
    out = []
    for r in csv.DictReader(open(path, encoding="utf-8-sig")):
        new = [e for e in (r.get("new_elements") or "").split("|") if e]
        if new:
            out.append({"at": _num(r["order"]), "label": "+" + "+".join(new)})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", help="per-level CSV in play order")
    ap.add_argument("--spec", help="JSON spec file (see levelchart.js); flags below add to it")
    ap.add_argument("--x", default=None, help="level-number column (default order)")
    ap.add_argument("--category", help="column that colours the bars (the game's difficulty tier)")
    ap.add_argument("--names", help='category names, e.g. "0=normal,1=HARD,2=SUPER HARD"')
    ap.add_argument("--bar", action="append", default=[], help="COL[:FORMAT[:LABEL]] bar panel (repeatable)")
    ap.add_argument("--line", action="append", default=[], help="COL[,COL2][:FORMAT[:LABEL]] line panel (repeatable)")
    ap.add_argument("--overlay", action="append", default=[], help="COL[:LABEL] line on the first bar panel")
    ap.add_argument("--markers", help='"51=size step,155=bridge pickup"')
    ap.add_argument("--new-from", help="difficulty.py CSV: mark first appearances")
    ap.add_argument("--ranges", help='"1-30=onboarding,51-500=plateau"')
    ap.add_argument("--presets", help='"1-30,1-100"')
    ap.add_argument("--tooltip", help='"COL[:FORMAT[:LABEL]];..." or "colours,lanes" extra hover fields')
    ap.add_argument("--link", help='"levels.html#L{x}"')
    ap.add_argument("--view", help='initial range "1-60"')
    ap.add_argument("--title", default="Levels")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    spec = json.load(open(a.spec, encoding="utf-8")) if a.spec else {}
    if a.x: spec["x"] = a.x
    spec.setdefault("x", "order")
    if a.category:
        spec["category"] = {"field": a.category, "names": dict(_pairs(a.names)) if a.names else {}}
    panels = spec.setdefault("panels", [])
    # keep the command-line order of --bar and --line
    argv = sys.argv[1:]
    seq = [(argv[i], argv[i + 1]) for i in range(len(argv) - 1) if argv[i] in ("--bar", "--line")]
    for flag, val in seq:
        panels.append(_panel(val, flag[2:]))
    if a.overlay:
        first = next((p for p in panels if p["type"] == "bar"), None)
        if first is None: sys.exit("--overlay needs a --bar panel")
        for o in a.overlay:
            col, _, lab = o.partition(":")
            first.setdefault("lines", []).append({"y": col, "name": lab or col})
    if not panels: sys.exit("give at least one --bar or --line (or panels in --spec)")
    marks = spec.setdefault("markers", [])
    marks += [{"at": _num(k), "label": v} for k, v in _pairs(a.markers)]
    if a.new_from: marks += markers_from_difficulty(a.new_from)
    if a.ranges:
        for k, v in _pairs(a.ranges):
            lo, _, hi = k.partition("-")
            spec.setdefault("ranges", []).append({"from": _num(lo), "to": _num(hi or lo), "label": v})
    if a.presets:
        spec["presets"] = [[_num(p.split("-")[0]), _num(p.split("-")[1])] for p in a.presets.split(",") if "-" in p]
    if a.tooltip:
        items = a.tooltip.split(";") if ";" in a.tooltip or ":" in a.tooltip else a.tooltip.split(",")
        for t in filter(None, (x.strip() for x in items)):
            c = t.split(":", 2)
            spec.setdefault("tooltip", []).append({"y": c[0], **({"format": c[1]} if len(c) > 1 and c[1] else {}), "label": c[2] if len(c) > 2 else c[0]})
    if a.link: spec["link"] = a.link
    if a.view:
        lo, _, hi = a.view.partition("-"); spec["view"] = [_num(lo), _num(hi)]
    spec.setdefault("title", a.title)
    if "data" not in spec and "rows" not in spec:
        if not a.csv: sys.exit("give --csv (or data in --spec)")
        spec["data"] = load_csv(a.csv, fields(spec), spec["x"])
    body = embed(spec)
    open(a.out, "w", encoding="utf-8").write(page(a.title, body))
    n = len(spec["data"][spec["x"]]) if spec.get("data") else len(spec.get("rows", []))
    print(f"{n} levels, {len(panels)} panel(s), {len(marks)} marker(s) -> {a.out}")


if __name__ == "__main__":
    main()
