"""Jemmidk4 MCP server: lets an agent command the teardown tool and accept its output with few tokens.

Tools
  jemmidk4_analyze / jemmidk4_status      run the pipeline as a background job
  jemmidk4_summary                        compact acceptance report (counts, coverage, blockers, gaps per sheet)
  jemmidk4_gaps                           exact cells that still need the agent (chưa có / [inferred])
  jemmidk4_fill                           write agent findings into GDD cells (card field or table row)
  jemmidk4_verify                         re-run coverage + gap count
  jemmidk4_principles / _write_principles digest for, and writing of, the two principle sheets
  jemmidk4_facts_query                    search facts.json / il2cpp.cs without reading the whole file
  jemmidk4_device_*                       adb helpers so the agent can play on an emulator (small JPEG screenshots)
"""
import glob, json, os, re, subprocess, sys, time, uuid

from mcp.server.fastmcp import FastMCP

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
PY = os.path.join(ROOT, ".venv", "Scripts", "python.exe")
PY = PY if os.path.exists(PY) else sys.executable
JOBS_DIR = os.path.join(ROOT, "jobs"); os.makedirs(JOBS_DIR, exist_ok=True)
NA = "chưa có (cần chơi)"
mcp = FastMCP("jemmidk4")


# ============================================================ jobs
def _job_file(jid): return os.path.join(JOBS_DIR, f"{jid}.json")


def _load(jid):
    try:
        return json.load(open(_job_file(jid), encoding="utf-8"))
    except Exception:
        raise ValueError(f"job '{jid}' không tồn tại")


