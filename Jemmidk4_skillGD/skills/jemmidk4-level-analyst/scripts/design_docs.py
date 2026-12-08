#!/usr/bin/env python3
"""Export a teardown as the team's two workbooks: "[<Game>] GDD.xlsx" and "[<Game>] Resource Order.xlsx".

Same sheets, headers, colours, dropdowns and frozen rows as the team templates; images (screenshots, crops)
anchored in their cells. You write the content once in a JSON file; this script does all the formatting.

  draft   --export <dir> --game <name> [--out docs.json]   starter content file: every sheet and key, TODO markers,
                                                           Progress wired to levels_summary.csv, tutorial rows from
                                                           difficulty.csv, a list of screenshots to pick from
  build   docs.json --out <dir>                            write both workbooks (unknown keys are errors)
  check   <xlsx> [<xlsx> ...]                              TODO cells, sheets with no rows, image counts, size
  preview <xlsx> --out <html> [--rows 60]                  HTML render + JPEGs of every sheet (headless Edge/Chrome): look at them
  sheet   <export>/shots --out sheet.jpg                    contact sheet of the screenshots, with names and capture notes
  ruler   <png> --out r.jpg [--box x0,y0,x1,y1]             pixel grid in the original's coordinates, for "crop" boxes

Content format and what goes in each sheet: reference/design-docs.md. Needs openpyxl and Pillow.
"""
import argparse
import base64
import csv
import datetime
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import setup as deps  # noqa: E402  installs openpyxl + Pillow on first use

try:
    import openpyxl, PIL  # noqa: F401,E401
except ImportError:
    deps.run_with_packages(__file__)  # installs them, or re-runs this script under <skill>/tools/venv
try:
    from openpyxl import Workbook, load_workbook
    from openpyxl.drawing.image import Image as XLImage
    from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, OneCellAnchor
    from openpyxl.drawing.xdr import XDRPositiveSize2D
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation
    from PIL import Image as PILImage, ImageChops, ImageDraw
except ImportError as e:  # pragma: no cover
    sys.exit(f"design_docs.py needs openpyxl and Pillow ({e}). Run setup.py in this folder and follow what it prints.")

EMU = 9525  # EMU per pixel
DEFAULT_W = 12.63
LANG = "vi"


def T(pair):
    """Pick the vi or en text of a (vi, en) pair; plain strings pass through."""
    if isinstance(pair, tuple):
        return pair[0] if LANG == "vi" else pair[1]
    return pair


# ---------------------------------------------------------------- styles (taken from the team templates)
NAVY, BLUE, GREEN, PINK, TUT, CG, LIGHT, MID, HEAD = "073763", "A4C2F4", "93C47D", "F4CCCC", "6AA84F", "38761D", "CFE2F3", "9FC5E8", "0B5394"
THIN = Side(style="thin", color="000000")
ALL = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
LR = Border(left=THIN, right=THIN)
NONE = Border()
HSTYLE = {  # header look per template family
    "navy": dict(fill=NAVY, font=dict(name="Arial", size=10, bold=True, color="FFFFFF"), border=LR, body_border=NONE),
    "blue": dict(fill=BLUE, font=dict(name="Arial", size=10, bold=True, color="000000"), border=NONE, body_border=NONE),
    "blue_box": dict(fill=BLUE, font=dict(name="Arial", size=10, bold=True, color="000000"), border=ALL, body_border=ALL),
    "green11": dict(fill=GREEN, font=dict(name="Arial", size=11, bold=True, color="000000"), border=ALL, body_border=ALL),
    "green12": dict(fill=GREEN, font=dict(name="Arial", size=12, bold=True, color="000000"), border=ALL, body_border=ALL),
    "tut": dict(fill=TUT, font=dict(name="Arial", size=10, bold=True, color="000000"), border=ALL, body_border=ALL),
    "navy_box": dict(fill=NAVY, font=dict(name="Arial", size=10, bold=True, color="FFFFFF"), border=ALL, body_border=ALL),
}


def fill(hexrgb):
    return PatternFill("solid", fgColor="FF" + hexrgb) if hexrgb else PatternFill()


def font(name="Arial", size=10, bold=False, color="000000"):
    return Font(name=name, size=size, bold=bold, color="FF" + color)


def style(c, *, f=None, bg=None, h="left", v="center", wrap=True, border=NONE):
    c.font = f or font()
    if bg:
        c.fill = fill(bg)
    c.alignment = Alignment(horizontal=h, vertical=v, wrap_text=wrap)
    c.border = border


def put(ws, r1, c1, value=None, r2=None, c2=None, **st):
    """Write value at (r1, c1), style it, merge to (r2, c2) when given."""
    r2, c2 = r2 or r1, c2 or c1
    c = ws.cell(r1, c1)
    if value is not None:
        c.value = value
    style(c, **st)
    if (r2, c2) != (r1, c1):
        for rr in range(r1, r2 + 1):
            for cc in range(c1, c2 + 1):
                if (rr, cc) != (r1, c1):
                    style(ws.cell(rr, cc), **st)
        ws.merge_cells(start_row=r1, start_column=c1, end_row=r2, end_column=c2)
    return c


# ---------------------------------------------------------------- values, sizes, images
def val(v):
    """JSON value -> cell value: lists become one '- item' per line; numbers stay numbers."""
    if v is None or isinstance(v, (bool, int, float)):
        return v
    if isinstance(v, list):
        out = []
        for x in v:
            x = str(x)
            out.append(x if re.match(r"^\s*([-+•*]|\d+[.)])", x) or not x.strip() else "- " + x)
        return "\n".join(out)
    if isinstance(v, dict):
        raise ValueError(f"unexpected object here: {json.dumps(v, ensure_ascii=False)[:120]}")
    return str(v)


def col_px(ws, col):
    d = ws.column_dimensions.get(get_column_letter(col))  # .get: indexing would create a width-13 column
    return int(((d.width if d is not None else None) or DEFAULT_W) * 7 + 5)


def new_sheet(wb, title):
    ws = wb.create_sheet(title)
    ws.sheet_format.defaultColWidth = DEFAULT_W  # the template's default; untouched columns keep it
    return ws


def text_h(ws, text, c1, c2, size=10):
    """Estimated wrapped height in points of text in columns c1..c2."""
    if text is None or isinstance(text, (bool, int, float)):
        return 0
    px = sum(col_px(ws, c) for c in range(c1, c2 + 1)) - 8
    per = max(4, int(px / (7.0 * size / 10)))  # Arial 10: ~6.5 px a character; err on the tall side
    lines = sum(max(1, math.ceil(len(par) / per)) for par in str(text).split("\n"))
    return lines * 12.75 * size / 10 + 6


def set_h(ws, row, pts):
    cur = ws.row_dimensions[row].height or 0
    ws.row_dimensions[row].height = round(max(cur, pts), 2)


class Images:
    def __init__(self, root):
        self.root, self.count, self.missing = root, 0, []

    def open(self, spec):
        if isinstance(spec, str):
            spec = {"path": spec}
        p = spec["path"]
        full = p if os.path.isabs(p) else os.path.join(self.root, p)
        if not os.path.exists(full):
            self.missing.append(p)
            return None
        im = PILImage.open(full)
        im.load()
        if spec.get("crop"):
            im = im.crop(tuple(int(x) for x in spec["crop"]))
        return im

    def place(self, ws, spec, row, col, box_w, box_h, dx=0, dy=0):
        """Anchor one image at (row, col) + offset, scaled into the box. Returns (w, h) in px or None."""
        im = self.open(spec)
        if im is None:
            return None
        s = min(box_w / im.width, box_h / im.height, 3.0)
        w, h = max(1, round(im.width * s)), max(1, round(im.height * s))
        im2 = im.copy()
        im2.thumbnail((w * 2, h * 2))
        buf = io.BytesIO()
        if im2.mode == "P":
            im2 = im2.convert("RGBA")
        alpha = im2.mode in ("RGBA", "LA") and im2.getextrema()[-1][0] < 255  # transparency actually used
        if alpha:
            im2.save(buf, "PNG", optimize=True)
        else:
            im2.convert("RGB").save(buf, "JPEG", quality=85, optimize=True)
        buf.seek(0)
        x = XLImage(buf)
        x.width, x.height = w, h
        while dx >= col_px(ws, col) and col < 200:  # keep offsets inside a cell
            dx -= col_px(ws, col)
            col += 1
        x.anchor = OneCellAnchor(_from=AnchorMarker(col=col - 1, colOff=int(dx * EMU), row=row - 1, rowOff=int(dy * EMU)),
                                 ext=XDRPositiveSize2D(int(w * EMU), int(h * EMU)))
        ws.add_image(x)
        self.count += 1
        return w, h

    def row(self, ws, specs, row, col, box_w, box_h, gap=4, max_w=None):
        """Several images side by side from (row, col), shrunk to fit max_w px. Returns height in px of the tallest."""
        if not specs:
            return 0
        if isinstance(specs, (str, dict)):
            specs = [specs]
        if max_w:
            box_w = min(box_w, (max_w - gap * (len(specs) + 1)) / len(specs))
        dx, tall = 2, 0
        for s in specs:
            got = self.place(ws, s, row, col, box_w, box_h, dx=dx, dy=2)
            if got:
                dx += got[0] + gap
                tall = max(tall, got[1])
        return tall


