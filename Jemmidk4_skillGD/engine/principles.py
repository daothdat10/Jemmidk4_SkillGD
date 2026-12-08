"""Auto draft of the two principle sheets ('Nguyên lý level', 'Nguyên lý mechanic') from decoded level JSON.

Generic across games: only counts, flags, type fields, counters and anchor coordinates are used. Nothing is
claimed about moves or traps (no game rules here); an agent adds board reading and pictures afterwards.
A principle is emitted only when the data passes its threshold.
"""
import collections, json, os, re, statistics as S

from openpyxl.styles import Alignment, Font, PatternFill

LEVEL_HEAD = ["#", "Nguyên lý", "Cách bố trí level", "Ví dụ minh họa", "Ví dụ chi tiết và cách đọc bàn", "Căn cứ", "Ảnh level"]
MECH_HEAD = ["#", "Nguyên lý đặt mechanic", "Đặt ở đâu", "Bẫy / cái khó tạo ra", "Ví dụ chi tiết và cách đọc bàn", "Căn cứ", "Ảnh level"]
NEED = "chưa có (cần đọc bàn)"
NOPIC = "chưa có (cần ảnh)"
SKIP = re.compile(r"(?i)^m_|camera|rotation|scale|colou?r|guid|(^|_)id$|index|version|seed|offset")
TYPEKEY = re.compile(r"(?i)(type|kind|element|obstacle|mechanic|blocker)$")
COUNTKEY = re.compile(r"(?i)(count|counter)$")
HARDKEY = re.compile(r"(?i)hardness|difficulty(type|level)?$|level_?type$|is_?(super_?)?hard")
NOTHING = (None, 0, False, "", "0", "None", "none", "Default")


def _xy(item):
    for k, v in [("", item)] + list(item.items()):
        if isinstance(v, dict) and (k == "" or re.search(r"(?i)pos|coord|cell", k)):
            x, y = v.get("x", v.get("X")), v.get("y", v.get("Y"))
            if isinstance(x, (int, float)) and isinstance(y, (int, float)):
                return float(x), float(y)
    return None


class Level:
    def __init__(self, order, name, data):
        self.order, self.name = order, name
        self.mech = collections.Counter()      # mechanic -> how many
        self.size = collections.Counter()      # list name -> items
        self.num = {}                          # numeric setting -> value
        self.items = []                        # (xy, set of mechanics)
        self.counters = collections.defaultdict(list)
        self.hard = None
        self._walk(data, "", 0)
        self._positions()

    def _walk(self, obj, path, depth):
        if depth > 6 or not isinstance(obj, dict):
            return
        for k, v in obj.items():
            k = str(k)
            if SKIP.search(k):
                continue
            short = k.strip("_") or k
            p = f"{path}.{short}" if path else short
            if HARDKEY.search(k) and isinstance(v, (str, int, float, bool)):
                self.hard = (self.hard or v) if isinstance(v, bool) else v
                continue
            if isinstance(v, dict):
                self._walk(v, p, depth + 1)
            elif isinstance(v, list):
                if not v:
                    continue
                self.size[short] += len(v)
                if all(isinstance(x, dict) for x in v):
                    for x in v:
                        self._item(x, short, depth)
                else:
                    self.mech[short] += len(v)
            elif isinstance(v, bool):
                if v:
                    self.mech[short] += 1
            elif isinstance(v, (int, float)) and depth <= 2:
                self.num[short] = v
                if v and re.search(r"(?i)^(has|is)_?[A-Z_]|enabled|active", short):
                    self.mech[short] += 1

    def _item(self, item, listname, depth):
        found = {}
        stack = [(item, 0)]
        while stack:
            d, lvl = stack.pop()
            for k, v in d.items():
                k = str(k)
                if SKIP.search(k):
                    continue
                short = k.strip("_") or k
                if isinstance(v, dict) and lvl < 2:
                    stack.append((v, lvl + 1))
                elif isinstance(v, list) and v:
                    self.size[f"{listname}.{short}"] += len(v)
                elif TYPEKEY.search(k) and isinstance(v, (int, str)) and v not in NOTHING:
                    found[f"{listname}: {short}={v}"] = d
                elif isinstance(v, bool) and v or (re.match(r"(?i)_*(has|is)_?[A-Z_]", k) and v not in NOTHING):
                    found[f"{listname}: {short}"] = d
        for m, owner in found.items():
            self.mech[m] += 1
            for k, v in owner.items():
                if COUNTKEY.search(str(k)) and isinstance(v, (int, float)) and v > 0:
                    self.counters[m].append(v)
        xy = _xy(item)
        if xy:
            self.items.append((xy, set(found)))
        self.mech.setdefault(listname, 0)
        self.mech[listname] += 1

    def _positions(self):
        out = []
        if len(self.items) >= 4:
            xs, ys = [p[0] for p, _ in self.items], [p[1] for p, _ in self.items]
            x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
            if x1 > x0 and y1 > y0:
                out = [(x in (x0, x1) or y in (y0, y1), m) for (x, y), m in self.items]
        self.items = out


