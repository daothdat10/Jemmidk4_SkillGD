"""levels.html: zoomable difficulty curve + one card per level (numbers, mechanics, designer read, board picture).

Generic. Pictures already in levels/img/level_N.png are kept (an exact renderer or screenshots win); otherwise a
schematic is drawn from whatever grid coordinates the level data carries.
"""
import bisect, json, os, re, statistics as S

from . import log, principles, renderers

TEMPLATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "explorer_template.html")
SCENARIOS = "scenarios.json"
PALETTE = [(220, 50, 50), (66, 135, 245), (245, 205, 50), (80, 190, 90), (150, 90, 210), (245, 140, 40), (240, 120, 180), (31, 60, 160),
           (40, 180, 180), (30, 120, 60), (235, 235, 235), (50, 50, 50)]
COLOURKEY = re.compile(r"(?i)colou?r|^bct$|blocktype$")


def _point(d):
    if not isinstance(d, dict):
        return None
    x, y = d.get("x", d.get("X")), d.get("y", d.get("Y"))
    if isinstance(x, (int, float)) and isinstance(y, (int, float)) and abs(x) < 200 and abs(y) < 200:
        return x, y
    return None


def shapes(obj, found=None, depth=0):
    """-> [(cells, colour value or None)] from any item that carries a position or a list of positions."""
    found = [] if found is None else found
    if depth > 7:
        return found
    if isinstance(obj, list):
        for v in obj:
            shapes(v, found, depth + 1)
    elif isinstance(obj, dict):
        cells = []
        for k, v in obj.items():
            if re.search(r"(?i)camera|size|scale|rotation|offset", str(k)):
                continue
            if isinstance(v, list) and v and all(_point(p) for p in v):
                cells += [_point(p) for p in v]
            elif re.search(r"(?i)pos|coord|cell|^bpm$", str(k)) and _point(v):
                cells.append(_point(v))
            else:
                shapes(v, found, depth + 1)
        if not cells and _point(obj) and len(obj) > 2:
            cells = [_point(obj)]
        if cells:
            colour = next((v for k, v in obj.items() if COLOURKEY.search(str(k)) and isinstance(v, (int, str))), None)
            found.append((cells, colour))
    return found


def sketch(data, path):
    from PIL import Image, ImageDraw
    items = shapes(data)
    cells = [c for cs, _ in items for c in cs]
    if len(cells) < 4:
        return False
    x0, x1 = min(x for x, _ in cells), max(x for x, _ in cells)
    y0, y1 = min(y for _, y in cells), max(y for _, y in cells)
    if x1 - x0 > 60 or y1 - y0 > 60 or (x1 == x0 and y1 == y0):
        return False
    filled = {(round(x - x0), round(y - y0)) for x, y in cells}
    if len(filled) < 0.5 * (round(x1 - x0) + 1) * (round(y1 - y0) + 1):      # only anchor points: a picture would mislead
        return False
    c = 16
    im = Image.new("RGB", (int((x1 - x0 + 1) * c) + 8, int((y1 - y0 + 1) * c) + 8), (245, 243, 238))
    dr = ImageDraw.Draw(im)
    names = {}
    for cs, colour in sorted(items, key=lambda t: t[1] is not None):          # uncoloured (cells, walls) underneath
        if colour is None:
            fill = (205, 201, 190)
        else:
            n = colour if isinstance(colour, int) else names.setdefault(colour, len(names))
            fill = PALETTE[n % len(PALETTE)]
        for x, y in cs:
            px, py = int((x - x0) * c) + 4, int((y1 - y) * c) + 4
            dr.rectangle([px + 1, py + 1, px + c - 2, py + c - 2], fill=fill)
    im.save(path)
    return True


def _rank(vals):
    s = sorted(vals)
    return [(bisect.bisect_left(s, v) + bisect.bisect_right(s, v)) / 2 / len(s) for v in vals]


