"""Mermaid → PNG flowcharts for the Jemmidk4 GDD flow sheets.

    png = render(mmd, out_dir)                       # mmdc when installed, built-in Pillow renderer otherwise
    book.flow("Flowcharts", "Thắng level", png, text, "[code]")   # gddlib.Book.flow puts it in the Sơ đồ cell

Write charts as `flowchart LR` with these classes (Jemmidk4 palette):
  start / end  :::io     decision {…}:::q     good outcome :::ok     fail / loss :::bad     money / ads :::pay
Edges: `A --> B`, `A -- Có --> B`, `A -->|Có| B`. One statement per line (chains `A --> B --> C` are fine).
A branch the build does not prove gets `[inferred]` in its label.
"""
import hashlib, json, os, re, shutil, subprocess

PALETTE = {  # class: (fill, stroke)
    "io": ("#DCE6F0", "#5B7480"), "q": ("#F6EBD3", "#A98748"), "ok": ("#DDEBE3", "#5E8F6E"),
    "bad": ("#F3DDD9", "#B0605A"), "pay": ("#F6E6D2", "#B98750"), "": ("#F4F7F6", "#5B7480"),
}
INK, LINE = "#2B3A3F", "#5B7480"   # soft slate / sage palette, same as the workbooks
CFG = {"theme": "base", "flowchart": {"curve": "basis", "nodeSpacing": 28, "rankSpacing": 34, "padding": 8},
       "themeVariables": {"fontFamily": "Segoe UI, Arial", "fontSize": "15px", "primaryColor": PALETTE[""][0],
                          "primaryBorderColor": LINE, "primaryTextColor": INK, "lineColor": LINE, "edgeLabelBackground": "#FFFFFF"}}
CLASSES = "\n".join(f"classDef {k} fill:{f},stroke:{s},color:{INK};" for k, (f, s) in PALETTE.items() if k)


def render(mmd, out_dir, width=1100, engine="auto"):
    """Return a PNG path (cached by content). engine: auto | mmdc | builtin."""
    os.makedirs(out_dir, exist_ok=True)
    src = mmd.strip() + "\n" + CLASSES
    h = hashlib.sha1(src.encode()).hexdigest()[:12]
    png = os.path.join(out_dir, f"flow_{h}.png")
    if os.path.exists(png):
        return png
    if engine in ("auto", "mmdc") and shutil.which("mmdc"):
        mf, cf = os.path.join(out_dir, f"flow_{h}.mmd"), os.path.join(out_dir, "mermaid_cfg.json")
        open(mf, "w", encoding="utf-8").write(src); json.dump(CFG, open(cf, "w"))
        r = subprocess.run(["mmdc", "-i", mf, "-o", png, "-c", cf, "-b", "white", "-s", "2", "-w", str(width)],
                           capture_output=True, text=True, shell=os.name == "nt")
        if r.returncode == 0 and os.path.exists(png):
            return png
        if engine == "mmdc":
            raise RuntimeError(f"mermaid failed for {mf}:\n{r.stderr[-800:]}")
    if engine == "mmdc":
        raise RuntimeError("mmdc not found: npm i -g @mermaid-js/mermaid-cli")
    draw_builtin(mmd, png)
    return png


# ------------------------------------------------------------------------------------------- builtin renderer
NODE = re.compile(r'^\s*([A-Za-z0-9_]+)\s*(\(\[.*?\]\)|\(\(.*?\)\)|\[\[.*?\]\]|\[.*?\]|\{.*?\}|\(.*?\))?\s*(?::::([A-Za-z0-9_]+))?')
ARROW = re.compile(r'^\s*(?:--\s*(.+?)\s*-->|-->\s*\|(.+?)\||-\.\s*(.+?)\s*\.->|-\.->|==>|-->)\s*')