def load(levels_dir, meta):
    """-> (levels in play order, order_is_trustworthy, number of files that failed)"""
    names = {r["order"]: r["name"] for r in meta.get("rows", [])}
    folder = os.path.join(levels_dir, "json")
    levels, bad = [], 0
    for fn in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        try:
            order = int(fn.split("_", 1)[0])
            data = json.load(open(os.path.join(folder, fn), encoding="utf8"))
            levels.append(Level(order, names.get(order) or fn[5:-5], data))
        except Exception:
            bad += 1
    levels.sort(key=lambda x: x.order)
    # play order: one distinct number per name, otherwise variants / unknown order
    nums = [re.findall(r"\d+", x.name) for x in levels]
    last = [int(n[-1]) for n in nums if n]
    trusted = bool(levels) and len(set(last)) >= 0.97 * len(levels)
    if trusted and len(last) == len(levels):
        levels = [x for _, x in sorted(zip(last, levels), key=lambda t: t[0])]
        for i, x in enumerate(levels, 1):
            x.order = i
    return levels, trusted, bad


def hard_set(levels):
    vals = collections.Counter(x.hard for x in levels if x.hard is not None)
    if not 2 <= len(vals) <= 6:
        return set(), ""
    if any(isinstance(v, str) for v in vals):
        hv = {v for v in vals if re.search(r"(?i)hard|boss|extreme|crazy", str(v))}
        label = "/".join(map(str, hv))
    else:
        common = vals.most_common(1)[0][0]
        hv = {v for v in vals if v > common}
        label = f"độ khó > {common}"
    got = {x.order for x in levels if x.hard in hv}
    return (got, label) if 0 < len(got) < 0.45 * len(levels) else (set(), "")


def _med(vals):
    vals = list(vals)
    return S.median(vals) if vals else 0


def _f(v):
    return f"{v:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def measures(levels):
    """name -> getter, for counts and settings that vary across most levels."""
    out = {}
    n = len(levels)
    for kind, attr in (("số", "size"), ("", "num")):
        keys = collections.Counter(k for x in levels for k in getattr(x, attr))
        for k, c in keys.most_common():
            if c < 0.6 * n:
                continue
            get = (lambda x, k=k, attr=attr: getattr(x, attr).get(k, 0))
            if len({get(x) for x in levels}) >= 4:
                out[f"{kind} {k}".strip()] = get
    return dict(list(out.items())[:8])


def mechanics(levels):
    """-> [(name, [levels having it])] ordered by debut; identical sets and always-present parts are dropped."""
    have = collections.defaultdict(list)
    for x in levels:
        for m, c in x.mech.items():
            if c:
                have[m].append(x)
    n = len(levels)
    seen, out = set(), []
    for m, xs in sorted(have.items(), key=lambda t: (t[1][0].order, ":" not in t[0], len(t[0]))):
        key = tuple(x.order for x in xs)
        if len(xs) < 3 or len(xs) > 0.9 * n or key in seen:
            continue
        seen.add(key)
        out.append((m, xs))
    return out[:40]