# ---------------------------------------------------------------- table sheets
def C(key, head, width=None, *, img=None, img_key=None, h="left", wrap=True, group=None, gfill=None, valid=None, span=1, width2=None, bold=False,
      default=None):
    """One field. img=(box_w, box_h) makes it an image column; img_key puts an image from another key above this key's text."""
    return dict(key=key, head=head, width=width, img=img, img_key=img_key, h=h, wrap=wrap, group=group, gfill=gfill, valid=valid, span=span,
                width2=width2, bold=bold, default=default)


STATUS3 = "Done,To do,Backlog"
TYPES = "Booster,Blocker,Gameplay,UI"

RO_SHEETS = [
    ("requests", "Overview", dict(style="navy", freeze="A2", head_h=25.5, row_h=25.5, stt=("STT", 5.6), cols=[
        C("date", ("Ngày yêu cầu", "Request date"), 19.2, h="center"), C("by", ("Người yêu cầu", "Requested by"), 16, h="center"),
        C("role", ("Vị trí", "Role"), 12.6, h="center", valid="GD,Dev"), C("task", "Task", 36),
        C("sprint", "Sprint", 12.6, h="center"), C("deadline", "Deadline", 12.6, h="center")])),
    ("elements", "Element Order", dict(style="navy", freeze="A2", head_h=27.75, row_h=60, stt=("STT", 5.1), cols=[
        C("name", "Element", 17), C("art", ("Mô tả art", "Art description"), 40.4), C("refs", "References", 26, img=(170, 165), span=1),
        C("note", "Note", 25, h="center"), C("status", "Status", 12.6, h="center", valid="Done,To do,In progress", default="To do")])),
    ("colors", "Color List", dict(style="blue", freeze=None, head_h=None, row_h=None, cols=[
        C("name", ("Tên màu", "Colour name"), 26, wrap=False), C("hex", ("Mã màu", "Colour code"), 14, h="center", wrap=False),
        C("note", "", 30)])),
    ("screens", "Screen Order", dict(style="navy", freeze="A2", head_h=30, row_h=60, stt=("STT", 5.1), cols=[
        C("name", "Screen", 21.2), C("wireframe", ("Wireframe (nếu có thay đổi so với references)", "Wireframe (if it changes from the references)"), 48.1, img=(340, 404)),
        C("parts", ("Thành phần & Mô tả", "Parts & description"), 34), C("texts", ("Text trong screen", "Text on screen"), 19.1),
        C("refs", "References", 25, img=(227, 404), span=2, width2=25), C("note", "Note", 16.8), C("status", "Status", 12.6, h="center", valid=STATUS3, default="To do")])),
    ("boosters", "Booster", dict(style="blue_box", freeze=None, head_h=None, row_h=58.5, stt=("Stt", 5.9), cols=[
        C("name", "Booster", 18.5, h="center"), C("icon", "Icon", 12.63, img=(78, 78), h="center"), C("logic", ("Mô tả chung logic", "Logic"), 28.5),
        C("asset_type", "Asset Type", 12.63), C("asset", "Asset", 19.6), C("status", "Status", 12.63, h="center", valid=STATUS3, default="To do")])),
    ("blockers", "Blocker", dict(style="blue_box", freeze=None, head_h=None, row_h=84.75, stt=("Stt", 6.1), cols=[
        C("name", "Blocker", 14, h="center"), C("icon", "Icon", 15, img=(101, 101), h="center"), C("logic", ("Mô tả chung logic", "Logic"), 34.5),
        C("asset_type", "Asset Type", 12.63), C("asset", "Asset", 22), C("status", "Status", 12.63, h="center", valid=STATUS3, default="To do")])),
    ("animfx", "AnimFX Order", dict(style="navy", freeze="A2", head_h=26.25, row_h=None, stt=("STT", 5), cols=[
        C("name", ("Tên Anim/FX", "Anim/FX name"), 26.5), C("type", "Type", 12, h="center", valid=TYPES), C("detail", ("Mô tả chi tiết", "Detail"), 36),
        C("refs", "References", 17, img=(120, 120)), C("assign", "Assign", 12.63, h="center", valid="Dev,2D,3D"),
        C("status", "Status", 12.63, h="center", valid=STATUS3, default="To do")])),
    ("sfx", "SoundFX Order", dict(style="navy", freeze="A2", head_h=27.75, row_h=45.75, stt=("", 5), cols=[
        C("context", ("Ngữ cảnh", "Context"), 32.9), C("type", ("Loại", "Type"), 13.5, h="center", valid=TYPES), C("desc", ("Mô tả", "Description"), 45.9),
        C("ref", "Reference", 25.5), C("sfx_name", ("Tên SoundFX", "SoundFX name"), 14.8),
        C("status", "Status", 12.6, h="center", valid=STATUS3, default="To do"), C("note", "Note", 25.5)])),
]

MECH, LOSE, VIS, NEW, FTUE, MON = ("Mechanic", "Mechanic"), ("Lose Condition", "Lose Condition"), ("Visual", "Visual"), ("New", "New"), ("FTUE", "FTUE"), ("Monet", "Monet")
GDD_TABLES = {
    "edit_history": ("Edit History", dict(style="navy_box", freeze="A2", head_h=None, row_h=25.5, cols=[
        C("date", ("Ngày chỉnh sửa", "Date"), 18.5, h="center"), C("by", ("Người chỉnh sửa", "Edited by"), 16, h="center",
                                                                       valid="Game Designer 1,Game Designer 2,Project Manager,Project Owner"),
        C("reason", ("Lý do chỉnh sửa", "Reason"), 48.6), C("content", ("Nội dung chỉnh sửa", "Change"), 48)])),
    "colors": ("Color List", RO_SHEETS[2][2]),
    "blockers": ("Blocker", dict(style="green11", freeze=None, head_h=15.75, row_h=None, stt=("STT", 6.8), cols=[
        C("name", "Blocker name", 14.9, h="center"), C("idea", "Idea", 21, img=(136, 136), img_key="image", h="center"),
        C("ref", "Ref", 12.63), C("unlock", "Level Unlock", 16.2, group=MECH, gfill=PINK, h="center"),
        C("clear_rule", ("Điều kiện gỡ", "How it clears"), 24.4, group=MECH, gfill=PINK),
        C("booster_interaction", ("Tương tác Booster", "Booster interaction"), 26.5, h="center"),
        C("blocker_interaction", ("Tương tác với Blocker khác", "Interaction with other blockers"), 22.4, h="center"),
        C("causes_loss", ("Thua do Blocker?", "Can it cause a loss?"), 20.1, group=LOSE, gfill=PINK), C("revive", "Revive", 16, group=LOSE, gfill=PINK),
        C("anim", "Anim", 18, group=VIS), C("fx", "Fx", 16, group=VIS), C("sfx", "SFX", 16, group=VIS),
        C("visual_ref", "Ref", 12.63), C("note", "Note", 24)])),
    "boosters": ("Booster", dict(style="green12", freeze="B1", head_h=30, row_h=None, cols=[
        C("name", "Booster name", 14.4, h="center"), C("icon", "Icon", 15, img=(105, 105), h="center"),
        C("unlock", "Level Unlock", 14.6, group=MECH, h="center"), C("detail", "Detail", 33.5, group=MECH), C("edge_cases", "Edge Cases", 23.9, group=MECH),
        C("activate", "Activate", 25.8, group=MECH), C("ftue_text", ("Text mô tả", "Description text"), 21.9, group=FTUE), C("bonus_tut", "Bonus tut", 14.1, group=FTUE, h="center"),
        C("buy_mode", ("Khi mua dùng luôn hay tích luỹ?", "Used at once or stored when bought?"), 20.6, group=MON, h="center"),
        C("price_1", "Price 1", 14, group=MON, h="center"), C("price_3", "Price 3", 21.1, group=MON, h="center"), C("sell_amount", "Sell Amount", 12.63, group=MON, h="center"),
        C("reward_level", "Level active Reward", 12.63, group=MON, h="center"), C("ad_limit_level", "Reward ad limit per level", 12.63, group=MON, h="center"),
        C("ad_limit_day", "Reward ad limit per day", 12.63, group=MON, h="center"), C("coin_threshold", "Coin threshold disable reward ad", 14, group=MON, h="center"),
        C("ref", "Ref", 12.63), C("note", "Note", 24)])),
    "progress": ("Progress", dict(style="blue", freeze=None, head_h=None, row_h=None, cols=[
        C("level", "Level index", 8.2, h="center"), C("id", "", 12.63), C("intention", "Intention", 40),
        C("mechanic", "Mechanic", 17, group=NEW), C("feature", "Feature", 14, group=NEW), C("events", "Events", 12.63, group=NEW),
        C("monetization", "Monetization", 14, group=NEW), C("execution", "Execution", 30), C("status", "Status", 16.8, h="center", valid="đã xếp,chưa xếp")])),
    "design_rules": ("Design Rule", dict(style="blue", freeze=None, head_h=None, row_h=None, stt=("Rule ID", 8), cols=[
        C("rule", ("Mô tả", "Rule"), 51), C("evidence", "Evidence", 40), C("impact", ("Ảnh hưởng", "Impact"), 30),
        C("confidence", "Confidence?", 12.63, h="center", valid="High,Mid,Low")])),
    "tutorial": ("Tutorial", dict(style="tut", freeze="A2", head_h=15.75, row_h=None, cols=[
        C("name", "Tut", 21), C("level", "Level", 11.9, h="center"), C("goal", ("Mục tiêu", "Goal"), 27.6), C("trigger", ("Thời điểm Trigger", "Trigger"), 17.4),
        C("steps", "Step", 26), C("action", "Action", 12.6, h="center"), C("popup", "Popup", 21.4, img=(157, 280), h="center"),
        C("force_tap", "Force tap", 12.6, h="center"), C("text", "Text", 19.5), C("tracking", ("Tracking Event (theo thứ tự)", "Tracking events (in order)"), 22)])),
}