def build(F, lv, out, draw=True):
    """-> path of levels.html, or None when there is no trustworthy level data."""
    if not lv.get("csv") or lv.get("blocker") or lv.get("warning"):
        return None
    folder = os.path.dirname(lv["csv"])
    levels, trusted, _ = principles.load(folder, lv)
    if len(levels) < 10:
        return None
    hard, label = principles.hard_set(levels)
    meas = {k: g for k, g in principles.measures(levels).items() if k not in ("x", "y")}
    mech = [(m, xs) for m, xs in principles.mechanics(levels) if not re.search(r"(?i)(colou?r|blocktype)=", m)]
    names = [m for m, _ in mech]
    parts = [_rank([g(x) for x in levels]) for k, g in meas.items() if not re.search(r"(?i)time|duration|^x$|^y$|index", k)]
    parts.append(_rank([sum(1 for m in names if x.mech.get(m)) for x in levels]))
    index = [round(100 * S.mean(p[i] for p in parts), 1) for i in range(len(levels))]
    local = [round(S.median(index[max(0, i - 10):i + 11]), 1) for i in range(len(levels))]

    notes = {}
    path = os.path.join(folder, SCENARIOS)
    if os.path.exists(path):
        notes = {r["o"]: r["note"] for r in json.load(open(path, encoding="utf8"))}
    files = {}
    jdir = os.path.join(folder, "json")
    for fn in os.listdir(jdir):
        files[fn.split("_", 1)[1][:-5]] = os.path.join(jdir, fn)
    img = os.path.join(folder, "img")
    os.makedirs(img, exist_ok=True)
    debut = {}
    for m, xs in mech:
        debut.setdefault(xs[0].order, []).append(m)

    cards = []
    for i, x in enumerate(levels):
        pic = os.path.join(img, f"level_{x.order}.png")
        if draw and not os.path.exists(pic):
            f = files.get(re.sub(r"[^A-Za-z0-9_.-]", "_", x.name)[:50])
            if f:
                try:
                    rec = json.load(open(f, encoding="utf8"))
                    exact = renderers.find(rec)
                    exact.render(rec, pic) if exact else sketch(rec, pic)
                except Exception:
                    pass
        auto = []
        if trusted and x.order in debut:
            auto.append("NEW: " + ", ".join(debut[x.order][:4]))
        if x.order in hard:
            auto.append("hard")
        d = index[i] - local[i]
        if d >= 18:
            auto.append(f"spike +{d:.0f} vs local")
        if d <= -18:
            auto.append(f"valley {d:.0f} vs local")
        cards.append(dict(o=x.order, n=x.name, i=index[i], l=local[i], h=x.order in hard, f="1" if x.order in hard else "0",
                          m={k: f"{g(x):g}" for k, g in meas.items()}, e={m: str(x.mech[m]) for m in names if x.mech.get(m)},
                          auto=auto, note=notes.get(x.order, ""), img=f"levels/img/level_{x.order}.png" if os.path.exists(pic) else ""))

    panels = [{"type": "bar", "y": "index", "label": "difficulty index (ước lượng)", "max": 100, "height": 160, "lines": [{"y": "local", "name": "rolling median"}]}]
    data = {"order": [c["o"] for c in cards], "tier": [c["f"] for c in cards], "index": index, "local": local}
    for k, g in list(meas.items())[:3]:
        data[k] = [g(x) for x in levels]
        panels.append({"type": "bar", "y": k, "label": k, "height": 80})
    spec = {"x": "order", "title": "Difficulty curve", "data": data, "panels": panels,
            "markers": [{"at": o, "label": "+" + "+".join(ms[:2])} for o, ms in sorted(debut.items()) if o > 1] if trusted else [],
            "category": {"field": "tier", "names": {"0": "Normal", "1": label or "Hard"}}, "presets": [[1, 30], [1, 100]], "link": "#L{x}", "linkTarget": "_self"}

    def js(v):
        return json.dumps(v, ensure_ascii=False).replace("</", "<\\/")

    title = f"{F['game']['name']} — {len(cards)} level".replace("<", "")
    if not trusted:
        title += " (thứ tự chơi chưa chắc)"
    page = open(TEMPLATE, encoding="utf8").read()
    for key, val in (("__TITLE__", title), ("__SPEC__", js(spec)), ("__DATA__", js(cards)), ("__ELEMENTS__", js(sorted(names))), ("__METRICS__", js(list(meas)))):
        page = page.replace(key, val)
    target = os.path.join(out, "levels.html")
    open(target, "w", encoding="utf8").write(page)
    log(f"  levels.html: {len(cards)} level, {sum(bool(c['img']) for c in cards)} có ảnh, {sum(bool(c['note']) for c in cards)} có kịch bản")
    return target