def level_rows(levels, trusted, hard, hard_label, meas, mech):
    rows = []

    def add(group, name, layout, example, lv, evidence):
        rows.append((group, [name, layout, example, f"Level {lv.order} ({lv.name}): " + ", ".join(f"{k} {_f(g(lv))}" for k, g in list(meas.items())[:4]) + f". {NEED}.",
                             f"[data] tự động · {evidence}", NOPIC]))

    n = len(levels)
    normal = [x for x in levels if x.order not in hard]
    if trusted and n >= 30:
        for k, g in meas.items():
            a, b = _med(map(g, levels[:5])), _med(map(g, levels))
            if b > 0 and a <= 0.65 * b:
                add("Mở đầu", f"Mở đầu ít '{k}'", f"5 level đầu giữ '{k}' thấp rồi mới tăng.", f"{_f(a)} so với {_f(b)}", levels[0], f"trung vị L1–5 = {_f(a)}, toàn game = {_f(b)}")
            t = n // 3
            c, d = _med(map(g, levels[:t])), _med(map(g, levels[-t:]))
            if c > 0 and d >= 1.2 * c:
                add("Tiến trình", f"'{k}' tăng theo tiến trình", f"Level về sau có nhiều '{k}' hơn.", f"{_f(c)} → {_f(d)}", levels[-1], f"trung vị 1/3 đầu = {_f(c)}, 1/3 cuối = {_f(d)}")
    if hard:
        hs = [x for x in levels if x.order in hard]
        flat = []
        for k, g in meas.items():
            a, b = _med(map(g, normal)), _med(map(g, hs))
            if a <= 0:
                continue
            r = b / a
            if r >= 1.15 or r <= 0.85:
                word = "nhiều hơn" if r > 1 else "ít hơn"
                add("Level khó", f"Level khó có '{k}' {word}", f"Chỉnh '{k}' khi dựng level {hard_label}.", f"{_f(a)} → {_f(b)}", max(hs, key=g) if r > 1 else min(hs, key=g), f"trung vị Normal = {_f(a)}, {hard_label} = {_f(b)} ({len(hs)} level)")
            else:
                flat.append(f"'{k}' {_f(a)} → {_f(b)}")
        if flat:
            add("Level khó", "Có những thứ level khó không đổi", "Giữ gần như level thường.", "; ".join(flat[:4]), hs[0], "trung vị Normal → khó: " + "; ".join(flat))
        if trusted:
            share = len(hs) / n
            digit, c = collections.Counter(x.order % 10 for x in hs).most_common(1)[0]
            add("Nhịp", "Level khó rải theo nhịp", f"Khoảng {share:.0%} level mang nhãn {hard_label}.", f"Đuôi {digit} hay gặp nhất ({c}/{len(hs)})", hs[0], f"{len(hs)}/{n} level; đuôi {digit}: {c}")
            by = {x.order: x for x in levels}
            pairs = [(x, by[x.order + 1]) for x in hs if x.order + 1 in by and x.order + 1 not in hard]
            for k, g in meas.items():
                a, b = _med(g(p) for p, _ in pairs), _med(g(q) for _, q in pairs)
                if pairs and a > 0 and b <= 0.85 * a:
                    add("Nhịp", f"Sau level khó thì '{k}' hạ xuống", "Đặt level nhẹ hơn ngay sau đỉnh.", f"{_f(a)} → {_f(b)}", pairs[0][1], f"trung vị level khó = {_f(a)}, level kế = {_f(b)} ({len(pairs)} cặp)")
                    break
    if trusted and meas and mech:
        k, g = next(iter(meas.items()))
        by = {x.order: x for x in levels}
        easier = total = 0
        for _, xs in mech:
            d = xs[0].order
            near = [g(by[i]) for i in range(d - 5, d + 6) if i != d and i in by]
            if d > 5 and near:
                total += 1
                easier += g(by[d]) < _med(near)
        if total >= 3 and easier >= 0.6 * total:
            add("Dạy cơ chế", "Debut cơ chế trên bàn gọn hơn xung quanh", f"Level giới thiệu có '{k}' thấp hơn các level lân cận.", f"{easier}/{total} lần debut", mech[-1][1][0], f"so '{k}' của level debut với trung vị ±5 level")
    return rows