def table_sheet(wb, title, spec, rows, imgs, empty_rows=20):
    """A header row (or two with groups) and one row per item. Returns the sheet."""
    ws = new_sheet(wb, title)
    hs = HSTYLE[spec["style"]]
    hfont, bfont = font(**hs["font"]), font()
    cols = list(spec["cols"])
    if spec.get("stt"):
        cols.insert(0, C("_stt", spec["stt"][0], spec["stt"][1], h="center"))
    # column positions (span = how many sheet columns a field covers)
    pos, c = [], 1
    for col in cols:
        pos.append(c)
        ws.column_dimensions[get_column_letter(c)].width = col["width"] or DEFAULT_W
        for extra in range(1, col["span"]):  # the extra columns a wide field covers
            ws.column_dimensions[get_column_letter(c + extra)].width = col["width2"] or DEFAULT_W
        c += col["span"]
    two = any(col["group"] for col in cols)
    hrows = 2 if two else 1
    # header
    i = 0
    while i < len(cols):
        col, c0 = cols[i], pos[i]
        c1 = c0 + col["span"] - 1
        bg = col["gfill"] or hs["fill"]
        if col["group"]:
            j = i
            while j + 1 < len(cols) and cols[j + 1]["group"] == col["group"]:
                j += 1
            put(ws, 1, c0, T(col["group"]), c2=pos[j] + cols[j]["span"] - 1, f=hfont, bg=bg, h="center", border=hs["border"] or ALL)
            for k in range(i, j + 1):
                put(ws, 2, pos[k], T(cols[k]["head"]), c2=pos[k] + cols[k]["span"] - 1, f=hfont, bg=cols[k]["gfill"] or hs["fill"], h="center", border=hs["border"] or ALL)
            i = j + 1
            continue
        put(ws, 1, c0, T(col["head"]) or None, r2=hrows, c2=c1, f=hfont, bg=bg, h="center", border=hs["border"])
        i += 1
    size = hs["font"]["size"]
    sub = max([text_h(ws, T(c["head"]), p, p + c["span"] - 1, size) for c, p in zip(cols, pos) if c["group"]] or [0])
    top = max([text_h(ws, T(c["head"]), p, p + c["span"] - 1, size) for c, p in zip(cols, pos) if not c["group"]] or [0])
    if two:
        set_h(ws, 2, max(15.75, sub))
        set_h(ws, 1, max(spec.get("head_h") or 15.75, top - (ws.row_dimensions[2].height or 15.75)))
    else:
        set_h(ws, 1, max(spec.get("head_h") or 15.75, top))
    # body
    keys = {col["key"] for col in cols} | {col["img_key"] for col in cols if col["img_key"]}
    r = hrows + 1
    for n, item in enumerate(rows, 1):
        bad = [k for k in item if k not in keys and not k.startswith("_")]
        if bad:
            raise SystemExit(f"{title}: unknown key(s) {bad} in row {n}; allowed: {sorted(k for k in keys if k != '_stt')}")
        tall_pt = spec.get("row_h") or 15.75
        for col, c0 in zip(cols, pos):
            c1 = c0 + col["span"] - 1
            if col["key"] == "_stt":
                v = n
            else:
                v = item.get(col["key"], col["default"])
            if col["img"]:
                text = val(v) if col["img_key"] else None
                hpx = imgs.row(ws, item.get(col["img_key"]) if col["img_key"] else v, r, c0, *col["img"],
                               max_w=sum(col_px(ws, x) for x in range(c0, c1 + 1)))
                put(ws, r, c0, text, f=bfont, h=col["h"], v="bottom" if text else "center", border=hs["body_border"])
                tall_pt = max(tall_pt, hpx * 0.75 + 6 + (text_h(ws, text, c0, c1) if text else 0))
                continue
            if isinstance(v, str) and col["key"] == "hex" and re.match(r"^#?[0-9A-Fa-f]{6}$", v.strip()):
                hx = v.strip().lstrip("#").upper()
                lum = 0.299 * int(hx[0:2], 16) + 0.587 * int(hx[2:4], 16) + 0.114 * int(hx[4:6], 16)
                put(ws, r, c0, "#" + hx, f=font(color="000000" if lum > 140 else "FFFFFF"), bg=hx, h="center", wrap=False, border=hs["body_border"])
                continue
            cv = val(v)
            put(ws, r, c0, cv, c2=c1 if col["span"] > 1 else None, f=font(bold=col["bold"]), h=col["h"], wrap=col["wrap"], border=hs["body_border"])
            if col["wrap"]:
                tall_pt = max(tall_pt, text_h(ws, cv, c0, c1))
        set_h(ws, r, tall_pt)
        r += 1
    last = r - 1
    for col, c0 in zip(cols, pos):
        if col["valid"]:
            dv = DataValidation(type="list", formula1=f'"{col["valid"]}"', allow_blank=True)
            ws.add_data_validation(dv)
            dv.add(f"{get_column_letter(c0)}{hrows + 1}:{get_column_letter(c0)}{max(last, hrows) + empty_rows}")
    if spec.get("freeze"):
        ws.freeze_panes = spec["freeze"]
    return ws


# ---------------------------------------------------------------- GDD custom sheets
OVERVIEW = [
    ("Overview", True, [("title", "Title"), ("platform", "Platform"), ("genre", "Genre"), ("art_style", "Art style")]),
    ("Coreloop", False, [("core_loop", None)]),
    ("Control & UI", False, [("control", "Control"), ("hud", "HUD"), ("level_tags", ("Tag level\n(nếu có)", "Level tag\n(if any)")),
                             ("notification", ("Notification\n(nếu có)", "Notification\n(if any)"))]),
    (("Luồng game\n(Chi tiết)", "Game flow\n(detail)"), False, [("figma", "Figma"), ("drawio", "Draw.io")]),
    ("Mechanic", False, "mechanics"),
    ("Progression & level", False, [("level_goal", "Level goal"), ("difficulty_curve", "Difficulty curve"), ("reward", "Reward")]),
    ("Monetization", False, [("iaa", "IAA"), ("iap", "IAP")]),
]


