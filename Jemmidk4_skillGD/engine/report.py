"""Stage 6: standalone HTML teardown report (Jemmidk4 palette) + level charts from the extractor's build_report.py."""
import html, json, os, subprocess, sys

from . import EXTRACTOR, log

CSS = """body{font-family:'Segoe UI',sans-serif;margin:0;background:#F4F0F9;color:#2b2140}
header{background:linear-gradient(135deg,#3B1F5C,#5B2A86);color:#fff;padding:28px 40px}
header h1{margin:0;font-size:28px}header p{margin:6px 0 0;opacity:.85}
main{max-width:1180px;margin:0 auto;padding:24px 40px 60px}
h2{color:#5B2A86;border-bottom:2px solid #E9E1F5;padding-bottom:6px;margin-top:34px}
.tiles{display:flex;flex-wrap:wrap;gap:12px}.tile{background:#fff;border-radius:12px;padding:14px 20px;min-width:140px;box-shadow:0 1px 4px #0001}
.tile b{display:block;font-size:26px;color:#7C3AED}.tile span{color:#6b5f80;font-size:13px}
table{border-collapse:collapse;width:100%;background:#fff;border-radius:10px;overflow:hidden;font-size:13px;margin:8px 0}
th{background:#5B2A86;color:#fff;text-align:left;padding:7px 10px}td{padding:6px 10px;border-bottom:1px solid #E9E1F5;vertical-align:top}
.tag{display:inline-block;background:#DDF3EF;color:#1F8A80;border-radius:10px;padding:1px 9px;font-size:12px;margin:2px}
.warn{background:#FBD9DF;color:#B4234A;padding:10px 14px;border-radius:8px;margin:10px 0}
.ok{background:#DDF3EF;color:#1F6a62;padding:10px 14px;border-radius:8px;margin:10px 0}
code{background:#E9E1F5;padding:1px 5px;border-radius:4px}"""


def tbl(head, rows, limit=200):
    if not rows:
        return "<p><i>không có</i></p>"
    h = "".join(f"<th>{html.escape(str(x))}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{html.escape(str(c))}</td>" for c in r) + "</tr>" for r in rows[:limit])
    more = f"<p><i>… và {len(rows) - limit} dòng nữa (xem GDD)</i></p>" if len(rows) > limit else ""
    return f"<table><tr>{h}</tr>{b}</table>{more}"