def mech_rows(levels, trusted, hard, hard_label, meas, mech):
    rows = []
    n = len(levels)
    all_items = [i for x in levels for i in x.items]
    base_edge = S.mean(e for e, _ in all_items) if all_items else None
    by = {x.order: x for x in levels}
    for name, xs in mech:
        first = xs[0]
        group = f"{name} · {'từ level ' + str(first.order) if trusted else 'có trong'} · {len(xs)}/{n} level"
        per = _med(x.mech[name] for x in xs)

        def add(title, where, effect, evidence, lv=first):
            rows.append((group, [title, where, effect, f"Level {lv.order} ({lv.name}): {lv.mech[name]} lần xuất hiện. {NEED}.", f"[data] tự động · {evidence}", NOPIC]))

        mine = [e for e, m in all_items if name in m]
        if base_edge is not None and len(mine) >= 20:
            r = S.mean(mine)
            if r - base_edge >= 0.1:
                add("Ưu tiên đặt ở rìa", f"{r:.0%} nằm ở rìa vùng có vật.", NEED, f"rìa: {r:.0%} so với mức chung {base_edge:.0%} ({len(mine)} vật, theo toạ độ neo)")
            elif base_edge - r >= 0.1:
                add("Ưu tiên đặt phía trong", f"Chỉ {r:.0%} nằm ở rìa.", NEED, f"rìa: {r:.0%} so với mức chung {base_edge:.0%} ({len(mine)} vật, theo toạ độ neo)")
            else:
                add("Không ưu tiên vị trí", "Rìa hay trong đều như vật thường.", NEED, f"rìa: {r:.0%} so với mức chung {base_edge:.0%} ({len(mine)} vật)")
        vals = [v for x in xs for v in x.counters.get(name, [])]
        if len(vals) >= 5:
            add("Gắn con số đếm", f"Số trung vị {_f(_med(vals))}, từ {_f(min(vals))} đến {_f(max(vals))}.", "suy luận: vật bị khóa cho tới khi bộ đếm đạt số này.", f"{len(vals)} giá trị counter")
        teach = ""
        if trusted and meas and first.order > 1:
            k, g = next(iter(meas.items()))
            near = [g(by[i]) for i in range(first.order - 5, first.order + 6) if i != first.order and i in by]
            teach = f"'{k}' = {_f(g(first))}, trung vị ±5 level = {_f(_med(near))}"
        add("Cách đưa vào", f"Thường {_f(per)} lần mỗi level." + (f" Debut level {first.order}." if trusted else ""), NEED, teach or f"trung vị số lần = {_f(per)}")
        if hard:
            span = [x for x in levels if not trusted or x.order >= first.order]
            a = [name in x.mech for x in span if x.order not in hard]
            b = [name in x.mech for x in span if x.order in hard]
            if a and len(b) >= 5:
                ra, rb = S.mean(a), S.mean(b)
                word = "Level khó dùng nhiều hơn" if rb - ra >= 0.08 else "Level khó dùng ít hơn" if ra - rb >= 0.08 else "Level khó không dùng dày hơn"
                add(word, f"Có mặt ở {ra:.0%} level thường và {rb:.0%} level khó.", NEED, f"Normal {ra:.0%} → {hard_label} {rb:.0%}")
    return rows


def _sheet(wb, title, index, head, rows, notes):
    ws = wb.create_sheet(title, index)
    for col, (h, w) in enumerate(zip(head, (6, 34, 36, 30, 52, 44, 18)), 1):
        c = ws.cell(1, col, h)
        c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F2E4D")
        c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.column_dimensions["ABCDEFG"[col - 1]].width = w
    r, n, current = 1, 0, None
    for group, vals in rows:
        if group != current:
            current, r = group, r + 1
            ws.cell(r, 1, group).font = Font(bold=True, size=12)
            ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=7)
            ws.cell(r, 1).fill = PatternFill("solid", fgColor="FFF2CC")
        r, n = r + 1, n + 1
        for col, v in enumerate([n] + vals, 1):
            c = ws.cell(r, col, v)
            if isinstance(v, str):
                c.data_type = "s"          # level data must never turn into a formula
            c.alignment = Alignment(wrap_text=True, vertical="top")
    for text in notes:
        r += 1
        ws.cell(r, 2, text).alignment = Alignment(wrap_text=True, vertical="top")
        ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=7)
        ws.row_dimensions[r].height = 32
    ws.freeze_panes = "A2"
    return n


AGENT_FILE = "principles_agent.json"
FIELDS = ("name", "layout", "example", "detail", "evidence")


def brief(lv):
    """Compact digest for an agent: everything counted, nothing to open by hand."""
    if lv.get("blocker") or lv.get("warning") or not lv.get("csv"):
        return {"error": lv.get("blocker") or lv.get("warning") or "không có dữ liệu level"}
    levels, trusted, bad = load(os.path.dirname(lv["csv"]), lv)
    if len(levels) < 10:
        return {"error": f"chỉ đọc được {len(levels)} level"}
    hard, label = hard_set(levels)
    meas, mech = measures(levels), mechanics(levels)
    normal = [x for x in levels if x.order not in hard]
    hs = [x for x in levels if x.order in hard]
    line = lambda rows: [f"{g} | {v[0]} | {v[4].split('· ', 1)[-1]}" for g, v in rows]
    return {"levels": len(levels), "failed": bad, "play_order_trusted": trusted, "hard_label": label, "hard_count": len(hs),
            "hard_examples": [x.order for x in hs[:8]],
            "measures_normal_hard": {k: [_med(map(g, normal)), _med(map(g, hs)) if hs else None] for k, g in meas.items()},
            "mechanics": [{"name": m, "debut": xs[0].order, "levels": len(xs)} for m, xs in mech],
            "draft_level": line(level_rows(levels, trusted, hard, label, meas, mech)),
            "draft_mechanic": line(mech_rows(levels, trusted, hard, label, meas, mech))[:60]}