def overview_sheet(wb, d):
    ws = new_sheet(wb, "Overview")
    ws.sheet_properties.tabColor = "FF00FF00"
    for k, w in zip("ABCD", (17.5, 11.8, 65, 30)):
        ws.column_dimensions[k].width = w
    hf = font(bold=True, color="FFFFFF")
    put(ws, 1, 1, None, c2=2, f=hf, bg=NAVY, h="center", border=ALL)
    put(ws, 1, 3, "Detail", f=hf, bg=NAVY, h="center", border=ALL)
    put(ws, 1, 4, "Note", f=hf, bg=NAVY, h="center", border=ALL)
    allowed = {"title", "platform", "genre", "art_style", "core_loop", "control", "hud", "level_tags", "notification", "figma", "drawio",
               "mechanics", "level_goal", "difficulty_curve", "reward", "iaa", "iap"}
    bad = [k for k in d if k not in allowed and not k.startswith("_")]
    if bad:
        raise SystemExit(f"gdd.overview: unknown key(s) {bad}; allowed: {sorted(allowed)}")
    r = 2
    for group, bold_items, items in OVERVIEW:
        if items == "mechanics":
            items = [(None, m) for m in (d.get("mechanics") or [{"name": "Mechanic 1", "detail": ""}])]
        r0 = r
        for key, label in items:
            if key is None:  # a mechanic object
                m = label
                label, detail, note = m.get("name", ""), m.get("detail"), m.get("note")
            else:
                x = d.get(key)
                detail, note = (x.get("detail"), x.get("note")) if isinstance(x, dict) else (x, None)
            dv, nv = val(detail), val(note)
            if label is None:  # Coreloop: label spans A:B
                put(ws, r, 1, T(group), c2=2, f=font(bold=True), h="center", border=ALL)
            else:
                put(ws, r, 2, T(label), f=font(bold=bold_items), h="left", border=ALL)
            put(ws, r, 3, dv, f=font(), h="left", border=ALL)
            put(ws, r, 4, nv, f=font(), h="center", border=ALL)
            set_h(ws, r, max(24, text_h(ws, dv, 3, 3), text_h(ws, nv, 4, 4)))
            r += 1
        if items and items[0][0] != "core_loop":
            put(ws, r0, 1, T(group), r2=r - 1, f=font(bold=True), h="center", border=ALL)
    ws.freeze_panes = "C2"
    return ws


def heading(ws, r, text):
    put(ws, r, 1, text, f=font("Lexend", 11, True, HEAD), h=None, v="bottom", wrap=False)


def cg_head(ws, r, c1, c2, text):
    put(ws, r, c1, text, c2=c2 if c2 > c1 else None, f=font("Lexend", 10, True, "FFFFFF"), bg=CG, h="center", border=ALL)


def params_table(ws, r, params):
    """Param | key | Value | Note; consecutive rows with the same name share a merged name (and note) cell."""
    cg_head(ws, r, 1, 2, "Param")
    cg_head(ws, r, 3, 3, "Value")
    cg_head(ws, r, 4, 5, "Note")
    r += 1
    i = 0
    while i < len(params):
        j = i
        while j + 1 < len(params) and params[j + 1].get("name") == params[i].get("name") and params[i].get("key") not in (None, ""):
            j += 1
        p0 = params[i]
        if p0.get("key") in (None, ""):
            put(ws, r, 1, val(p0.get("name")), c2=2, border=ALL)
        else:
            put(ws, r, 1, val(p0.get("name")), r2=r + j - i, border=ALL)
        notes = [params[k].get("note") for k in range(i, j + 1)]
        one_note = all(n in (None, "") for n in notes[1:])
        for k in range(i, j + 1):
            p, rr = params[k], r + k - i
            bad = [x for x in p if x not in ("name", "key", "value", "note") and not x.startswith("_")]
            if bad:
                raise SystemExit(f"Core Gameplay params: unknown key(s) {bad}; allowed: name, key, value, note")
            if p.get("key") not in (None, ""):
                put(ws, rr, 2, val(p.get("key")), h="center", border=ALL)
            put(ws, rr, 3, val(p.get("value")), h="center", border=ALL)
            if not one_note:
                put(ws, rr, 4, val(p.get("note")), c2=5, border=ALL)
            set_h(ws, rr, max(15.75, text_h(ws, val(p.get("note")), 4, 5) if not one_note else 0, text_h(ws, val(p.get("value")), 3, 3)))
        if one_note:
            put(ws, r, 4, val(notes[0]), r2=r + j - i, c2=5, border=ALL)
            need = max(text_h(ws, val(notes[0]), 4, 5), text_h(ws, val(p0.get("name")), 1, 1 if p0.get("key") not in (None, "") else 2))
            for rr in range(r, r + j - i + 1):  # the merged note's height is shared by the group's rows
                set_h(ws, rr, need / (j - i + 1))
        r += j - i + 1
        i = j + 1
    return r


def flow_rows(ws, r, flow, imgs):
    """Steps left to right, two columns each: caption row, then image row. Five steps per line."""
    for start in range(0, len(flow), 5):
        chunk = flow[start:start + 5]
        cap_h, img_h = 15.75, 0
        for i, step in enumerate(chunk):
            if isinstance(step, str):
                step = {"text": step}
            c0 = 1 + 2 * i
            txt = val(step.get("text"))
            put(ws, r, c0, txt, c2=c0 + 1, f=font(bold=True), h="center", border=ALL)
            cap_h = max(cap_h, text_h(ws, txt, c0, c0 + 1))
            if step.get("image"):
                img_h = max(img_h, imgs.row(ws, step["image"], r + 1, c0, 180, 320, max_w=col_px(ws, c0) + col_px(ws, c0 + 1)))
        set_h(ws, r, cap_h)
        set_h(ws, r + 1, max(15.75, img_h * 0.75 + 6))
        r += 3
    return r


def core_gameplay_sheet(wb, d, imgs):
    ws = new_sheet(wb, "Core Gameplay")
    allowed = {"core_loop", "control", "win", "lose"}
    bad = [k for k in d if k not in allowed and not k.startswith("_")]
    if bad:
        raise SystemExit(f"gdd.core_gameplay: unknown key(s) {bad}; allowed: {sorted(allowed)}")
    r = 3
    heading(ws, r, "I. CORE LOOP")
    r += 1
    loop = d.get("core_loop") or {}
    for s in loop.get("steps", []):
        put(ws, r, 1, val(s), wrap=False, v="bottom")
        r += 1
    if loop.get("image"):
        hpx = imgs.row(ws, loop["image"], r, 1, 760, 520, max_w=sum(col_px(ws, x) for x in range(1, 9)))
        set_h(ws, r, hpx * 0.75 + 6)
        r += 1
    r += 1
    heading(ws, r, "II. CONTROL")
    r += 1
    for s in val(d.get("control") or []).split("\n") if d.get("control") else []:
        put(ws, r, 1, s, wrap=False, v="bottom")
        r += 1
    for num, key, label in (("III", "win", ("Win Condition", "Win Condition")), ("IV", "lose", ("Lose Condition", "Lose Condition"))):
        sec = d.get(key) or {}
        bad = [k for k in sec if k not in ("condition", "flow", "params") and not k.startswith("_")]
        if bad:
            raise SystemExit(f"gdd.core_gameplay.{key}: unknown key(s) {bad}; allowed: condition, flow, params")
        r += 2
        heading(ws, r, f"{num}. {T(label).upper()}")
        r += 1
        cg_head(ws, r, 1, 2, T(("Điều Kiện", "Condition")))
        cg_head(ws, r, 3, 11, T(("Mô tả điều kiện", "Description")))
        r += 1
        cond = val(sec.get("condition"))
        put(ws, r, 1, T(label), c2=2, border=ALL)
        put(ws, r, 3, cond, c2=11, border=ALL)
        set_h(ws, r, max(15.75, text_h(ws, cond, 3, 11)))
        r += 2
        if sec.get("flow"):
            cg_head(ws, r, 1, 2, "Flow")
            r += 2
            r = flow_rows(ws, r, sec["flow"], imgs)
        if sec.get("params"):
            r = params_table(ws, r, sec["params"])
    return ws