def build(F, info, scan, lv, out, gdd_line):
    g = F["game"]
    parts = [f"<header><h1>{html.escape(g['name'])} — Teardown</h1><p>{html.escape(g['package'])} · v{html.escape(g['build'])} · "
             f"{html.escape(g['engine'])} {html.escape(g['scripting'])} {html.escape(g.get('unity_version', ''))}</p></header><main>"]
    tiles = [(lv.get("count", 0), "level giải được"), (len(F["boosters"]), "booster"), (len(F["blockers"]), "blocker"), (len(F["screens"]), "màn hình"),
             (len(F["features"]), "feature"), (len(F["iap"]), "product IAP"), (len(F["remote_keys"]), "key config"), (F["classes"], "class game")]
    parts.append('<div class="tiles">' + "".join(f'<div class="tile"><b>{a}</b><span>{b}</span></div>' for a, b in tiles) + "</div>")
    ms = info.get("metadata_status", "")
    if ms and not ms.startswith("OK") and info.get("scripting") == "IL2CPP":
        parts.append(f'<div class="warn"><b>Blocker:</b> metadata {html.escape(ms)}. Chỉ phân tích được phần đọc rõ (asset, manifest, SDK).</div>')
    if not lv.get("count"):
        parts.append(f'<div class="warn"><b>Level:</b> {html.escape(lv.get("source", "không giải được"))}. Báo cáo này là blocker report cho phần level.</div>')
    else:
        parts.append(f'<div class="ok"><b>Level:</b> {lv["count"]} level từ <code>{html.escape(lv["source"])}</code>.</div>')
    if lv.get("blocker"):
        parts.append(f'<div class="warn"><b>Blocker level:</b> {html.escape(lv["blocker"])}</div>')
    parts.append(f'<p>GDD: <code>{html.escape(gdd_line)}</code></p>')
    parts.append("<h2>Build &amp; SDK</h2>" + tbl(["Mục", "Giá trị"], [
        ("Package", g["package"]), ("Phiên bản", g["build"]), ("minSdk / targetSdk", f"{info.get('min_sdk')} / {info.get('target_sdk')}"),
        ("ABI", ", ".join(info.get("abis", []))), ("APK", ", ".join(info.get("apks", []))), ("Số file assets", info.get("asset_files")),
        ("Metadata", ms)]))
    parts.append("<p>" + "".join(f'<span class="tag">{html.escape(s)}</span>' for s in info.get("sdks", [])) + "</p>")
    parts.append("<h2>Booster</h2>" + tbl(["Tên", "Enum", "Giá trị", "Trạng thái"], [(x["name"], x["enum"], x["value"], "live" if x["live"] else "dead?") for x in F["boosters"]]))
    parts.append("<h2>Blocker / yếu tố bàn chơi</h2>" + tbl(["Tên", "Enum", "Giá trị", "Trạng thái"], [(x["name"], x["enum"], x["value"], "live" if x["live"] else "dead?") for x in F["blockers"]]))
    parts.append("<h2>Feature (suy từ class)</h2>" + tbl(["Feature", "Class", "Trạng thái"], [(f["name"], ", ".join(f["classes"]), "live" if f["live"] else "off?") for f in F["features"]]))
    parts.append("<h2>Màn hình / popup</h2>" + tbl(["Class", "Loại"], [(s["name"], s["kind"]) for s in F["screens"]]))
    parts.append("<h2>IAP product</h2>" + tbl(["Product ID", "Nguồn"], [(p["id"], p.get("source", "")) for p in F["iap"]]))
    parts.append("<h2>Quảng cáo</h2>" + tbl(["Vị trí / key", "Giá trị", "Nguồn"], [(a.get("name", ""), a.get("value", ""), a.get("source", "")) for a in F["ads"]]))
    parts.append("<h2>Config mặc định (TextAsset)</h2>")
    for name, kv in F["config_assets"].items():
        parts.append(f"<h3>{html.escape(name)}</h3>" + tbl(["Key", "Giá trị"], list(kv.items()), 80))
    parts.append("<h2>Remote config key (đoán từ chuỗi)</h2>" + tbl(["Key", "Giá trị", "Nguồn"], [(k["key"], k["value"], k["source"]) for k in F["remote_keys"]], 150))
    names = (scan or {}).get("names", {})
    parts.append("<h2>Tài nguyên</h2>" + tbl(["Loại", "Số lượng", "Ví dụ"], [(k, len(v), ", ".join(v[:8])) for k, v in names.items() if v]))
    parts.append("<p style='color:#8a7fa0;margin-top:40px'>Jemmidk4 · mọi mục tự động trích từ build; nhãn [inferred] cần xác nhận khi chơi.</p></main>")
    page = f"<!doctype html><meta charset='utf-8'><title>{html.escape(g['name'])} teardown</title><style>{CSS}</style>" + "\n".join(parts)
    path = os.path.join(out, "bao_cao.html")
    open(path, "w", encoding="utf-8").write(page)
    # level charts
    if lv.get("count") and lv.get("metrics"):
        try:
            cmd = [sys.executable, os.path.join(EXTRACTOR, "scripts", "build_report.py"), "--csv", lv["csv"], "--order", "order", "--name", "name",
                   "--metrics", ",".join(lv["metrics"][:8]), "--title", g["name"], "--out", os.path.join(out, "bao_cao_level.html")]
            if lv.get("flags"):
                cmd += ["--flags", ",".join(lv["flags"])]
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf8", errors="replace", timeout=300)
            if r.returncode:
                log("  ! build_report: " + (r.stderr or r.stdout)[-200:])
            else:
                log("  Biểu đồ level: bao_cao_level.html")
        except Exception as e:
            log(f"  ! build_report: {e}")
    return path