def board(lv, number, max_items=60):
    """One level, compacted for board reading: lists as short strings."""
    levels, _, _ = load(os.path.dirname(lv["csv"]), lv)
    hit = next((x for x in levels if x.order == number), None)
    if not hit:
        return {"error": f"không có level {number}"}
    folder = os.path.join(os.path.dirname(lv["csv"]), "json")
    path = next(os.path.join(folder, f) for f in os.listdir(folder) if f.endswith(".json") and hit.name[:50].replace(" ", "_") == f.split("_", 1)[1][:-5])
    data = json.load(open(path, encoding="utf8"))

    def short(v, depth=0):
        if isinstance(v, dict):
            if set(v) <= {"x", "y", "z"}:
                return ",".join(_f(v[k]) if isinstance(v[k], float) else str(v[k]) for k in v if k != "z")
            return {k.strip("_"): short(x, depth + 1) for k, x in v.items()
                    if not k.startswith("m_") and x not in (None, 0, False, "", [], {}) and depth < 5}
        if isinstance(v, list):
            return [json.dumps(short(x, depth + 1), ensure_ascii=False, separators=(",", ":")).replace('"', "") for x in v[:max_items]]
        return v

    return {"level": number, "name": hit.name, "data": short(data)}


def add_sheets(wb, lv):
    """Insert both sheets after Overview. -> (level principle count, mechanic principle count)"""
    levels, trusted, bad = ([], False, 0)
    if lv.get("csv") and not lv.get("blocker") and not lv.get("warning"):
        levels, trusted, bad = load(os.path.dirname(lv["csv"]), lv)
    notes, a, b = [], [], []
    if len(levels) < 10:
        notes.append("CẢNH BÁO: " + (lv.get("blocker") or lv.get("warning") or f"chỉ đọc được {len(levels)} level, không đủ để rút nguyên lý. Nguồn: {lv.get('source', 'không có')}"))
    else:
        hard, label = hard_set(levels)
        meas, mech = measures(levels), mechanics(levels)
        a = level_rows(levels, trusted, hard, label, meas, mech)
        b = mech_rows(levels, trusted, hard, label, meas, mech)
        notes.append(f"Bản nháp tự động từ {len(levels)} level ({lv.get('source')}); {bad} file không đọc được. Tên trường giữ như trong game. "
                     "Chưa kiểm tra ý nghĩa từng trường, chưa chơi thử: cần người hoặc agent đọc bàn, thêm ảnh và loại dòng vô nghĩa.")
        if not trusted:
            notes.append("CẢNH BÁO: không xác định được thứ tự chơi (tên level trùng số hoặc có biến thể) nên bỏ các nguyên lý về mở đầu, nhịp và debut.")
        if not hard:
            notes.append("Không thấy trường đánh dấu level khó nên không so sánh Hard với Normal.")
    agent = {}
    path = os.path.join(os.path.dirname(lv["csv"]), AGENT_FILE) if lv.get("csv") else ""
    if path and os.path.exists(path):
        agent = json.load(open(path, encoding="utf8"))
    out = []
    for title, index, head, draft, key in (("Nguyên lý level", 1, LEVEL_HEAD, a, "level_rows"), ("Nguyên lý mechanic", 2, MECH_HEAD, b, "mechanic_rows")):
        written = agent.get(key)
        rows, foot, pics = draft, notes, []
        if written:
            rows, foot = [], ["Do agent viết trên số liệu tool đo; nhãn nguồn ghi ở cột Căn cứ."]
            for r in sorted(written, key=lambda r: [w["group"] for w in written].index(r["group"])):
                pic = os.path.join(os.path.dirname(path), "img", f"level_{r.get('level')}.png")
                pics.append(pic if os.path.exists(pic) else None)
                detail = (f"Level {r['level']}: " if r.get("level") else "") + str(r.get("detail", ""))
                rows.append((r["group"], [str(r.get("name", "")), str(r.get("layout", "")), str(r.get("example", "")), detail, str(r.get("evidence", "")), "" if pics[-1] else NOPIC]))
        out.append(_sheet(wb, title, index, head, rows, foot))
        if any(pics):
            _pictures(wb[title], pics)
    return tuple(out)


def _pictures(ws, pics):
    from openpyxl.drawing.image import Image
    data_rows = [r for r in range(2, ws.max_row + 1) if isinstance(ws.cell(r, 1).value, int)]
    for r, pic in zip(data_rows, pics):
        if pic:
            im = Image(pic)
            k = min(120 / im.width, 150 / im.height)
            im.width, im.height = int(im.width * k), int(im.height * k)
            ws.add_image(im, f"G{r}")
            ws.row_dimensions[r].height = 118