def core_mechanic_sheet(wb, d, imgs):
    ws = new_sheet(wb, "Core Mechanic")
    allowed = {"screen", "elements", "mechanics"}
    bad = [k for k in d if k not in allowed and not k.startswith("_")]
    if bad:
        raise SystemExit(f"gdd.core_mechanic: unknown key(s) {bad}; allowed: {sorted(allowed)}")
    for k, w in (("A", 18.4), ("B", 20.1), ("K", 21.4), ("L", 21.4), ("M", 21.4)):
        ws.column_dimensions[k].width = w
    heading(ws, 2, "I. CORE GAMEPLAY ELEMENT")
    r = 4
    cg_head(ws, r, 1, 2, T(("Màn hình Gameplay", "Gameplay screen")))
    cg_head(ws, r, 3, 4, T(("Tên", "Name")))
    cg_head(ws, r, 5, 6, T(("Ảnh minh họa", "Image")))
    cg_head(ws, r, 7, 10, T(("Mô tả", "Description")))
    cg_head(ws, r, 11, 12, "Note")
    r += 1
    els = d.get("elements") or []
    r0 = r
    for e in els:
        bad = [k for k in e if k not in ("name", "image", "desc", "note") and not k.startswith("_")]
        if bad:
            raise SystemExit(f"core_mechanic.elements: unknown key(s) {bad}; allowed: name, image, desc, note")
        put(ws, r, 3, val(e.get("name")), c2=4, f=font("Lexend", 10, True), h="center", border=ALL)
        put(ws, r, 5, None, c2=6, border=ALL)
        hpx = imgs.row(ws, e.get("image"), r, 5, 180, 160, max_w=sum(col_px(ws, x) for x in range(5, 7)))
        desc, note = val(e.get("desc")), val(e.get("note"))
        put(ws, r, 7, desc, c2=10, f=font("Lexend", 10), border=ALL)
        put(ws, r, 11, note, c2=12, border=ALL)
        set_h(ws, r, max(46.5, hpx * 0.75 + 6, text_h(ws, desc, 7, 10), text_h(ws, note, 11, 12)))
        r += 1
    if els:
        total_px = sum((ws.row_dimensions[x].height or 15) for x in range(r0, r)) / 0.75
        if d.get("screen") and total_px < 500:  # room for a portrait screenshot
            extra = (500 - total_px) * 0.75 / len(els)
            for x in range(r0, r):
                ws.row_dimensions[x].height = round(ws.row_dimensions[x].height + extra, 2)
            total_px = 500
        put(ws, r0, 1, None, r2=r - 1, c2=2, border=ALL)
        if d.get("screen"):
            imgs.row(ws, d["screen"], r0, 1, 280, total_px - 8, max_w=sum(col_px(ws, x) for x in range(1, 3)))
    r += 1
    heading(ws, r, "II. CORE GAME MECHANICS")
    r += 1
    cg_head(ws, r, 1, 2, T(("Các cơ chế", "Mechanic")))
    cg_head(ws, r, 3, 4, T(("Ảnh minh họa", "Image")))
    cg_head(ws, r, 5, 10, T(("Mô tả", "Description")))
    for c, t in ((11, "Anim"), (12, "Fx"), (13, "Sfx")):
        cg_head(ws, r, c, c, t)
    r += 1
    for m in d.get("mechanics") or []:
        bad = [k for k in m if k not in ("name", "image", "desc", "anim", "fx", "sfx") and not k.startswith("_")]
        if bad:
            raise SystemExit(f"core_mechanic.mechanics: unknown key(s) {bad}; allowed: name, image, desc, anim, fx, sfx")
        put(ws, r, 1, val(m.get("name")), c2=2, f=font("Lexend", 10, True), border=ALL)
        put(ws, r, 3, None, c2=4, border=ALL)
        hpx = imgs.row(ws, m.get("image"), r, 3, 180, 200, max_w=sum(col_px(ws, x) for x in range(3, 5)))
        desc = val(m.get("desc"))
        put(ws, r, 5, desc, c2=10, f=font("Lexend", 10), border=ALL)
        hs = [text_h(ws, desc, 5, 10), hpx * 0.75 + 6, 30]
        for c, k in ((11, "anim"), (12, "fx"), (13, "sfx")):
            x = val(m.get(k))
            put(ws, r, c, x, border=ALL)
            hs.append(text_h(ws, x, c, c))
        set_h(ws, r, max(hs))
        r += 1
    return ws


def lives_sheet(wb, d, imgs):
    ws = new_sheet(wb, T(("Hệ thống Heart", "Heart System")))
    for k, w in zip("ABCDE", (25.8, 13.8, 44.1, 24, 28.6)):
        ws.column_dimensions[k].width = w
    head = [T(("Nội dung", "Item")), T(("Chi tiết", "Detail")), T(("Minh hoạ", "Image")), "Note"]
    r = 1
    for si, sec in enumerate(d.get("sections") or []):
        bad = [k for k in sec if k not in ("title", "header", "rows", "fill") and not k.startswith("_")]
        if bad:
            raise SystemExit(f"gdd.lives.sections: unknown key(s) {bad}; allowed: title, header, rows, fill")
        bg = sec.get("fill") or (NAVY if si == 0 else MID)
        put(ws, r, 1, sec.get("title"), c2=5, f=font(bold=True, color="FFFFFF" if bg == NAVY else "000000"), bg=bg, h="center", border=ALL)
        set_h(ws, r, 26.25)
        r += 1
        hd = sec.get("header") or head
        put(ws, r, 1, hd[0], f=font(bold=True), bg=LIGHT, border=ALL)
        put(ws, r, 2, hd[1], c2=3, f=font(bold=True), bg=LIGHT, h="center", border=ALL)
        put(ws, r, 4, hd[2], f=font(bold=True), bg=LIGHT, h="center", border=ALL)
        put(ws, r, 5, hd[3], f=font(bold=True), bg=LIGHT, h="center", border=ALL)
        set_h(ws, r, 26.25)
        r += 1
        for row in sec.get("rows") or []:
            bad = [k for k in row if k not in ("label", "value", "items", "image", "note") and not k.startswith("_")]
            if bad:
                raise SystemExit(f"gdd.lives rows: unknown key(s) {bad}; allowed: label, value, items, image, note")
            items = row.get("items")
            n = len(items) if items else 1
            r2 = r + n - 1
            put(ws, r, 1, val(row.get("label")), r2=r2, border=ALL)
            note = val(row.get("note"))
            put(ws, r, 5, note, r2=r2, h="center", border=ALL)
            put(ws, r, 4, None, r2=r2, border=ALL)
            hpx = imgs.row(ws, row.get("image"), r, 4, 167, 240, max_w=sum(col_px(ws, x) for x in range(4, 5)))
            hs = []
            if items:
                for k, it in enumerate(items):
                    put(ws, r + k, 2, k + 1, h="center", border=ALL)
                    put(ws, r + k, 3, val(it), border=ALL)
                    hs.append(text_h(ws, val(it), 3, 3))
            else:
                v = val(row.get("value"))
                put(ws, r, 2, v, c2=3, h="center" if not isinstance(v, str) or len(v) < 20 else "left", border=ALL)
                hs.append(text_h(ws, v, 2, 3))
            need = max(sum(max(24, h) for h in hs), hpx * 0.75 + 6, text_h(ws, note, 5, 5), text_h(ws, val(row.get("label")), 1, 1))
            for k in range(n):
                set_h(ws, r + k, max(24, hs[k] if k < len(hs) else 24, need / n))
            r = r2 + 1
    return ws


# ---------------------------------------------------------------- progress rows from the teardown CSVs
def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def num(x):
    try:
        f = float(x)
        return int(f) if f == int(f) else round(f, 2)
    except (TypeError, ValueError):
        return x


def progress_rows(cfg, base):
    allowed = {"csv", "order", "id", "flag", "flag_names", "execution", "notes", "difficulty", "element_names", "levels", "status", "max_levels"}
    bad = [k for k in cfg if k not in allowed and not k.startswith("_")]
    if bad:
        raise SystemExit(f"gdd.progress: unknown key(s) {bad}; allowed: {sorted(allowed)}")
    p = lambda x: x if os.path.isabs(x) else os.path.join(base, x)
    rows = read_csv(p(cfg["csv"])) if cfg.get("csv") else []
    order = cfg.get("order", "order")
    rows.sort(key=lambda r: float(r[order]))
    notes = {}
    if cfg.get("notes"):
        for n in read_csv(p(cfg["notes"])):
            notes[str(num(n.get("order") or n.get("level")))] = n.get("note", "")
    news = {}
    if cfg.get("difficulty"):
        names = cfg.get("element_names", {})
        for d in read_csv(p(cfg["difficulty"])):
            if d.get("new_elements"):
                els = [e.strip() for e in re.split(r"[;,|]", d["new_elements"]) if e.strip()]
                news[str(num(d["order"]))] = ", ".join(names.get(e, e) for e in els)
    flag, fnames = cfg.get("flag"), cfg.get("flag_names", {})
    exe = cfg.get("execution", {})
    levels = cfg.get("levels", {})
    out = []
    for r in rows[: cfg.get("max_levels") or None]:
        lv = str(num(r[order]))
        parts = []
        for col, unit in exe.items():
            v = num(r.get(col))
            if v in (None, ""):
                continue
            if isinstance(v, int):
                v = f"{v:,}".replace(",", "." if LANG == "vi" else ",")
            parts.append(f"{v} {unit}")
        tier = fnames.get(str(num(r.get(flag)))) if flag else None
        if tier:
            parts.insert(0, tier)
        row = {"level": num(r[order]), "id": num(r.get(cfg.get("id", ""), "")) if cfg.get("id") else None,
               "intention": notes.get(lv, ""), "mechanic": news.get(lv, ""), "execution": " · ".join(parts),
               "status": cfg.get("status", "đã xếp")}
        o = levels.get(lv) or {}
        bad = [k for k in o if k not in ("intention", "mechanic", "feature", "events", "monetization", "execution", "status", "id")]
        if bad:
            raise SystemExit(f"gdd.progress.levels[{lv}]: unknown key(s) {bad}")
        row.update(o)
        out.append(row)
    known = {str(x["level"]) for x in out}
    for lv, o in levels.items():  # levels given only as overrides (no CSV)
        if lv not in known:
            out.append(dict({"level": num(lv), "status": cfg.get("status", "đã xếp")}, **o))
    out.sort(key=lambda x: float(x["level"]))
    return out