def _parse(mmd):
    nodes, edges, order = {}, [], []

    def node(s):
        m = NODE.match(s)
        if not m or not m.group(1):
            return None, s
        nid, raw, cls = m.group(1), m.group(2), m.group(3)
        if nid not in nodes:
            nodes[nid] = dict(label=nid, shape="box", cls=""); order.append(nid)
        if raw:
            shape = "diamond" if raw.startswith("{") else "round" if raw.startswith("(") else "box"
            nodes[nid].update(label=raw.strip("[](){}\"").replace("<br>", "\n").replace("<br/>", "\n"), shape=shape)
        if cls:
            nodes[nid]["cls"] = cls
        return nid, s[m.end():]

    for line in mmd.splitlines():
        line = line.strip()
        if not line or line.startswith(("flowchart", "graph", "classDef", "%%", "style", "linkStyle", "subgraph", "end")):
            continue
        m = re.match(r"class\s+([\w,]+)\s+(\w+)", line)
        if m:
            for nid in m.group(1).split(","):
                nodes.setdefault(nid, dict(label=nid, shape="box", cls=""))["cls"] = m.group(2)
            continue
        a, rest = node(line)
        while a and rest.strip():
            am = ARROW.match(rest)
            if not am:
                break
            label = (am.group(1) or am.group(2) or am.group(3) or "").strip().strip('"')
            b, rest = node(rest[am.end():])
            if not b:
                break
            edges.append((a, b, label)); a = b
    return nodes, edges, order


def _layout(nodes, edges, order):
    depth = {n: 0 for n in order}
    for _ in range(len(order)):
        changed = False
        for a, b, _l in edges:
            if order.index(b) > order.index(a) and depth[b] < depth[a] + 1:
                depth[b] = depth[a] + 1; changed = True
        if not changed:
            break
    cols = {}
    for n in order:
        cols.setdefault(depth[n], []).append(n)
    return depth, cols


def _wrap(text, font, maxw, draw):
    out = []
    for para in text.split("\n"):
        words, cur = para.split(), ""
        for w in words:
            t = (cur + " " + w).strip()
            if draw.textlength(t, font=font) <= maxw:
                cur = t
            else:
                if cur:
                    out.append(cur)
                cur = w
        out.append(cur)
    return out


def _font(size, bold=False):
    from PIL import ImageFont
    for f in (("segoeuib.ttf" if bold else "segoeui.ttf"), ("arialbd.ttf" if bold else "arial.ttf"), "DejaVuSans.ttf"):
        for d in ("", "C:/Windows/Fonts/", "/usr/share/fonts/truetype/dejavu/", "/Library/Fonts/"):
            try:
                return ImageFont.truetype(d + f, size)
            except OSError:
                pass
    return ImageFont.load_default()


