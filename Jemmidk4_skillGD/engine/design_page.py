"""level_design.html: the agent-written principles and designer reads as one readable page, with board pictures.

Built only from levels/principles_agent.json and levels/scenarios.json; automatic drafts are not published.
"""
import html, json, os

from . import log, principles

SCENARIOS = "scenarios.json"
SECTIONS = (("level_rows", "Nguyên lý level", "Cách bố trí", "Ví dụ minh họa"),
            ("mechanic_rows", "Nguyên lý mechanic", "Đặt ở đâu", "Bẫy người chơi"))
CSS = """body{font:16px/1.55 Segoe UI,sans-serif;max-width:900px;margin:auto;padding:24px 16px;background:#f7f6f2;color:#222}
article{display:flex;gap:18px;background:#fff;border:1px solid #ddd;border-radius:10px;padding:14px;margin:10px 0}
img{width:190px;max-height:320px;object-fit:contain;align-self:flex-start} h3{margin:0 0 6px} p{margin:5px 0} small{color:#666}
@media(max-width:600px){article{flex-direction:column} img{margin:auto}}"""


def _read(folder, name, empty):
    path = os.path.join(folder, name)
    return json.load(open(path, encoding="utf8")) if os.path.exists(path) else empty


def build(F, lv, out):
    """-> path of level_design.html, or None when the agent has written nothing yet."""
    if not lv.get("csv"):
        return None
    folder = os.path.dirname(lv["csv"])
    agent = _read(folder, principles.AGENT_FILE, {})
    reads = sorted(_read(folder, SCENARIOS, []), key=lambda r: r["o"])
    if not reads and not any(agent.get(s[0]) for s in SECTIONS):
        return None
    e = lambda v: html.escape(str(v or ""))

    def card(level, title, lines):
        pic = ""
        if level and os.path.exists(os.path.join(folder, "img", f"level_{level}.png")):
            pic = f'<img loading="lazy" src="levels/img/level_{int(level)}.png" alt="Level {int(level)}">'
        return f"<article>{pic}<div><h3>{e(title)}</h3>{''.join(lines)}</div></article>"

    def line(label, value):
        return f"<p><b>{label}:</b> {e(value)}</p>" if value else ""

    links, body = [], []
    for key, title, layout, example in SECTIONS:
        rows = agent.get(key) or []
        if not rows:
            continue
        links.append(f'<a href="#{key}">{title}</a>')
        body.append(f'<h2 id="{key}">{title}</h2>')
        groups = list(dict.fromkeys(r["group"] for r in rows))
        n = 0
        for g in groups:
            body.append(f"<h4>{e(g)}</h4>")
            for r in (r for r in rows if r["group"] == g):
                n += 1
                level = r.get("level")
                body.append(card(level, f"{n}. {r.get('name', '')}" + (f" (L{level})" if level else ""), [
                    line(layout, r.get("layout")), line(example, r.get("example")), line("Cách đọc bàn", r.get("detail")),
                    f"<p><small>Căn cứ: {e(r.get('evidence'))}</small></p>"]))
    if reads:
        links.append('<a href="#kb">Kịch bản level</a>')
        body.append('<h2 id="kb">Kịch bản level</h2>')
        for r in reads:
            miss = f"<p><small>Chưa vẽ trong ảnh: {e(r['miss'])}</small></p>" if r.get("miss") else ""
            body.append(card(r["o"], f"Level {r['o']}" + (f" · {r['kind']}" if r.get("kind") else ""), [f"<p>{e(r['note'])}</p>", miss]))
    name = e(F["game"]["name"])
    page = (f'<!DOCTYPE html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{name} - Level design</title><style>{CSS}</style></head><body><h1>{name}: level design</h1>"
            f"<p>Do agent đọc từ dữ liệu level; nhãn nguồn ghi ở từng mục.</p><p>{' · '.join(links)}</p>{''.join(body)}</body></html>")
    target = os.path.join(out, "level_design.html")
    open(target, "w", encoding="utf8").write(page)
    log(f"  level_design.html: {len(reads)} kịch bản")
    return target