# ---------------------------------------------------------------- build
AUTO = {
    "vi": dict(req="{sheet}: {n} mục (teardown {game})", hist_reason="Tạo tài liệu từ teardown {game}{ver}",
               hist_content="Toàn bộ sheet, nguồn: dữ liệu level, code và chơi thử (xem report teardown)"),
    "en": dict(req="{sheet}: {n} items (teardown of {game})", hist_reason="Created from the {game}{ver} teardown",
               hist_content="All sheets; sources: level data, code and play (see the teardown report)"),
}


def safe_name(s):
    return re.sub(r'[<>:"/\\|?*]+', "-", s).strip()


def new_wb():
    wb = Workbook()
    wb.remove(wb.active)
    return wb


def build(args):
    global LANG
    path = os.path.abspath(args.content)
    d = json.load(open(path, encoding="utf-8"))
    LANG = d.get("lang", "vi")
    if LANG not in ("vi", "en"):
        raise SystemExit("lang must be vi or en")
    root = d.get("root", ".")
    base = root if os.path.isabs(root) else os.path.join(os.path.dirname(path), root)
    imgs = Images(base)
    game = d["game"]
    date = d.get("date") or datetime.date.today().isoformat()
    ver = f" {d['version']}" if d.get("version") else ""
    top = {"game", "lang", "date", "version", "root", "resource_order", "gdd"}
    bad = [k for k in d if k not in top and not k.startswith("_")]
    if bad:
        raise SystemExit(f"unknown top-level key(s) {bad}; allowed: {sorted(top)}")
    os.makedirs(args.out, exist_ok=True)
    made = []
    ro = d.get("resource_order")
    if ro is not None and args.only in (None, "ro"):
        keys = {k for k, _, _ in RO_SHEETS}
        bad = [k for k in ro if k not in keys and not k.startswith("_")]
        if bad:
            raise SystemExit(f"resource_order: unknown key(s) {bad}; allowed: {sorted(keys)}")
        if not ro.get("requests"):
            ro = dict(ro, requests=[{"date": date, "role": "GD", "task": AUTO[LANG]["req"].format(sheet=title, n=len(ro.get(k) or []), game=game)}
                                    for k, title, _ in RO_SHEETS[1:] if ro.get(k)])
        wb = new_wb()
        for key, title, spec in RO_SHEETS:
            table_sheet(wb, title, spec, ro.get(key) or [], imgs)
        out = os.path.join(args.out, f"[{safe_name(game)}] Resource Order.xlsx")
        wb.save(out)
        made.append(out)
    g = d.get("gdd")
    if g is not None and args.only in (None, "gdd"):
        keys = {"edit_history", "overview", "core_gameplay", "core_mechanic", "colors", "blockers", "boosters", "lives", "progress", "design_rules", "tutorial"}
        bad = [k for k in g if k not in keys and not k.startswith("_")]
        if bad:
            raise SystemExit(f"gdd: unknown key(s) {bad}; allowed: {sorted(keys)}")
        wb = new_wb()
        hist = g.get("edit_history") or [{"date": date, "reason": AUTO[LANG]["hist_reason"].format(game=game, ver=ver), "content": AUTO[LANG]["hist_content"]}]
        table_sheet(wb, "Edit History", GDD_TABLES["edit_history"][1], hist, imgs)
        overview_sheet(wb, g.get("overview") or {})
        core_gameplay_sheet(wb, g.get("core_gameplay") or {}, imgs)
        core_mechanic_sheet(wb, g.get("core_mechanic") or {}, imgs)
        for key in ("colors", "blockers", "boosters"):
            table_sheet(wb, GDD_TABLES[key][0], GDD_TABLES[key][1], g.get(key) or [], imgs)
        lives_sheet(wb, g.get("lives") or {}, imgs)
        prog = g.get("progress") or {}
        table_sheet(wb, "Progress", GDD_TABLES["progress"][1], progress_rows(prog, base) if prog else [], imgs, empty_rows=0)
        for key in ("design_rules", "tutorial"):
            table_sheet(wb, GDD_TABLES[key][0], GDD_TABLES[key][1], g.get(key) or [], imgs)
        wb.worksheets[-1].sheet_properties.tabColor = "FF00FF00"
        out = os.path.join(args.out, f"[{safe_name(game)}] GDD.xlsx")
        wb.save(out)
        made.append(out)
    for m in made:
        print(f"wrote {m} ({os.path.getsize(m) / 1e6:.1f} MB)")
    print(f"images embedded: {imgs.count}")
    if imgs.missing:
        print("MISSING images (fix the paths):", *sorted(set(imgs.missing)), sep="\n  ")
        return 1
    return 0


# ---------------------------------------------------------------- draft
JUICE_ROWS = {
    "vi": [("Tap hợp lệ (core verb)", "Gameplay"), ("Tap không hợp lệ", "Gameplay"), ("Clear / hoàn thành", "Gameplay"), ("Combo", "Gameplay"),
           ("Phá blocker", "Blocker"), ("Booster: TODO tên", "Booster"), ("Sắp thua (danger)", "Gameplay"), ("Thua → Revive", "UI"),
           ("Thắng → Reward", "UI"), ("Chuyển màn / popup", "UI")],
    "en": [("Valid tap (core verb)", "Gameplay"), ("Invalid tap", "Gameplay"), ("Clear / complete", "Gameplay"), ("Combo", "Gameplay"),
           ("Blocker break", "Blocker"), ("Booster: TODO name", "Booster"), ("Danger, near fail", "Gameplay"), ("Fail → revive", "UI"),
           ("Win → reward", "UI"), ("Screen / popup transition", "UI")],
}