@mcp.tool()
def jemmidk4_analyze(inputs: list[str], out_dir: str = "", dump_il2cpp: bool = True, extract_levels: bool = True, build_gdd: bool = True) -> dict:
    """Start the teardown pipeline on APK/XAPK/APKS files or folders (background). Returns job_id and the output folder.
    Poll jemmidk4_status; when done call jemmidk4_summary."""
    for p in inputs:
        if not os.path.exists(p):
            return {"error": f"không thấy: {p}"}
    jid = uuid.uuid4().hex[:8]
    name = os.path.splitext(os.path.basename(inputs[0].rstrip("\\/")))[0][:50] or "app"
    out = out_dir or os.path.join(ROOT, "output", f"{name}_{time.strftime('%Y%m%d_%H%M%S')}")
    log = os.path.join(JOBS_DIR, f"{jid}.log")
    cmd = [PY, "-X", "utf8", "-m", "engine.run", *inputs, "--out", out]
    if not dump_il2cpp: cmd.append("--no-dump")
    if not extract_levels: cmd.append("--no-levels")
    if not build_gdd: cmd.append("--no-gdd")
    with open(log, "wb") as lf:
        proc = subprocess.Popen(cmd, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=lf, stderr=subprocess.STDOUT, env=dict(os.environ, PYTHONIOENCODING="utf-8"),
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    json.dump(dict(id=jid, pid=proc.pid, out=out, log=log, started=time.time()), open(_job_file(jid), "w", encoding="utf-8"))
    return {"job_id": jid, "out_dir": out}


def _alive(pid):
    r = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    return str(pid) in r.stdout


@mcp.tool()
def jemmidk4_status(job_id: str, tail: int = 4) -> dict:
    """Job state: running/done/failed, stage, progress %, last log lines."""
    j = _load(job_id)
    if not _alive(j["pid"]):
        time.sleep(1.5)          # let the final ##RESULT line land before judging done/failed
    txt = open(j["log"], encoding="utf-8", errors="replace").read()
    lines = txt.splitlines()
    stage = next((l[8:] for l in reversed(lines) if l.startswith("##STAGE")), "")
    prog = next((l for l in reversed(lines) if l.startswith("##PROGRESS")), "##PROGRESS 0")
    res = next((json.loads(l[9:]) for l in reversed(lines) if l.startswith("##RESULT")), None)
    state = "running" if _alive(j["pid"]) and not res else ("done" if res and res.get("ok") else "failed")
    plain = [l for l in lines if not l.startswith("##")][-tail:]
    return {"state": state, "stage": stage, "progress": prog.split(" ")[1], "out_dir": j["out"], "result": res, "log_tail": plain}


# ============================================================ workbook scanning
def _books(out):
    return sorted(glob.glob(os.path.join(glob.escape(out), "* GDD", "**", "*.xlsx"), recursive=True))


def _layout(out):
    try:
        return json.load(open(os.path.join(out, "gdd_layout.json"), encoding="utf-8"))
    except Exception:
        return {}


def _short(path):
    return re.sub(r"^\[.*?\]\s*(- )?", "", os.path.basename(path))[:-5]


def _name_cell(sl, ws, cell):
    """-> (row key, column header) of a cell, from the layout written by engine/gdd.py."""
    for label, ref in sl.get("cells", {}).items():
        if ref == cell.coordinate:
            return label, ""
    if sl.get("first_row") and cell.row >= sl["first_row"]:
        header = next((h for h, c in sl["headers"].items() if c == cell.column_letter), cell.column_letter)
        return str(ws[f"{sl['key']}{cell.row}"].value or ""), header
    return cell.coordinate, ""


def _scan_gaps(out, book_filter="", with_inferred=False):
    import openpyxl
    gaps, layout = [], _layout(out)
    for p in _books(out):
        short = _short(p)
        if (book_filter and book_filter.lower() not in short.lower()) or "Level Design" in short:
            continue          # Level Design is data-derived and large: not an agent task
        wb = openpyxl.load_workbook(p)
        for ws in wb.worksheets:
            sl = layout.get(short, {}).get(ws.title, {})
            for row in ws.iter_rows():
                for c in row:
                    v = c.value
                    if v == NA or (with_inferred and isinstance(v, str) and v.startswith("[inferred]")):
                        key, column = _name_cell(sl, ws, c)
                        gaps.append(dict(book=short, sheet=ws.title, key=key, column=column, cell=c.coordinate, current=str(v)[:60]))
    return gaps


def _coverage(out):
    inv = os.path.join(out, "gdd_inventory.json")
    root = next(iter(glob.glob(os.path.join(glob.escape(out), "* GDD"))), None)
    if not (os.path.exists(inv) and root):
        return "không có GDD"
    r = subprocess.run([PY, "-X", "utf8", os.path.join(ROOT, "skills", "jemmidk4-gdd-builder", "scripts", "coverage.py"), inv, root],
                       capture_output=True, text=True, encoding="utf8", errors="replace", stdin=subprocess.DEVNULL)
    last = [l for l in r.stdout.splitlines() if l.strip()]
    return last[-1] if last else "?"


@mcp.tool()
def jemmidk4_summary(out_dir: str) -> dict:
    """Compact acceptance report for a finished job: what was extracted, blockers, GDD coverage, and gap counts per workbook/sheet.
    Read this instead of opening the Excel files."""
    fp = os.path.join(out_dir, "facts.json")
    if not os.path.exists(fp):
        return {"error": "chưa có facts.json — job chưa xong hoặc thất bại"}
    F = json.load(open(fp, encoding="utf-8"))
    info = json.load(open(os.path.join(out_dir, "app_info.json"), encoding="utf-8")) if os.path.exists(os.path.join(out_dir, "app_info.json")) else {}
    lm = os.path.join(out_dir, "levels", "levels_meta.json")
    lv = json.load(open(lm, encoding="utf-8")) if os.path.exists(lm) else {}
    gaps = _scan_gaps(out_dir)
    by = {}
    for g in gaps:
        by.setdefault(f"{g['book']} / {g['sheet']}", 0); by[f"{g['book']} / {g['sheet']}"] += 1
    blockers = []
    ms = info.get("metadata_status", "")
    if info.get("scripting") == "IL2CPP" and not ms.startswith("OK"):
        blockers.append(f"metadata IL2CPP: {ms}")
    if not lv.get("count"):
        blockers.append(f"level: {lv.get('source', 'không giải được')}")
    if lv.get("blocker"):
        blockers.append(lv["blocker"])
    if info.get("scripting") == "IL2CPP" and str(ms).endswith("39)"):
        blockers.append("metadata v39: chưa đọc được string literal → thiếu product id IAP / config quảng cáo / key remote (còn class+enum từ dump)")
    if info.get("engine") != "Unity":
        blockers.append(f"engine {info.get('engine')} — không có class/booster/blocker")
    if F.get("source") in ("none", "scan", "metadata-names"):
        blockers.append(f"không có dump IL2CPP đầy đủ (nguồn facts: {F.get('source')})")
    return {"game": F["game"], "sdks": info.get("sdks", []),
            "counts": {"levels": lv.get("count", 0), "boosters": len(F["boosters"]), "blockers": len(F["blockers"]), "screens": len(F["screens"]),
                       "features": len(F["features"]), "iap": len(F["iap"]), "ads": len(F["ads"]), "remote_keys": len(F["remote_keys"]), "classes": F["classes"]},
            "level_source": lv.get("source"), "level_metrics": lv.get("metrics", [])[:8],
            "blockers": blockers, "coverage": _coverage(out_dir), "agent_gaps_total": len(gaps), "agent_gaps_by_sheet": by,
            "next": "gọi jemmidk4_gaps(out_dir, book=...) để lấy ô cần điền, jemmidk4_fill để ghi, jemmidk4_verify để nghiệm thu"}


@mcp.tool()
def jemmidk4_gaps(out_dir: str, book: str = "", limit: int = 60, include_inferred: bool = False) -> dict:
    """Cells still marked 'chưa có (cần chơi)' (and optionally [inferred] card values). Filter by workbook short name, e.g. 'Core Gameplay'."""
    g = _scan_gaps(out_dir, book, include_inferred)
    return {"total": len(g), "shown": min(limit, len(g)), "gaps": g[:limit]}


@mcp.tool()
def jemmidk4_fill(out_dir: str, book: str, sheet: str, updates: list[dict], source: str = "[play]") -> dict:
    """Write findings into the GDD. book = short name ('Core Gameplay', or the feature name). Each update is {cell, value[, note]}
    (cell as returned by jemmidk4_gaps) or {key, value[, column, note]} (column for table sheets).
    source tag: [play] [code] [data] [inferred] [store]. Not supported for 'Level Design & Optimize' (charts would be lost)."""
    import openpyxl
    from openpyxl.comments import Comment
    if "level design" in book.lower():
        return {"error": "Level Design & Optimize không ghi qua tool này (mất biểu đồ); dữ liệu level đã tự động từ build."}
    books = _books(out_dir)
    path = next((p for p in books if book.lower() == _short(p).lower()), None) or next((p for p in books if book.lower() in _short(p).lower()), None)
    if not path:
        return {"error": f"không thấy workbook '{book}'"}
    wb = openpyxl.load_workbook(path)
    if sheet not in wb.sheetnames:
        return {"error": f"không có sheet '{sheet}'; có: {wb.sheetnames}"}
    ws, sl = wb[sheet], _layout(out_dir).get(_short(path), {}).get(sheet, {})
    done, missed = 0, []
    for u in updates:
        ref = u.get("cell") or sl.get("cells", {}).get(u.get("key", ""))
        if not ref and sl.get("first_row"):
            k = str(u.get("key", "")).strip().lower()
            row = next((r for r in range(sl["first_row"], ws.max_row + 1) if str(ws[f"{sl['key']}{r}"].value or "").strip().lower() == k), None)
            col = sl["headers"].get(u.get("column", ""))
            ref = f"{col}{row}" if row and col else None
        if not ref:
            missed.append(f"{u.get('key')} / {u.get('column', '')}: không thấy ô (cột: {list(sl.get('headers', {}))})"); continue
        ws[ref].value = u["value"]
        ws[ref].comment = Comment(f"{source} {u.get('note', '')}".strip(), "Jemmidk4")
        done += 1
    wb.save(path)
    return {"written": done, "missed": missed}


def _facts_lv(out_dir):
    F = json.load(open(os.path.join(out_dir, "facts.json"), encoding="utf-8"))
    lv = json.load(open(os.path.join(out_dir, "levels", "levels_meta.json"), encoding="utf-8"))
    lv["csv"] = os.path.join(out_dir, "levels", "levels_summary.csv") if lv.get("csv") else None
    return F, lv


@mcp.tool()
def jemmidk4_principles(out_dir: str, level: int = 0) -> dict:
    """Digest for writing the principle sheets: measured numbers, mechanics, draft rows. level=N returns that level's board data instead."""
    from engine import principles
    _, lv = _facts_lv(out_dir)
    return principles.board(lv, level) if level else principles.brief(lv)


@mcp.tool()
def jemmidk4_write_principles(out_dir: str, level_rows: list[dict] = [], mechanic_rows: list[dict] = []) -> dict:
    """Replace the draft in sheets 'Nguyên lý level' / 'Nguyên lý mechanic' with agent rows
    {group, name, layout, example, level, detail, evidence}. For mechanic rows: layout = where it is placed, example = the trap.
    Pictures are taken from <out_dir>/levels/img/level_N.png when present. Rebuilds Level Design & Optimize (charts kept)."""
    from engine import design_page, gdd, principles
    F, lv = _facts_lv(out_dir)
    if not lv["csv"]:
        return {"error": "không có dữ liệu level"}
    bad = [i for i, r in enumerate(level_rows + mechanic_rows) if not (r.get("group") and r.get("name") and r.get("evidence"))]
    if bad:
        return {"error": f"dòng thiếu group/name/evidence: {bad[:10]}"}
    path = os.path.join(out_dir, "levels", principles.AGENT_FILE)
    data = json.load(open(path, encoding="utf8")) if os.path.exists(path) else {}
    for key, rows in (("level_rows", level_rows), ("mechanic_rows", mechanic_rows)):
        if rows:
            data[key] = rows
    json.dump(data, open(path, "w", encoding="utf8"), ensure_ascii=False)
    book = gdd.level_design(F, lv, out_dir)
    page = design_page.build(F, lv, out_dir)
    return {"written": {k: len(v) for k, v in data.items()}, "workbook": book, "page": page}


@mcp.tool()
def jemmidk4_write_scenarios(out_dir: str, rows: list[dict]) -> dict:
    """Add designer reads {level, note, miss?, kind?} (merged with earlier ones), then rebuild levels.html,
    level_design.html and sheet 'Level order' (columns Kịch bản / Ảnh level). miss = mechanics the picture does not show.
    Pictures in <out_dir>/levels/img/level_N.png are used as they are."""
    from engine import design_page, explorer, gdd
    F, lv = _facts_lv(out_dir)
    if not lv["csv"]:
        return {"error": "không có dữ liệu level"}
    path = os.path.join(out_dir, "levels", explorer.SCENARIOS)
    old = {r["o"]: r for r in json.load(open(path, encoding="utf8"))} if os.path.exists(path) else {}
    for r in rows:
        old[int(r["level"])] = {**old.get(int(r["level"]), {}), "o": int(r["level"]), "note": str(r["note"]),
                                **{k: str(r[k]) for k in ("miss", "kind") if k in r}}
    json.dump(list(old.values()), open(path, "w", encoding="utf8"), ensure_ascii=False)
    page = explorer.build(F, lv, out_dir)
    if not page:
        return {"error": lv.get("warning") or "không dựng được trang"}
    book = gdd.level_design(F, lv, out_dir)          # after the explorer: it draws the pictures
    return {"scenarios": len(old), "page": page, "design_page": design_page.build(F, lv, out_dir), "workbook": book}


@mcp.tool()
def jemmidk4_verify(out_dir: str) -> dict:
    """Acceptance check: coverage line + how many gaps remain (per sheet, top 10)."""
    g = _scan_gaps(out_dir); by = {}
    for x in g:
        by[f"{x['book']} / {x['sheet']}"] = by.get(f"{x['book']} / {x['sheet']}", 0) + 1
    return {"coverage": _coverage(out_dir), "gaps_left": len(g), "by_sheet": dict(sorted(by.items(), key=lambda kv: -kv[1])[:10])}


@mcp.tool()
def jemmidk4_facts_query(out_dir: str, pattern: str, where: str = "facts", limit: int = 25) -> dict:
    """Regex search without loading big files into context. where='facts' (facts.json lists) | 'dump' (dump/il2cpp.cs lines) | 'textassets'."""
    rx = re.compile(pattern, re.I)
    hits = []
    if where == "dump":
        p = os.path.join(out_dir, "dump", "il2cpp.cs")
        if not os.path.exists(p):
            return {"error": "chưa có dump/il2cpp.cs"}
        for i, l in enumerate(open(p, encoding="utf8", errors="replace"), 1):
            if rx.search(l):
                hits.append(f"{i}: {l.strip()[:160]}")
                if len(hits) >= limit: break
    elif where == "textassets":
        for fp in glob.glob(os.path.join(out_dir, "_work", "textassets", "*")):
            t = open(fp, encoding="utf8", errors="replace").read()
            if rx.search(t) or rx.search(os.path.basename(fp)):
                hits.append(f"{os.path.basename(fp)} ({len(t)} bytes)")
                if len(hits) >= limit: break
    else:
        F = json.load(open(os.path.join(out_dir, "facts.json"), encoding="utf-8"))
        for sec in ("boosters", "blockers", "screens", "features", "iap", "ads", "remote_keys"):
            for it in F.get(sec, []):
                s = json.dumps(it, ensure_ascii=False)
                if rx.search(s):
                    hits.append(f"{sec}: {s[:200]}")
                    if len(hits) >= limit: break
        for cn, ci in F.get("class_index", {}).items():
            if len(hits) < limit and rx.search(cn):
                hits.append(f"class {cn}: {', '.join(ci['methods'][:6])}")
    return {"hits": hits}


# ============================================================ device (agent plays)
def _adb():
    for c in (r"D:\LDPlayer\LDPlayer14\adb.exe", r"C:\Program Files\BlueStacks_nxt\HD-Adb.exe", os.path.expandvars(r"%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe")):
        if os.path.exists(c): return c
    import shutil
    return shutil.which("adb") or "adb"


_server_up = False


def adb(*a, serial="", binary=False, timeout=120):
    global _server_up
    if not _server_up:   # the adb daemon inherits pipes and would block capture_output forever: start it detached first
        subprocess.Popen([_adb(), "start-server"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).wait(timeout=30)
        _server_up = True
    cmd = [_adb()] + (["-s", serial] if serial else []) + list(a)
    r = subprocess.run(cmd, capture_output=True, timeout=timeout, stdin=subprocess.DEVNULL)
    return r.stdout if binary else (r.stdout + r.stderr).decode("utf8", "replace").strip()


@mcp.tool()
def jemmidk4_device_list(connect: str = "") -> dict:
    """List adb devices (optionally adb connect host:port first, e.g. 127.0.0.1:5555)."""
    if connect: adb("connect", connect)
    return {"adb": _adb(), "devices": adb("devices").splitlines()[1:]}


@mcp.tool()
def jemmidk4_device_install(apks: list[str], serial: str = "", launch_package: str = "") -> dict:
    """Install APK(s) (install-multiple for splits). Optionally launch a package afterwards."""
    out = adb("install-multiple" if len(apks) > 1 else "install", "-r", *apks, serial=serial, timeout=600)
    if launch_package:
        adb("shell", "monkey", "-p", launch_package, "-c", "android.intent.category.LAUNCHER", "1", serial=serial)
    return {"result": out[-300:]}


@mcp.tool()
def jemmidk4_device_shot(name: str, serial: str = "", max_side: int = 640, out_dir: str = "") -> dict:
    """Screenshot saved as a small JPEG (cheap to read). Returns its path and the real screen size; tap coordinates use the REAL size."""
    from PIL import Image
    import io
    d = out_dir or os.path.join(ROOT, "shots"); os.makedirs(d, exist_ok=True)
    png = adb("exec-out", "screencap", "-p", serial=serial, binary=True)
    im = Image.open(io.BytesIO(png)).convert("RGB"); w, h = im.size
    s = max_side / max(w, h)
    p = os.path.join(d, re.sub(r"[^\w.-]", "_", name) + ".jpg")
    im.resize((int(w * s), int(h * s))).save(p, quality=70)
    return {"path": p, "real_size": [w, h], "scale": round(s, 4), "note": "toạ độ trong ảnh / scale = toạ độ thật để tap"}


@mcp.tool()
def jemmidk4_device_input(action: str, x: int = 0, y: int = 0, x2: int = 0, y2: int = 0, text: str = "", key: str = "", ms: int = 300, serial: str = "") -> dict:
    """action: tap | swipe | key (BACK, HOME…) | text | wait. Coordinates are REAL screen pixels."""
    if action == "tap": adb("shell", "input", "tap", str(x), str(y), serial=serial)
    elif action == "swipe": adb("shell", "input", "swipe", str(x), str(y), str(x2), str(y2), str(ms), serial=serial)
    elif action == "key": adb("shell", "input", "keyevent", key, serial=serial)
    elif action == "text": adb("shell", "input", "text", text.replace(" ", "%s"), serial=serial)
    elif action == "wait": time.sleep(ms / 1000)
    return {"ok": True}


@mcp.tool()
def jemmidk4_device_logcat(pattern: str = "", lines: int = 40, clear: bool = False, serial: str = "") -> dict:
    """Recent logcat lines matching a regex (e.g. 'Unity|applovin|remote|url'). clear=True empties the buffer first."""
    if clear:
        adb("logcat", "-c", serial=serial); return {"cleared": True}
    out = adb("logcat", "-d", "-t", "3000", serial=serial).splitlines()
    rx = re.compile(pattern, re.I) if pattern else None
    sel = [l[:200] for l in out if not rx or rx.search(l)]
    return {"lines": sel[-lines:], "matched": len(sel)}


if __name__ == "__main__":
    mcp.run()