def draw_builtin(mmd, png, scale=2):
    from PIL import Image, ImageDraw
    nodes, edges, order = _parse(mmd)
    if not nodes:
        raise ValueError("no nodes found in mermaid text")
    depth, cols = _layout(nodes, edges, order)
    S = scale; f = _font(13 * S); fs = _font(11 * S)
    tmp = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    BW, PAD, GX, GY = 170 * S, 10 * S, 70 * S, 26 * S
    size = {}
    for n, d in nodes.items():
        lines = _wrap(d["label"], f, BW - 2 * PAD - (30 * S if d["shape"] == "diamond" else 0), tmp)
        h = len(lines) * 17 * S + 2 * PAD + (24 * S if d["shape"] == "diamond" else 0)
        size[n] = (BW, max(h, 40 * S), lines)
    colh = {c: sum(size[n][1] for n in ns) + GY * (len(ns) - 1) for c, ns in cols.items()}
    skips = [e for e in edges if depth[e[1]] - depth[e[0]] != 1]       # jumps and back edges get their own lane
    LANE = 16 * S; top = 20 * S + len([e for e in skips if depth[e[1]] > depth[e[0]]]) * LANE
    bot = 20 * S + len([e for e in skips if depth[e[1]] <= depth[e[0]]]) * LANE
    body = max(colh.values())
    H = int(top + body + bot); W = int(len(cols) * (BW + GX) - GX + 40 * S)
    img = Image.new("RGB", (W, H), "white"); dr = ImageDraw.Draw(img)
    pos = {}
    for c, ns in cols.items():
        x = 20 * S + c * (BW + GX); y = top + (body - colh[c]) / 2
        for n in ns:
            w, h, _ = size[n]; pos[n] = (x, y, x + w, y + h); y += h + GY
    labels, up, down = [], 0, 0
    for a, b, label in edges:
        ax0, ay0, ax1, ay1 = pos[a]; bx0, by0, bx1, by1 = pos[b]
        if (a, b, label) not in skips:
            p0, p1 = (ax1, (ay0 + ay1) / 2), (bx0, (by0 + by1) / 2)
            mid = (p0[0] + p1[0]) / 2
            pts = [p0, (mid, p0[1]), (mid, p1[1]), p1]
            tri = [p1, (p1[0] - 9 * S, p1[1] - 5 * S), (p1[0] - 9 * S, p1[1] + 5 * S)]
            lpos = (mid, (p0[1] + p1[1]) / 2 if abs(p0[1] - p1[1]) > 30 * S else p0[1])
        elif depth[b] > depth[a]:   # forward jump: over the top
            up += 1; ly = top - up * LANE
            fx = 0.5 if nodes[a]['shape'] == 'diamond' else 0.7; tx = 0.5 if nodes[b]['shape'] == 'diamond' else 0.3
            p0, p1 = (ax0 + (ax1 - ax0) * fx, ay0), (bx0 + (bx1 - bx0) * tx, by0)
            pts = [p0, (p0[0], ly), (p1[0], ly), p1]
            tri = [p1, (p1[0] - 5 * S, p1[1] - 9 * S), (p1[0] + 5 * S, p1[1] - 9 * S)]
            lpos = ((p0[0] + p1[0]) / 2, ly)
        else:                       # back edge: under the bottom
            down += 1; ly = H - bot + down * LANE
            p0, p1 = ((ax0 + ax1) / 2, ay1), ((bx0 + bx1) / 2, by1)
            pts = [p0, (p0[0], ly), (p1[0], ly), p1]
            tri = [p1, (p1[0] - 5 * S, p1[1] + 9 * S), (p1[0] + 5 * S, p1[1] + 9 * S)]
            lpos = ((p0[0] + p1[0]) / 2, ly)
        dr.line(pts, fill=LINE, width=2 * S, joint="curve"); dr.polygon(tri, fill=LINE)
        if label:
            labels.append((lpos, label))
    for n, d in nodes.items():
        x0, y0, x1, y1 = pos[n]; fill_c, stroke = PALETTE.get(d["cls"], PALETTE[""])
        if d["shape"] == "diamond":
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            dr.polygon([(cx, y0), (x1, cy), (cx, y1), (x0, cy)], fill=fill_c, outline=stroke, width=2 * S)
        else:
            dr.rounded_rectangle([x0, y0, x1, y1], (18 if d["shape"] == "round" or d["cls"] == "io" else 6) * S,
                                 fill=fill_c, outline=stroke, width=2 * S)
        lines = size[n][2]; ty = (y0 + y1) / 2 - (len(lines) - 1) * 17 * S / 2
        for i, ln in enumerate(lines):
            dr.text(((x0 + x1) / 2, ty + i * 17 * S), ln, fill=INK, font=f, anchor="mm")
    for (lx, ly), label in labels:  # labels last so no line crosses them
        tw = dr.textlength(label, font=fs)
        dr.rounded_rectangle([lx - tw / 2 - 5 * S, ly - 10 * S, lx + tw / 2 + 5 * S, ly + 10 * S], 5 * S, fill="white", outline=LINE)
        dr.text((lx, ly), label, fill=INK, font=fs, anchor="mm")
    img.save(png)
    return png