def draft(args):
    global LANG
    LANG = args.lang
    exp = os.path.abspath(args.export)
    out = os.path.abspath(args.out or os.path.join(exp, "docs.json"))
    rel = lambda p: os.path.relpath(p, exp).replace("\\", "/")
    shots = []
    sd = os.path.join(exp, "shots")
    if os.path.isdir(sd):
        notes = {}
        if os.path.exists(os.path.join(sd, "shots.csv")):  # capture.py: time,label,png,size,note
            notes = {r.get("png", ""): r.get("note", "") for r in read_csv(os.path.join(sd, "shots.csv"))}
        shots = sorted(rel(os.path.join(sd, f)) + (f": {notes[f]}" if notes.get(f) else "")
                       for f in os.listdir(sd) if f.lower().endswith((".png", ".jpg", ".jpeg")))
    TODO = "TODO"
    prog = {}
    if os.path.exists(os.path.join(exp, "levels_summary.csv")):
        head = next(csv.reader(open(os.path.join(exp, "levels_summary.csv"), encoding="utf-8-sig")))
        prog = {"csv": rel(os.path.join(exp, "levels_summary.csv")), "order": "order" if "order" in head else head[0],
                "id": "level_id" if "level_id" in head else None, "flag": "difficulty" if "difficulty" in head else None,
                "flag_names": {"1": "HARD", "2": "SUPER HARD"}, "execution": {}, "element_names": {}, "levels": {},
                "_help": "execution: {column: unit} e.g. {\"buses\": \"xe\"}; notes: a CSV order,note in the doc's language; levels: {\"12\": {\"intention\": ...}}"}
        if os.path.exists(os.path.join(exp, "difficulty.csv")):
            prog["difficulty"] = rel(os.path.join(exp, "difficulty.csv"))
        prog = {k: v for k, v in prog.items() if v is not None}
    tut = []
    if os.path.exists(os.path.join(exp, "difficulty.csv")):
        for r in read_csv(os.path.join(exp, "difficulty.csv")):
            if r.get("new_elements"):
                tut.append({"name": f"{TODO}: {r['new_elements']}", "level": num(r["order"]), "goal": TODO, "trigger": TODO, "steps": [TODO],
                            "action": "", "popup": None, "force_tap": False, "text": TODO, "tracking": ""})
    one = lambda keys: [{k: (None if k in ("image", "icon") else TODO) for k in keys}]
    d = {
        "game": args.game, "lang": LANG, "date": datetime.date.today().isoformat(), "version": TODO,
        "root": os.path.relpath(exp, os.path.dirname(out)).replace("\\", "/"),
        "_shots": shots,
        "resource_order": {
            "elements": [{"name": TODO, "art": [TODO], "refs": [], "note": "", "status": "To do"}],
            "colors": [{"name": TODO, "hex": "#RRGGBB"}],
            "screens": [{"name": TODO, "wireframe": None, "parts": [TODO], "texts": [TODO], "refs": [], "note": "", "status": "To do"}],
            "boosters": [{"name": TODO, "icon": None, "logic": TODO, "asset_type": TODO, "asset": TODO, "status": "To do"}],
            "blockers": [{"name": TODO, "icon": None, "logic": TODO, "asset_type": TODO, "asset": TODO, "status": "To do"}],
            "animfx": [{"name": n, "type": t, "detail": TODO, "refs": [], "assign": "", "status": "To do"} for n, t in JUICE_ROWS[LANG]],
            "sfx": [{"context": n, "type": t, "desc": TODO, "ref": "", "sfx_name": "", "status": "To do", "note": ""} for n, t in JUICE_ROWS[LANG]],
        },
        "gdd": {
            "overview": {k: TODO for k in ("title", "platform", "genre", "art_style", "core_loop", "control", "hud", "level_tags", "notification",
                                           "level_goal", "difficulty_curve", "reward", "iaa", "iap")} | {"figma": "", "drawio": "", "mechanics": [{"name": TODO, "detail": TODO}]},
            "core_gameplay": {"core_loop": {"steps": [f"1. {TODO}"], "image": None}, "control": [TODO],
                              "win": {"condition": TODO, "flow": [{"text": TODO, "image": None}], "params": [{"name": TODO, "key": "", "value": TODO, "note": ""}]},
                              "lose": {"condition": TODO, "flow": [{"text": TODO, "image": None}], "params": [{"name": TODO, "key": "", "value": TODO, "note": ""}]}},
            "core_mechanic": {"screen": None, "elements": [{"name": TODO, "image": None, "desc": [TODO], "note": ""}],
                              "mechanics": [{"name": TODO, "image": None, "desc": [TODO], "anim": "", "fx": "", "sfx": ""}]},
            "colors": [{"name": TODO, "hex": "#RRGGBB"}],
            "blockers": one(["name", "image", "idea", "unlock", "clear_rule", "booster_interaction", "blocker_interaction", "causes_loss", "revive", "anim", "fx", "sfx", "note"]),
            "boosters": one(["name", "icon", "unlock", "detail", "edge_cases", "activate", "ftue_text", "bonus_tut", "buy_mode", "price_1", "price_3", "sell_amount",
                             "reward_level", "ad_limit_level", "ad_limit_day", "coin_threshold", "note"]),
            "lives": {"sections": [{"title": TODO, "rows": [{"label": TODO, "value": TODO, "note": ""}, {"label": TODO, "items": [TODO, TODO], "note": ""}]}]},
            "progress": prog,
            "design_rules": [{"rule": TODO, "evidence": TODO, "impact": TODO, "confidence": "High"}],
            "tutorial": tut or [{"name": TODO, "level": 1, "goal": TODO, "trigger": TODO, "steps": [TODO], "action": "", "popup": None, "force_tap": False, "text": TODO, "tracking": ""}],
        },
    }
    if os.path.exists(out) and not args.force:
        raise SystemExit(f"{out} exists; pass --force to overwrite it")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    print(f"wrote {out}: {len(shots)} screenshots listed in _shots, {len(tut)} tutorial rows from first appearances, "
          f"progress {'wired to ' + prog['csv'] if prog else 'empty (no levels_summary.csv)'}")
    return 0


# ---------------------------------------------------------------- check and preview
def check(args):
    bad = 0
    for p in args.xlsx:
        wb = load_workbook(p)
        print(f"{os.path.basename(p)}  {os.path.getsize(p) / 1e6:.1f} MB")
        for ws in wb.worksheets:
            todo, filled = [], 0
            for row in ws.iter_rows():
                for c in row:
                    if c.value is None:
                        continue
                    filled += 1
                    if isinstance(c.value, str) and "TODO" in c.value:
                        todo.append(c.coordinate)
            hdr = 2 if any(ws.cell(2, c).fill.fill_type and ws.cell(2, c).font.b for c in range(1, ws.max_column + 1)) else 1
            body = ws.max_row - hdr
            flag = []
            if todo:
                flag.append(f"TODO in {len(todo)} cells: {', '.join(todo[:12])}{' ...' if len(todo) > 12 else ''}")
            if body <= 0 or filled <= ws.max_column:
                flag.append("no rows")
            print(f"  {'!!' if flag else 'ok'} {ws.title:<16} rows {max(body, 0):>4}  images {len(ws._images):>3}  {'; '.join(flag)}")
            bad += bool(flag)
    if bad:
        print(f"{bad} sheet(s) need work")
    return 1 if bad else 0


def find_browser():
    return deps.find("browser")


def strips(png, stem, width=1400, tall=1800):
    """Crop a page screenshot to its content and cut it into JPEGs small enough to read."""
    im = PILImage.open(png).convert("RGB")
    box = ImageChops.difference(im, PILImage.new("RGB", im.size, "white")).getbbox()
    if box:
        im = im.crop((0, 0, min(im.width, box[2] + 10), min(im.height, box[3] + 10)))
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)))
    out = []
    for i, y in enumerate(range(0, im.height, tall)):
        f = f"{stem}_{i + 1}.jpg"
        im.crop((0, y, im.width, min(im.height, y + tall))).save(f, quality=80)
        out.append(f)
    os.remove(png)
    return out


