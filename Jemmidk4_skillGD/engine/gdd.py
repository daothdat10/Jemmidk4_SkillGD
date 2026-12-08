"""Stage 7: fill the GDD template set of skills/jemmidk4-gdd-builder from the extracted facts.

Besides the workbooks it writes <out>/gdd_layout.json (header columns, first data row, labelled cells per sheet),
which mcp_server.py uses to name and fill the cells still marked NA."""
import collections, csv, datetime, glob, json, os, re, subprocess, sys

import openpyxl
from openpyxl.chart import LineChart, Reference
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.utils import get_column_letter as L

from . import BUILDER, log, progress, principles
from .flowchart import render

sys.path.insert(0, os.path.join(BUILDER, "scripts"))
from gddlib import anchor, clear_rows, note, put, table_rows          # noqa: E402
from flowchart import place                                            # noqa: E402  (skill's cell placer)

TEMPLATES = os.path.join(BUILDER, "templates", "ProjectName_GDD")
NA = "chưa có (cần chơi)"
NO = "không có"
CODE, DATA, INF, PLAY = "[code]", "[data]", "[inferred]", "[play]"
BALANCE, DESIGN, RESOURCE = "ProjectName_Balance_Data_Config", "ProjectName_Design_docs", "ProjectName_Resource_Order"
BOOKS = {   # short name -> (template path, output folder)
    "Quy chuẩn GDD": ("ProjectName_Quy_chuan_GDD.xlsx", ""),
    "Core Gameplay": (f"{DESIGN}/ProjectName_Core_Gameplay.xlsx", "[{g}] Design docs"),
    "Monetize": (f"{DESIGN}/ProjectName_Monetize.xlsx", "[{g}] Design docs"),
    "Feature": (f"{DESIGN}/ProjectName_Feature_and_Liveops/ProjectName_Feature_Name.xlsx", "[{g}] Design docs/[{g}] Feature & Liveops"),
    "Remote Config": (f"{BALANCE}/ProjectName_Remote_Config.xlsx", "[{g}] Balance - Data - Config"),
    "Level Design & Optimize": (f"{BALANCE}/ProjectName_Level_Design_and_Optimize.xlsx", "[{g}] Balance - Data - Config"),
    "Resource Order": (f"{RESOURCE}/ProjectName_Resource_Order.xlsx", "[{g}] Resource Order"),
}
LAYOUT = {}


def safe(name):
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", str(name)).strip(" .")[:60] or "App"


class Formula(str):
    """A formula written by this module (strings from the build are never run as formulas)."""


def clean(v):
    """Strings from the build must not break the file or turn into formulas."""
    if not isinstance(v, str) or isinstance(v, Formula):
        return v
    v = ILLEGAL_CHARACTERS_RE.sub("", v)[:30000]
    return "'" + v if v.startswith("=") else v


def pretty(n):
    s = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", str(n).replace("_", " ")).strip()
    return (s[:1].upper() + s[1:])[:60]


