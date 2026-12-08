"""Block Out! (Grand Games style 'LM' boards: BMS blocks, DMS doors, CMS cells). Field names from the IL2CPP dump."""
from PIL import Image, ImageDraw, ImageFont

COL = [(235, 64, 64), (56, 140, 250), (255, 205, 40), (76, 195, 80), (160, 88, 220), (255, 140, 35), (244, 112, 185), (40, 72, 190),
       (30, 196, 196), (24, 134, 66), (240, 242, 248), (62, 62, 72)]
S, K = 40, 3          # cell size in the output, supersampling


def matches(rec):
    b = rec.get("board") if isinstance(rec, dict) else None
    return isinstance(b, dict) and all(k in b for k in ("BMS", "DMS", "CMS"))


def _p(m):
    return (m.get("x", m.get("X", 0)), m.get("y", m.get("Y", 0)))


def _cells(m):
    return {_p(p) for p in m.get("BPMS") or []}


def _dark(c, f=0.68):
    return tuple(int(v * f) for v in c)


def _light(c, f=0.35):
    return tuple(int(v + (255 - v) * f) for v in c)


def render(rec, path):
    b = rec["board"]
    cells = {_p(c["BPM"]) for c in b.get("CMS") or []}
    doors = b.get("DMS") or []
    used = set(cells)
    for d in doors:
        used |= _cells(d)
    used |= {_p(g["BPM"]) for g in b.get("GMS") or [] if "BPM" in g}
    x0, x1 = min(x for x, _ in used), max(x for x, _ in used)
    y0, y1 = min(y for _, y in used), max(y for _, y in used)
    u = S * K
    pad = u // 3
    im = Image.new("RGB", ((x1 - x0 + 1) * u + 2 * pad, (y1 - y0 + 1) * u + 2 * pad), (38, 44, 68))
    dr = ImageDraw.Draw(im)
    big = ImageFont.truetype("arialbd.ttf", int(u * 0.46))
    small = ImageFont.truetype("arialbd.ttf", int(u * 0.28))

    def box(c):
        x, y = (c[0] - x0) * u + pad, (y1 - c[1]) * u + pad
        return x, y, x + u, y + u

    def blob(group, inset, fill, radius, dy=0):
        """one rounded shape covering a polyomino, no seams."""
        for c in group:
            ax, ay, bx, by = box(c)
            dr.rounded_rectangle([ax + inset, ay + inset + dy, bx - inset, by - inset + dy], radius, fill=fill)
        for (x, y) in group:
            ax, ay, bx, by = box((x, y))
            right, down = (x + 1, y) in group, (x, y - 1) in group
            if right:
                dr.rectangle([bx - inset - radius, ay + inset + dy, bx + inset + radius, by - inset + dy], fill=fill)
            if down:
                dr.rectangle([ax + inset, by - inset - radius + dy, bx - inset, by + inset + radius + dy], fill=fill)
            if right and down and (x + 1, y - 1) in group:
                dr.rectangle([bx - inset - radius, by - inset - radius + dy, bx + inset + radius, by + inset + radius + dy], fill=fill)

    def centre(group):
        """middle of the cell nearest the shape's centre, so labels never fall outside the shape."""
        mx = sum(x for x, _ in group) / len(group)
        my = sum(y for _, y in group) / len(group)
        c = min(group, key=lambda p: (abs(p[0] - mx) + abs(p[1] - my), -p[1], p[0]))
        ax, ay, bx, by = box(c)
        return (ax + bx) / 2, (ay + by) / 2

    def label(xy, text, font=big, fill="white", stroke=(20, 22, 35)):
        dr.text(xy, str(text), font=font, fill=fill, anchor="mm", stroke_width=K * 2, stroke_fill=stroke)

    # floor and frame
    blob(cells, -u // 7, (112, 122, 160), u // 5)
    for c in cells:
        ax, ay, bx, by = box(c)
        dr.rectangle([ax, ay, bx, by], fill=(58, 66, 98))
        dr.rounded_rectangle([ax + 2 * K, ay + 2 * K, bx - 2 * K, by - 2 * K], u // 8, fill=(68, 77, 112))
    # doors: a thick bar hugging the board edge
    for d in doors:
        group = _cells(d)
        c0 = next(iter(group))
        if d.get("IH"):
            down = (c0[0], c0[1] - 1) in cells
        else:
            left = (c0[0] - 1, c0[1]) in cells
        xs, ys = [box(c)[0] for c in group], [box(c)[1] for c in group]
        ax, ay, bx, by = min(xs), min(ys), max(xs) + u, max(ys) + u
        t = int(u * 0.46)
        if d.get("IH"):
            ay, by = (by - t, by) if down else (ay, ay + t)
            ax, bx = ax + 2 * K, bx - 2 * K
        else:
            ax, bx = (ax, ax + t) if left else (bx - t, bx)
            ay, by = ay + 2 * K, by - 2 * K
        col = COL[d.get("BCT", 0) % 12]
        dr.rounded_rectangle([ax, ay, bx, by], u // 7, fill=col, outline=_dark(col), width=2 * K)
        mid = ((ax + bx) / 2, (ay + by) / 2)
        if d.get("DIC"):
            label(mid, d["DIC"], small)
        elif d.get("DHS"):
            label(mid, "★", small, (255, 240, 120))
        elif d.get("TBD"):
            label(mid, f"⟳{d['TBD']}", small)
    for w in b.get("IWMS") or []:
        group = _cells(w)
        blob(group, 3 * K, (28, 32, 52), u // 8)
        blob(group, 7 * K, (126, 136, 170), u // 10)
    for e in b.get("EMS") or []:
        for c in _cells(e):
            ax, ay, bx, by = box(c)
            dr.rectangle([ax + 4 * K, ay + 4 * K, bx - 4 * K, by - 4 * K], outline=(255, 196, 60), width=2 * K)
    # blocks
    for m in b.get("BMS") or []:
        group = _cells(m)
        col = COL[m.get("BCT", 0) % 12]
        blob(group, 3 * K, _dark(col), u // 5, 2 * K)
        blob(group, 3 * K, _light(col), u // 5, -K)
        blob(group, 5 * K, col, u // 6)
        if m.get("ILE"):
            inner = COL[m.get("LBCT", 0) % 12]
            blob(group, 12 * K, _dark(col, 0.8), u // 8)
            blob(group, 14 * K, inner, u // 10)
        cx, cy = centre(group)
        ice = m.get("BIC", 0)
        if ice:
            blob(group, 6 * K, (178, 222, 248), u // 6)
            blob(group, 11 * K, _light(col, 0.45), u // 8)
            label((cx, cy), ice)
        if m.get("BAD"):
            horizontal = m["BAD"] == 1
            n = u * 0.32
            ex, ey = (n, 0) if horizontal else (0, n)
            for width, ink in ((9 * K, _dark(col, 0.45)), (4 * K, (255, 255, 255))):
                dr.line([cx - ex, cy - ey, cx + ex, cy + ey], fill=ink, width=width)
                for s in (1, -1):
                    tip = (cx + s * ex, cy + s * ey)
                    h = u * 0.13
                    a = (tip[0] - s * h, tip[1] - h) if horizontal else (tip[0] - h, tip[1] - s * h)
                    c = (tip[0] - s * h, tip[1] + h) if horizontal else (tip[0] + h, tip[1] - s * h)
                    dr.line([a, tip, c], fill=ink, width=width, joint="curve")
        marks = [t for t, on in (("★", m.get("BHS")), ("K", (m.get("KID") or 0) > 0), ("L", (m.get("LID") or 0) > 0),
                                 (f"B{m.get('BD')}", (m.get("BD") or 0) > 0)) if on]
        if marks:
            label((cx, cy + (u * 0.28 if ice else 0)), " ".join(marks), small, (255, 240, 120))
    # curtains cover what is below them
    for cur in b.get("CLMS") or []:
        group = _cells(cur)
        if not group:
            continue
        blob(group, 2 * K, (96, 58, 34), u // 6)
        blob(group, 5 * K, (160, 104, 62), u // 8)
        for c in group:
            ax, ay, bx, by = box(c)
            for k in (1, 2):
                x = ax + k * u // 3
                dr.line([x, ay + 7 * K, x, by - 7 * K], fill=(136, 86, 50), width=2 * K)
        label(centre(group), cur.get("CLC", ""))
    for g in b.get("GMS") or []:
        if "BPM" in g:
            ax, ay, bx, by = box(_p(g["BPM"]))
            dr.rounded_rectangle([ax + 4 * K, ay + 4 * K, bx - 4 * K, by - 4 * K], u // 6, fill=(34, 38, 62), outline=(255, 196, 60), width=2 * K)
            label(((ax + bx) / 2, (ay + by) / 2), f"+{len(g.get('GBMS') or [])}", small, (255, 214, 90))
    im.resize((im.width // K, im.height // K), Image.LANCZOS).save(path, optimize=True)