def preview(args):
    wb = load_workbook(args.xlsx)
    pages = []  # (title, html, width px, height px) per sheet
    esc = lambda s: (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
    out = [f"<!doctype html><meta charset=utf-8><title>{esc(os.path.basename(args.xlsx))}</title><style>"
           "body{font:13px Arial,sans-serif;margin:16px;background:#fff;color:#000}h2{font-size:15px;margin:28px 0 6px}"
           ".sh{position:relative;display:inline-block}table{border-collapse:collapse;table-layout:fixed}"
           "td{padding:1px 3px;overflow:hidden;font-size:13px;line-height:16px;border:1px solid #e3e3e3}"
           "td.b{border:1px solid #000}img{position:absolute}</style>"]
    for ws in wb.worksheets:
        maxc = min(ws.max_column, 30)
        maxr = min(ws.max_row, args.rows)
        widths = [col_px(ws, c) for c in range(1, maxc + 1)]
        heights = [int((ws.row_dimensions[r].height or 15) / 0.75) for r in range(1, maxr + 1)]
        merged, skip = {}, set()
        for m in ws.merged_cells.ranges:
            if m.min_row > maxr or m.min_col > maxc:
                continue
            merged[(m.min_row, m.min_col)] = (min(m.max_row, maxr) - m.min_row + 1, min(m.max_col, maxc) - m.min_col + 1)
            for rr in range(m.min_row, min(m.max_row, maxr) + 1):
                for cc in range(m.min_col, min(m.max_col, maxc) + 1):
                    if (rr, cc) != (m.min_row, m.min_col):
                        skip.add((rr, cc))
        start = len(out)
        out.append(f"<h2>{esc(ws.title)} <small>({ws.max_row} rows, freeze {ws.freeze_panes}, {len(ws._images)} images)</small></h2>"
                   f"<div class=sh><table style='width:{sum(widths)}px'>")
        out.append("<colgroup>" + "".join(f"<col style='width:{w}px'>" for w in widths) + "</colgroup>")
        for r in range(1, maxr + 1):
            out.append(f"<tr style='height:{heights[r - 1]}px'>")
            for c in range(1, maxc + 1):
                if (r, c) in skip:
                    continue
                cell = ws.cell(r, c)
                st = []
                if cell.fill and cell.fill.fill_type and cell.fill.fgColor.type == "rgb":
                    st.append(f"background:#{cell.fill.fgColor.rgb[-6:]}")
                f = cell.font
                if f.b:
                    st.append("font-weight:bold")
                if f.color is not None and f.color.type == "rgb":
                    st.append(f"color:#{f.color.rgb[-6:]}")
                if f.sz:
                    st.append(f"font-size:{f.sz * 4 / 3:.0f}px")
                a = cell.alignment
                st.append(f"text-align:{a.horizontal or 'left'}")
                st.append(f"vertical-align:{ {'center': 'middle', 'top': 'top'}.get(a.vertical, 'bottom')}")
                st.append("white-space:pre-wrap" if a.wrap_text else "white-space:pre;overflow:visible")
                cls = " class=b" if cell.border.left is not None and cell.border.left.style else ""
                span = ""
                if (r, c) in merged:
                    rs, cs = merged[(r, c)]
                    span = f" rowspan={rs} colspan={cs}"
                v = "" if cell.value is None else ("TRUE" if cell.value is True else "FALSE" if cell.value is False else cell.value)
                rs = merged.get((r, c), (1, 1))[0]
                clip = sum(heights[r - 1:r - 1 + rs]) - 2  # Excel clips text to the row; so does the preview
                ov = "hidden" if a.wrap_text else "visible"  # unwrapped text spills into empty cells, as in Excel
                out.append(f"<td{cls}{span} style='{';'.join(st)}'><div style='max-height:{clip}px;overflow:{ov}'>{esc(v)}</div></td>")
            out.append("</tr>")
        out.append("</table>")
        for im in ws._images:
            a = im.anchor
            if not isinstance(a, OneCellAnchor):
                continue
            col, row = a._from.col, a._from.row
            if row >= maxr or col >= maxc:
                continue
            x = sum(widths[:col]) + a._from.colOff / EMU
            y = sum(heights[:row]) + a._from.rowOff / EMU
            data = im._data()
            mime = "image/png" if data[:4] == b"\x89PNG" else "image/jpeg"
            out.append(f"<img src='data:{mime};base64,{base64.b64encode(data).decode()}' style='left:{x:.0f}px;top:{y:.0f}px;"
                       f"width:{a.ext.width / EMU:.0f}px;height:{a.ext.height / EMU:.0f}px'>")
        out.append("</div>")
        pages.append((ws.title, "\n".join(out[start:]), sum(widths) + 60, sum(heights) + 120))
    with open(args.out, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    print(f"wrote {args.out} ({len(wb.worksheets)} sheets, first {args.rows} rows each)")
    if args.no_shots:
        return 0
    browser = find_browser()
    if not browser:
        print("no Edge/Chrome found (set BROWSER=<path>): open the HTML and look at every sheet")
        return 0
    stem = os.path.splitext(args.out)[0]
    made = []
    for n, (title, body, w, h) in enumerate(pages, 1):
        page = f"{stem}_{n:02d}.html"
        with open(page, "w", encoding="utf-8") as f:
            f.write(out[0] + body)
        png = f"{stem}_{n:02d}.png"
        subprocess.run([browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--window-size={min(max(w, 900), 4000)},{min(h, 16000)}",
                        "--virtual-time-budget=3000", f"--screenshot={os.path.abspath(png)}", "file:///" + os.path.abspath(page).replace(os.sep, "/")],
                       capture_output=True, timeout=180)
        if os.path.exists(png):
            made += strips(png, f"{stem}_{n:02d}_{re.sub(r'[^A-Za-z0-9]+', '_', title)}")
    print("look at each of these:", *made, sep="\n  ")
    return 0


def sheet(args):
    """Contact sheet: every screenshot in a folder, labelled with its file name and capture note."""
    d = args.folder
    notes = {}
    if os.path.exists(os.path.join(d, "shots.csv")):
        notes = {r.get("png", ""): r.get("note", "") for r in read_csv(os.path.join(d, "shots.csv"))}
    files = sorted(f for f in os.listdir(d) if f.lower().endswith((".png", ".jpg", ".jpeg")) and not any(f.startswith(x) for x in args.skip))
    W, cols = args.thumb, args.cols
    H = int(W * 16 / 9)
    per = cols * args.rows
    made = []
    for k in range(0, len(files), per):
        chunk = files[k:k + per]
        rows = (len(chunk) + cols - 1) // cols
        out = PILImage.new("RGB", (cols * W, rows * (H + 28)), "white")
        dr = ImageDraw.Draw(out)
        for i, f in enumerate(chunk):
            im = PILImage.open(os.path.join(d, f)).convert("RGB")
            im.thumbnail((W, H))
            x, y = (i % cols) * W, (i // cols) * (H + 28)
            out.paste(im, (x, y + 28))
            dr.text((x + 2, y + 1), f[:30], fill="black")
            dr.text((x + 2, y + 14), notes.get(f, "")[:30], fill="#555555")
        name = f"{os.path.splitext(args.out)[0]}_{k // per + 1}.jpg" if len(files) > per else args.out
        out.save(name, quality=82)
        made.append(name)
    print(f"{len(files)} screenshots ->", *made, sep="\n  ")
    return 0


def ruler(args):
    """A screenshot (or a box of it) with a pixel grid labelled in the original's coordinates, for crop boxes."""
    im = PILImage.open(args.png).convert("RGB")
    x0, y0 = 0, 0
    if args.box:
        x0, y0, x1, y1 = (int(v) for v in args.box.split(","))
        im = im.crop((x0, y0, x1, y1))
    s = args.width / im.width
    w0, h0 = im.size
    im = im.resize((args.width, round(im.height * s)))
    dr = ImageDraw.Draw(im)
    step = args.step
    first = lambda o: -(-o // step) * step
    for gx in range(first(x0), x0 + w0 + 1, step):
        px = round((gx - x0) * s)
        dr.line([(px, 0), (px, im.height)], fill=(255, 0, 0) if gx % (step * 2) == 0 else (255, 160, 160), width=1)
        dr.text((px + 2, 2), str(gx), fill=(255, 0, 0))
    for gy in range(first(y0), y0 + h0 + 1, step):
        py = round((gy - y0) * s)
        dr.line([(0, py), (im.width, py)], fill=(255, 0, 0) if gy % (step * 2) == 0 else (255, 160, 160), width=1)
        dr.text((2, py + 2), str(gy), fill=(255, 0, 0))
    im.save(args.out, quality=85)
    print(f'wrote {args.out}: labels are pixels of the original; use them as "crop": [x0, y0, x1, y1]')
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("draft", help="starter content JSON from an export folder")
    a.add_argument("--export", required=True, help="teardown export folder (levels_summary.csv, difficulty.csv, shots/)")
    a.add_argument("--game", required=True, help="game name as it should appear in the file names")
    a.add_argument("--lang", default="vi", choices=("vi", "en"), help="header language (vi = the team templates)")
    a.add_argument("--out", help="content file (default <export>/docs.json)")
    a.add_argument("--force", action="store_true", help="overwrite an existing content file")
    b = sub.add_parser("build", help="write both workbooks from the content JSON")
    b.add_argument("content")
    b.add_argument("--out", required=True, help="folder for the two .xlsx files")
    b.add_argument("--only", choices=("gdd", "ro"), help="build just one workbook")
    c = sub.add_parser("check", help="TODO cells, empty sheets, image counts")
    c.add_argument("xlsx", nargs="+")
    p = sub.add_parser("preview", help="HTML render of a workbook for a screenshot")
    p.add_argument("xlsx")
    p.add_argument("--out", required=True)
    p.add_argument("--rows", type=int, default=60, help="rows per sheet (default 60)")
    p.add_argument("--no-shots", action="store_true", help="HTML only; skip the per-sheet JPEGs (Edge/Chrome headless)")
    s = sub.add_parser("sheet", help="contact sheet of a screenshot folder, with names and capture notes")
    s.add_argument("folder")
    s.add_argument("--out", required=True, help=".jpg (numbered when there are more shots than fit)")
    s.add_argument("--skip", nargs="*", default=[], help="file-name prefixes to leave out (e.g. tap frames L004_t)")
    s.add_argument("--thumb", type=int, default=150)
    s.add_argument("--cols", type=int, default=10)
    s.add_argument("--rows", type=int, default=6)
    r = sub.add_parser("ruler", help="pixel grid on a screenshot for crop boxes")
    r.add_argument("png")
    r.add_argument("--out", required=True)
    r.add_argument("--box", help="x0,y0,x1,y1: zoom into this part")
    r.add_argument("--step", type=int, default=50)
    r.add_argument("--width", type=int, default=900)
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    return {"draft": draft, "build": build, "check": check, "preview": preview, "sheet": sheet, "ruler": ruler}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