class Book:
    def __init__(self, kind, game, out, feature=None):
        tpl, folder = BOOKS[kind]
        self.wb = openpyxl.load_workbook(os.path.join(TEMPLATES, tpl))
        g = safe(game)
        self.short = safe(feature) if feature else kind
        fn = f"[{g}] - {self.short}.xlsx" if feature else f"[{g}] {kind}.xlsx"
        self.path = os.path.join(out, f"[{g}] GDD", folder.format(g=g), fn)
        self.layout = LAYOUT.setdefault(self.short, {})

    def ws(self, name):
        return self.wb[name]

    def sheet_layout(self, sheet):
        return self.layout.setdefault(sheet, {"cells": {}})

    def cell(self, sheet, ref, value, label):
        """One labelled card value."""
        put(self.ws(sheet), ref, clean(value))
        self.sheet_layout(sheet)["cells"][label] = anchor(self.ws(sheet), ref).coordinate

    def flow(self, sheet, ref, mmd, flowdir):
        try:
            place(self.ws(sheet), ref, render(mmd, flowdir), text=INF + "\n" + mmd)
        except Exception as e:
            log(f"  ! flowchart {sheet}!{ref}: {e}")
            put(self.ws(sheet), ref, clean(INF + "\n" + mmd))

    def table(self, sheet, first, headers, rows, key):
        """Replace the template's example rows with `rows` ([{header: value}]). headers = {header: column letter}."""
        ws = self.ws(sheet)
        for m in list(ws.merged_cells.ranges):          # multi-row example merges would swallow data rows
            if m.min_row >= first and m.max_row > m.min_row:
                ws.unmerge_cells(str(m))
        if ws.max_row >= first:
            clear_rows(ws, first, ws.max_row)
        if rows:
            table_rows(ws, first, first, len(rows))
        for i, row in enumerate(rows):
            for h, v in row.items():
                if v is not None:
                    anchor(ws, f"{headers[h]}{first + i}").value = clean(v)
        self.sheet_layout(sheet).update(headers=headers, first_row=first, key=headers[key])

    def save(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        self.wb.save(self.path)
        return self.path


def cols(*names, start="A"):
    return {n: L(ord(start) - 64 + i) for i, n in enumerate(names) if n}


# ------------------------------------------------------------------ flows (Mermaid)
def gameplay_flows(F):
    nm = F["game"]["name"]
    return {
        "core": f"""flowchart LR
S([Bắt đầu level {nm}]):::io --> T[Người chơi thao tác trên bàn chơi]
T --> V{{Thao tác hợp lệ? [inferred]}}:::q
V -- Có --> A[Cập nhật bàn chơi + feedback]
V -- Không --> X[Phản hồi từ chối]:::bad
X --> T
A --> W{{Đủ điều kiện thắng?}}:::q
W -- Có --> WIN([Thắng]):::ok
W -- Không --> L{{Hết nước đi / hết giờ?}}:::q
L -- Có --> LOSE([Thua]):::bad
L -- Không --> T""",
        "win": """flowchart LR
W([Hoàn thành mục tiêu]):::io --> R[Nhận thưởng coin theo loại level]
R --> Q{Có nút x thưởng rewarded?}:::q
Q -- Có --> X[Xem quảng cáo nhân thưởng]:::pay
Q -- Không --> N[Màn tiếp]
X --> N
N --> I{Đến lượt interstitial?}:::q
I -- Có --> AD[Interstitial]:::pay
I -- Không --> H([Level tiếp]):::ok
AD --> H""",
        "lose": """flowchart LR
L([Hết nước đi / hết giờ]):::io --> Q{Có revive?}:::q
Q -- Không --> LOSE([Mất 1 tim / chơi lại]):::bad
Q -- Có --> R[Popup revive]
R --> C{Đủ coin?}:::q
C -- Có --> PAY[Trả coin, tiếp tục]:::ok
C -- Không --> A{Có rewarded?}:::q
A -- Có --> AD[Xem quảng cáo hồi sinh]:::pay
A -- Không --> LOSE
AD --> PAY""",
        "start": """flowchart LR
S([Bấm Play]):::io --> Q{Còn tim?}:::q
Q -- Có --> P([Vào level]):::ok
Q -- Không --> H[Popup hết tim]
H --> A{Chọn}:::q
A -- Xem ad --> AD[Rewarded +1 tim]:::pay
A -- Coin --> C[Mua tim bằng coin]:::pay
A -- Đóng --> W([Chờ hồi tim]):::bad
AD --> P
C --> P""",
        "retry": """flowchart LR
R([Bấm Retry]):::io --> L[Trừ 1 tim]:::bad
L --> Q{Còn tim?}:::q
Q -- Có --> P([Chơi lại]):::ok
Q -- Không --> H[Popup hết tim]:::pay""",
        "home": """flowchart LR
H([Mở Home]):::io --> Q{Tim chưa đầy?}:::q
Q -- Có --> T[Đồng hồ hồi tim]
Q -- Không --> F([Hiện FULL]):::ok
T --> B[Nút + mở Heart Shop]:::pay""",
    }


def feature_flows(n):
    return {
        ("Join Feature", "C3"): f"flowchart LR\nS([Thắng level]):::io --> Q{{Đủ level mở {n} và bật remote? [inferred]}}:::q\nQ -- Có --> U[Icon {n} xuất hiện]:::ok\nQ -- Không --> N([Ẩn]):::bad",
        ("Join Feature", "C4"): f"flowchart LR\nS([Bấm icon {n}]):::io --> P[Mở màn hình {n}]\nP --> J{{Đủ điều kiện tham gia? [inferred]}}:::q\nJ -- Có --> OK([Vào {n}]):::ok\nJ -- Không --> X[Thông báo điều kiện]:::bad",
        ("Join Feature", "C5"): f"flowchart LR\nS([Hết thời hạn {n}]):::io --> Q{{Có chu kỳ mới? [inferred]}}:::q\nQ -- Có --> R[Reset tiến độ]:::ok\nQ -- Không --> E([Kết thúc]):::bad",
        ("Mechanic", "C3"): f"flowchart LR\nS([Hoàn thành level]):::io --> T[Cộng token {n} [inferred]]\nT --> C{{Đạt mốc thưởng?}}:::q\nC -- Có --> R[Mở thưởng]:::ok\nC -- Không --> N([Chơi tiếp])",
        ("Mechanic", "C4"): f"flowchart LR\nS([Mở mốc thưởng {n}]):::io --> Q{{Đủ token?}}:::q\nQ -- Có --> G[Nhận thưởng]:::ok\nQ -- Không --> W([Chưa đủ]):::bad",
    }


def how(F, raw):
    idx = F.get("class_index", {})
    ci = idx.get(raw) or next((v for k, v in idx.items() if raw.lower() in k.lower()), None)
    return f"class {ci['name']}: " + ", ".join(ci["methods"][:6]) if ci and ci.get("methods") else NA


GENERIC = {"lv": "level", "rw": "reward", "bst": "booster", "af": "after"}
STOP = {"n", "name", "sec", "day", "cap", "start", "config", "show", "limit"}


def tokens(s):
    return {GENERIC.get(x, x) for x in re.split(r"[_<>\s.]", str(s).lower()) if x and not x.isdigit() and x not in STOP}


# ------------------------------------------------------------------ workbooks
def core_gameplay(F, lv, out, flowdir, today):
    G, boosters, blockers = F["game"]["name"], F["boosters"], F["blockers"]
    b = Book("Core Gameplay", G, out)
    flows = gameplay_flows(F)
    h = cols("Ngày chỉnh sửa", "Người chỉnh sửa", "Lý do chỉnh sửa", "Nội dung chỉnh sửa")
    b.table("Edit History", 2, h, [{"Ngày chỉnh sửa": today, "Người chỉnh sửa": "Jemmidk4 (tự động)", "Lý do chỉnh sửa": "Tạo từ teardown",
            "Nội dung chỉnh sửa": f"{F['game']['package']} {F['game']['build']} · nhãn [data] [code] [inferred] [play]"}], "Ngày chỉnh sửa")

    s = "Core Gameplay"
    b.cell(s, "A5", "[inferred] 1. Người chơi thao tác trên bàn chơi → 2. kiểm tra hợp lệ → 3. cập nhật bàn → 4. đủ điều kiện = thắng, "
                    "hết nước / giờ = thua → 5. coin → booster / revive → level tiếp (cần chơi để xác nhận)", "Core loop")
    b.flow(s, "J5", flows["core"], flowdir)
    b.cell(s, "A23", NA, "Control")
    b.cell(s, "C31", NA, "Win Condition")
    b.flow(s, "A35", flows["win"], flowdir)
    b.cell(s, "C67", NA, "Lose Condition")
    b.flow(s, "A71", flows["lose"], flowdir)
    labels = {55: "Reward Level Normal", 56: "Reward Level Hard", 57: "Reward Level Super Hard", 58: "Multiplier Normal", 59: "Multiplier Hard",
              60: "Multiplier Super Hard", 61: "Reward win start level", 62: "Reward win button right side", 92: "Revive cost 1", 93: "Revive cost 2",
              94: "Revive cost 3+", 95: "Revive reward 1", 96: "Revive reward 2", 97: "Revive reward 3+", 98: "Revive unlock level",
              99: "Coin threshold reward", 100: "Revive IAP level", 101: "Revive reward limit per level", 102: "Revive reward limit per day"}
    for r, label in labels.items():
        b.cell(s, f"C{r}", NA, label)

    ws = b.ws("Core Mechanic")
    clear_rows(ws, 5, 12)
    b.cell("Core Mechanic", "A5", NA, "Màn hình Gameplay")
    b.cell("Core Mechanic", "C5", NA, "Element")
    h = {"Các cơ chế": "A", "Ảnh minh họa": "C", "Mô tả": "E", "Anim": "K", "Fx": "L", "Sfx": "M"}
    b.table("Core Mechanic", 16, h, [{"Các cơ chế": x, "Mô tả": f"[code] {how(F, x)}", "Anim": NA, "Fx": NA, "Sfx": NA} for x in F["systems"][:40]], "Các cơ chế")

    h = cols("Booster name", "Icon", "Level Unlock", "Detail", "Edge Cases", "Activate", "Text mô tả", "Bonus tut", "Khi mua", "Price 1", "Price 3",
             "Sell Amount", "Level active Reward", "Reward ad per level", "Reward ad per day", "Coin threshold", "Description", "Ref", "Note")
    b.table("Booster", 3, h, [{"Booster name": x["name"], "Level Unlock": NA, "Detail": how(F, x["raw"]), "Edge Cases": NA, "Price 1": NA,
            "Note": f"[code] enum {x['enum']} = {x['value']}" + ("" if x["live"] else " · không thấy controller → DEAD [inferred]")} for x in boosters], "Booster name")
    h = cols("STT", "Blocker name", "Idea", "Level Unlock", "Điều kiện gỡ", "Tương tác Booster", "Tương tác Blocker", "Thua do Blocker?", "Revive",
             "Anim", "Fx", "SFX", "Description", "Ref", "Note")
    b.table("Blocker", 3, h, [{"STT": i, "Blocker name": x["name"], "Level Unlock": NA, "Điều kiện gỡ": how(F, x["raw"]), "Thua do Blocker?": NA,
            "Note": f"[code] enum {x['enum']} = {x['value']}" + ("" if x["live"] else " · DEAD [inferred]")} for i, x in enumerate(blockers, 1)], "Blocker name")

    for ref, key in (("C9", "start"), ("C10", "retry"), ("C11", "home")):
        b.flow("Heart", ref, flows[key], flowdir)
    for r, label in {16: "Heart max", 17: "Heart max battle pass", 19: "refillTime", 20: "rewardRefillPerDay", 21: "rewardRefillCoinThreshold",
                     22: "refillPrice", 23: "refillAmount"}.items():
        b.cell("Heart", f"H{r}", NA, label)
    heart = [x for x in F["systems"] if re.search(r"(?i)heart|life|lives|energy|stamina", x)]
    for ref, label in (("C20", "Refill Heart (IAA)"), ("C22", "Refill Heart (Coin)"), ("C24", "Unlimited Heart")):
        b.cell("Heart", ref, NA, label)
    b.cell("Heart", "C25", "[code] class: " + ", ".join(heart[:4]) if heart else "không thấy class heart/life [code]", "Warning Heart ingame")

    tut = [c for c in F.get("class_index", {}) if re.search(r"(?i)tutorial|guide|tuto|finger|hint", c)]
    h = cols("Tut", "Level", "Mục tiêu", "Thời điểm Trigger", "Step", "Action", "Popup", "Force tap", "Text", "Tracking Event")
    b.table("Tutorial", 2, h, [{"Tut": pretty(c), "Level": NA, "Mục tiêu": NA, "Thời điểm Trigger": NA, "Popup": c if tut else NO, "Force tap": NA, "Text": NA}
                               for c in tut[:20] or ["Tutorial core"]], "Tut")
    h = cols("Level index", "Mechanic", "Feature", "Events", "Monetization", "Remote Config")
    b.table("Progression", 3, h, [{"Level index": r["order"]} for r in (lv.get("rows") or [])[:3000]], "Level index")
    return b.save()


def monetize(F, out):
    gm, boosters = F["game"], F["boosters"]
    b = Book("Monetize", gm["name"], out)
    h = cols("Item", "Price per unit", "Selling amount", "Price per transaction", "Levels", "Levels with ads")
    sinks = [f"Mua {x['name']}" for x in boosters[:12]] + ["Revive", "Hồi tim", "Mở slot"]
    b.table("Currency", 4, h, [{"Item": x, "Price per unit": NA, "Selling amount": NA} for x in sinks], "Item")
    b.cell("Currency", "E3", NA, "Reward per level")
    b.cell("Currency", "F3", NA, "Reward ads multiply")

    shop, android, ios = [], [], []
    for p in F["iap"][:300]:
        pid = p.get("id", ""); pn = pretty(re.sub(r"^.*\.", "", pid))
        kind = "No Ads" if re.search(r"(?i)noad|removead", pid) else "Coin" if re.search(r"(?i)coin|gold|gem", pid) else \
            "Pass" if re.search(r"(?i)pass|sub|vip", pid) else "Bundle"
        ptype = "NON_CONSUMABLE" if kind == "No Ads" else "SUBSCRIPTION" if kind == "Pass" else "CONSUMABLE"
        shop.append({"Tên gói": pn, "Product ID": pid, "Loại gói": kind, "Price ($)": NA, "Trạng thái": "live",
                     "Note": f"[code] {p.get('source', '')}; giá cần lấy từ store công khai"})
        android.append({"package_name": gm["package"], "product_id": pid, "title": pn, "description": f"{pn} ({kind})", "price_usd": NA})
        ios.append({"bundle_id": gm["package"], "product_id": pid, "name": pn, "description": f"{pn} ({kind})", "product_type": ptype,
                    "base_price": NA, "review_note": "[inferred] iOS chưa kiểm, suy từ product id Android"})
    ws = b.ws("Shop and Packs")
    clear_rows(ws, 3, 3)
    h = {"Tên gói": "A", "Product ID": "B", "Loại gói": "C", "Active": "D", "Price ($)": "E", "Trạng thái": "Q", "Note": "R"}
    b.table("Shop and Packs", 4, h, shop, "Product ID")
    b.table("Data_IAP (Android)", 2, cols("package_name", "product_id", "title", "description", "price_usd", "price_note"), android, "product_id")
    b.table("Data_IAP (iOS)", 2, cols("bundle_id", "product_id", "name", "description", "product_type", "base_price", "locale", "review_note"), ios, "product_id")

    offers = [c for c in list(F.get("class_index", {})) + [x["name"] for x in F["screens"]] if re.search(r"(?i)offer|starter|special|sale|deal", c)]
    h = cols("Tên gói", "Hình ảnh", "Vị trí xuất hiện", "Tính chất", "Điều kiện trigger", "Cooldown show", "Cooldown offer")
    b.table("Offer", 3, h, [{"Tên gói": pretty(o), "Vị trí xuất hiện": o, "Tính chất": NA, "Điều kiện trigger": NA} for o in sorted(set(offers))[:30]], "Tên gói")

    ads = []
    for a in F["ads"][:60]:
        n = a.get("name", "")
        typ = "Rewarded" if re.search(r"(?i)reward", n) else "Inter" if re.search(r"(?i)inter", n) else "Banner" if re.search(r"(?i)banner", n) \
            else "AOA" if re.search(r"(?i)aoa|appopen|app_open", n) else "Khác"
        ads.append((typ, n, f"{a.get('source', '')} {a.get('value', '')}".strip()))
    ads += [("SDK", x, "AndroidManifest / dex") for x in F["sdks"] if re.search(r"(?i)applovin|admob|ironsource|unity ads|audience|mintegral|pangle|vungle|inmobi|chartboost|bidmachine|fyber", x)]
    h = cols("Type Ad", "Vị trí xuất hiện", "Level Unlock", "Session Unlock", "Count Check", "Capping (s)", "Note")
    b.table("IAA", 9, h, [{"Type Ad": t, "Vị trí xuất hiện": n, "Level Unlock": NA, "Capping (s)": NA, "Note": "[code] " + s} for t, n, s in ads], "Vị trí xuất hiện")
    return b.save()


def remote_config(F, out):
    b = Book("Remote Config", F["game"]["name"], out)
    ws, keys = b.ws("Sheet1"), F["remote_keys"]
    group = ""
    for r in range(3, 86):
        group = ws[f"C{r}"].value or group
        param = ws[f"F{r}"].value
        if not param:
            continue
        toks = tokens(param)
        if len(toks) <= 2:
            toks |= tokens(str(anchor(ws, f"E{r}").value or group).split("\n")[0])
        best, score = None, 0
        for k in keys:
            sc = len(toks & tokens(k["key"]))
            if sc > score:
                best, score = k, sc
        hit = best if best and score >= max(2, len(toks) - 1) else None
        anchor(ws, f"I{r}").value = None                     # template's example JSON
        ws[f"B{r}"].value = bool(hit)
        ws[f"H{r}"].value = clean(hit["value"] or NA) if hit else NO
        ws[f"K{r}"].value = clean(f"{hit['key']} [{'data' if hit['value'] else 'inferred'}]") if hit else None
    b.sheet_layout("Sheet1").update(headers={"Paramater Key": "F", "Value": "H", "Note": "K"}, first_row=3, key="F")
    put(ws, "A87", "KEY CỦA GAME (toàn bộ, lấy từ build)", bold=True, wrap=False)
    for r, k in enumerate(keys[:600], 88):
        for col, v in (("A", r - 87), ("F", k["key"]), ("H", k["value"] or NA), ("J", pretty(k["key"])),
                       ("K", f"[{'data' if k['value'] else 'inferred'}] {k['source']}")):
            ws[f"{col}{r}"].value = clean(v)
    return b.save()


def scenario_columns(ws, lv, rows):
    """Columns M-O of 'Level order': designer read, board picture, mechanics the picture does not show."""
    from copy import copy
    from openpyxl.drawing.image import Image
    from openpyxl.styles import Alignment
    if not lv.get("csv"):
        return
    folder = os.path.dirname(lv["csv"])
    path = os.path.join(folder, "scenarios.json")
    if not os.path.exists(path):
        return
    reads = {r["o"]: r for r in json.load(open(path, encoding="utf8"))}
    heads = [("M", "Kịch bản", 60), ("N", "Ảnh level", 22)]
    if any(r.get("miss") for r in reads.values()):
        heads.append(("O", "Cơ chế chưa vẽ trong ảnh", 28))
    for col, title, width in heads:
        ws[f"{col}1"]._style = copy(ws["L1"]._style)
        ws[f"{col}1"] = title
        ws.column_dimensions[col].width = width
    for i, r in enumerate(rows, 2):
        read = reads.get(int(r["order"]))
        if not read:
            continue
        for col, value in (("M", read["note"]), ("O", read.get("miss"))):
            if value:
                ws[f"{col}{i}"] = clean(value)
                ws[f"{col}{i}"].alignment = Alignment(wrap_text=True, vertical="top")
        pic = os.path.join(folder, "img", f"level_{r['order']}.png")
        if os.path.exists(pic):
            im = Image(pic)
            k = min(140 / im.width, 170 / im.height)
            im.width, im.height = int(im.width * k), int(im.height * k)
            ws.add_image(im, f"N{i}")
            ws.row_dimensions[i].height = max(im.height * 0.75 + 6, 60)


def level_design(F, lv, out):
    b = Book("Level Design & Optimize", F["game"]["name"], out)
    rows = (lv.get("rows") or [])[:3000]
    metrics = ((lv.get("metrics") or [])[:6] + (lv.get("flags") or [])[:2])[:8]
    blocked = lv.get("blocker") or ""
    over = [{"STT": i, "Factor": m, "Mô tả": f"trường dữ liệu level '{m}'", "Tool": "levels_summary.csv [data]"} for i, m in enumerate(metrics, 1)]
    if blocked or not rows:
        over.insert(0, {"STT": "!", "Factor": "CẢNH BÁO", "Mô tả": blocked or f"không giải được level: {lv.get('source', NO)}", "Tool": DATA})
    b.table("Overview", 3, cols("STT", "Factor", "Mô tả", "Tool"), over, "Factor")
    data = {}
    if rows and lv.get("csv"):
        data = {int(r["order"]): r for r in csv.DictReader(open(lv["csv"], encoding="utf8"))}
    h = {"Level": "A", "Reference": "B", "Variant": "C", "Type": "F", "eDiff curve": "G", "Check": "K", "Note": "L"}
    n, k = len(rows), len(metrics)
    index_col = L(3 + k + 1)
    kind = {}
    if lv.get("csv"):
        try:
            loaded, _, _ = principles.load(os.path.dirname(lv["csv"]), lv)
            hard, _ = principles.hard_set(loaded)
            by_name = {x.name: x for x in loaded}
            for r in rows:
                x = by_name.get(r["name"])
                if x and x.order in hard:
                    kind[r["order"]] = "Hard"
        except Exception as e:
            log(f"  ! không đọc được cờ Hard: {e}")
    order = [{"Level": r["order"], "Reference": r["name"], "Type": kind.get(r["order"], "Normal"),
              "eDiff curve": Formula(f"=Data!{index_col}{i}") if k else NA} for i, r in enumerate(rows, 2)]
    b.table("Level order", 2, h, order, "Level")
    try:
        scenario_columns(b.ws("Level order"), lv, rows)
    except Exception as e:
        log(f"  ! không ghi được cột kịch bản: {e}")

    wd, wt = b.ws("Data"), b.ws("Trọng số")
    if rows and metrics:
        wd.append(["Level", "Level id", "Type"] + [clean(m) for m in metrics] + ["eDiff index"])
        wt.append(["Metric"] + [clean(m) for m in metrics])
        wt.append(["Weight"] + [1] * k)
        wt.append(["Min"] + [f"=MIN(Data!{L(4 + i)}2:{L(4 + i)}{n + 1})" for i in range(k)])
        wt.append(["Max"] + [f"=MAX(Data!{L(4 + i)}2:{L(4 + i)}{n + 1})" for i in range(k)])
        for i, r in enumerate(rows, 2):
            d = data.get(int(r["order"]), {})
            vals = []
            for m in metrics:
                try:
                    f = float(d.get(m, 0)); vals.append(int(f) if f.is_integer() else f)
                except (ValueError, OverflowError):
                    vals.append(0)
            terms = "+".join(f"'Trọng số'!{L(2 + j)}$2*IFERROR(({L(4 + j)}{i}-'Trọng số'!{L(2 + j)}$3)/('Trọng số'!{L(2 + j)}$4-'Trọng số'!{L(2 + j)}$3),0)"
                             for j in range(k))
            wd.append([r["order"], clean(r["id"]), kind.get(r["order"], "Normal")] + vals + [f"={terms}"])
        chart = LineChart(); chart.title = "eDiff theo thứ tự chơi"; chart.width, chart.height = 30, 12
        chart.add_data(Reference(wd, min_col=3 + k + 1, min_row=1, max_row=n + 1), titles_from_data=True)
        b.ws("Curve").add_chart(chart, "A1")
    else:
        wd["A1"] = wt["A1"] = b.ws("Curve")["A1"] = f"{NO}: {blocked or lv.get('source', 'không giải được level')}"
    for s in ("Optimize Timeline", "Optimize Level", "Optimize Data"):
        b.ws(s)["A1"] = f"không áp dụng: cần analytics của game. Nguồn level: {lv.get('source', NO)}"
    try:
        n_level, n_mech = principles.add_sheets(b.wb, lv)
        log(f"  Nguyên lý (nháp tự động): {n_level} level, {n_mech} mechanic")
    except Exception as e:                       # the rest of the workbook must still be written
        log(f"  ! không sinh được sheet nguyên lý: {e}")
    return b.save()


def feature_book(F, f, out, flowdir, today):
    name = f["name"]
    b = Book("Feature", F["game"]["name"], out, feature=name)
    b.table("Changelog", 2, cols("Sprint", "Date", "Detail", "Owner"),
            [{"Sprint": "S1", "Date": today, "Detail": "Tạo từ teardown tự động", "Owner": "Jemmidk4 (tự động)"}], "Sprint")
    b.cell("Overview", "B3", name, "Feature name")
    b.cell("Overview", "B5", NA, "Enable")
    b.cell("Overview", "B6", NA, "Motivation")
    b.cell("Overview", "B7", NA, "Level Unlock")
    b.cell("Overview", "B8", NA, "Duration")
    b.cell("Overview", "C10", NA, "Start time")
    b.cell("Overview", "E10", NA, "End time")
    b.cell("Overview", "B4", f"[code] {'live' if f['live'] else 'off'} · class / màn hình: {', '.join(f['classes'])}", "Hình ảnh minh họa")
    for (sheet, ref), mmd in feature_flows(name).items():
        b.flow(sheet, ref, mmd, flowdir)
    h = cols("Mốc", "Token Required", "Level Required", "Coin")
    b.table("Rewards", 3, h, [{"Mốc": 1, "Token Required": NA, "Level Required": NA, "Coin": NA}], "Mốc")
    h = cols("Tut", "Mục tiêu", "Step", "Action", "Popup", "Force tap", "Text", "Tracking Event")
    b.table("Tutorial", 2, h, [{"Tut": "Unlock", "Mục tiêu": f"Giới thiệu {name}", "Step": 1, "Text": NA}], "Tut")
    ws = b.ws("Tracking"); ws["A1"], ws["B1"] = "Event", "Tham số"
    b.table("Tracking", 2, cols("Event", "Tham số"), [{"Event": NA, "Tham số": NA}], "Event")
    return b.save()


def resource_order(F, scan, out, today):
    G, names = F["game"]["name"], (scan or {}).get("names", {})
    b = Book("Resource Order", G, out)
    sheets = ["Element Order", "Screen Order", "Booster", "Blocker", "AnimFX Order", "SoundFX Order"]
    h = cols("STT", "Ngày yêu cầu", "Người yêu cầu", "Vị trí", "Task", "Sprint", "Deadline")
    b.table("Overview", 2, h, [{"STT": i, "Ngày yêu cầu": today, "Người yêu cầu": "Teardown (tham khảo)", "Vị trí": s,
                                "Task": f"Tham khảo {s.lower()} của {G}"} for i, s in enumerate(sheets, 1)], "Vị trí")
    for r in range(2, 8):
        b.cell("Artstyle", f"C{r}", NA, str(b.ws("Artstyle")[f"B{r}"].value))
    h = cols("STT", "Element", "Mô tả art", "References", "Note", "Status")
    b.table("Element Order", 2, h, [{"STT": i, "Element": n, "Mô tả art": NA, "Note": "[data] asset trong build", "Status": "Tham khảo"}
                                    for i, n in enumerate((names.get("sprite") or names.get("texture") or [])[:150], 1)], "Element")
    h = {"STT": "A", "Screen": "B", "Thành phần & Mô tả": "D", "Text trong screen": "E", "Status": "I"}
    b.table("Screen Order", 2, h, [{"STT": i, "Screen": x["name"], "Thành phần & Mô tả": f"[code] {x['kind']}: theo class trong dump",
                                    "Text trong screen": NA, "Status": "Tham khảo"} for i, x in enumerate(F["screens"][:150], 1)], "Screen")
    for sheet, items in (("Booster", F["boosters"]), ("Blocker", F["blockers"])):
        h = cols("Stt", sheet, "Icon", "Mô tả chung logic", "Asset Type", "Asset", "Status")
        b.table(sheet, 2, h, [{"Stt": i, sheet: x["name"], "Mô tả chung logic": how(F, x["raw"]), "Asset Type": "2D", "Asset": x["raw"],
                               "Status": "Tham khảo"} for i, x in enumerate(items, 1)], sheet)
    anims = [(n, "AnimationClip") for n in names.get("animation", [])[:150]] + [(n, "Particle") for n in names.get("particle", [])[:50]]
    h = cols("STT", "Tên Anim/FX", "Type", "Mô tả chi tiết", "References", "Assign", "Status")
    b.table("AnimFX Order", 2, h, [{"STT": i, "Tên Anim/FX": n, "Type": t, "Mô tả chi tiết": NA, "Status": "Tham khảo"} for i, (n, t) in enumerate(anims, 1)], "Tên Anim/FX")
    h = cols("STT", "Ngữ cảnh", "Loại", "Mô tả", "Reference", "Tên SoundFX", "Status", "Note")
    b.table("SoundFX Order", 2, h, [{"STT": i, "Ngữ cảnh": NA, "Loại": "SFX", "Tên SoundFX": n, "Status": "Tham khảo", "Note": DATA}
                                    for i, n in enumerate(names.get("audio", [])[:250], 1)], "Tên SoundFX")
    return b.save()


def standards(F, out, saved):
    G = F["game"]["name"]
    b = Book("Quy chuẩn GDD", G, out)
    first = b.wb.worksheets[0]
    items = [os.path.basename(p)[:-5] for p in saved]
    b.table(first.title, 4, cols("STT", "Type", "Name"), [{"STT": i, "Type": "Teardown", "Name": n} for i, n in enumerate(items, 1)], "Name")
    members = b.wb.worksheets[1]
    clear_rows(members, 2, members.max_row)
    members["B2"] = "(nội bộ: team tự điền)"
    for ws in b.wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value, str):
                    c.value = c.value.replace("[ProjectName]", f"[{G}]").replace("[Project]", f"[{G}]")
    b.wb.worksheets[-1]["A1"] = "Nhãn nguồn: [data] dữ liệu giải được · [code] tên class/method · [inferred] suy luận · [play] thấy khi chơi"
    return b.save()


# ------------------------------------------------------------------ main
def build(F, info, scan, lv, out, work):
    G, keys = F["game"]["name"], F["remote_keys"]
    today = datetime.date.today().isoformat()
    flowdir = os.path.join(out, "_flows")
    LAYOUT.clear()
    progress(70, "GDD · Core Gameplay"); saved = [core_gameplay(F, lv, out, flowdir, today)]
    progress(76, "GDD · Monetize"); saved.append(monetize(F, out))
    progress(80, "GDD · Remote Config"); saved.append(remote_config(F, out))
    progress(84, "GDD · Level Design & Optimize"); saved.append(level_design(F, lv, out))
    progress(88, "GDD · Feature & Liveops")
    features = F["features"][:15]
    saved += [feature_book(F, f, out, flowdir, today) for f in features]
    progress(92, "GDD · Resource Order"); saved.append(resource_order(F, scan, out, today))
    standards(F, out, saved)
    json.dump(LAYOUT, open(os.path.join(out, "gdd_layout.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    def cat(name, file, sheet, col, start, items, **kw):
        return dict(name=name, file=file, sheet=sheet, cols=[col], start_row=start, items=[clean(x) for x in items], **kw)

    rows = (lv.get("rows") or [])[:3000]
    categories = [
        cat("boosters", "Core Gameplay", "Booster", "A", 3, [x["name"] for x in F["boosters"]]),
        cat("blockers", "Core Gameplay", "Blocker", "B", 3, [x["name"] for x in F["blockers"]]),
        cat("screens", "Resource Order", "Screen Order", "B", 2, [x["name"] for x in F["screens"][:150]]),
        cat("product ids", "Monetize", "Shop and Packs", "B", 4, [p["id"] for p in F["iap"][:300]]),
        cat("remote keys", "Remote Config", "Sheet1", "F", 88, [k["key"] for k in keys[:600]]),
        cat("levels", "Level Design & Optimize", "Level order", "A", 2, [str(r["order"]) for r in rows], exact=True),
        dict(name="features", file_per_item="* - {item}.xlsx", items=[safe(f["name"]) for f in features]),
    ]
    inv = dict(game=G, categories=[c for c in categories if c["items"]] or [cat("game", "Core Gameplay", "Edit History", "D", 2, [F["game"]["package"]])])
    root = os.path.join(out, f"[{safe(G)}] GDD")
    ipath = os.path.join(out, "gdd_inventory.json")
    json.dump(inv, open(ipath, "w", encoding="utf-8"), ensure_ascii=True, indent=1)
    cov = subprocess.run([sys.executable, "-X", "utf8", os.path.join(BUILDER, "scripts", "coverage.py"), ipath, root, "--json", os.path.join(out, "gdd_coverage.json")],
                         capture_output=True, text=True, encoding="utf8", errors="replace")
    last = [x for x in cov.stdout.strip().splitlines() if x.strip()][-1:] or ["(coverage không chạy) " + cov.stderr[-200:]]
    log("GDD coverage: " + last[0])
    if "DONE" not in last[0]:
        for x in cov.stdout.splitlines()[:25]:
            log("   " + x)
    return root, last[0]
