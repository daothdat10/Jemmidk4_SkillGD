#!/usr/bin/env python3
"""Build a level explorer: one card per level in play order, filterable, with auto design notes. Ships next to the report.

    py -3 explorer.py --csv levels_summary.csv --order order --name name --difficulty <dir>/difficulty.csv \
        --metrics buses,colours,passengers --elements locked,mystery,ice --flag difficulty \
        [--notes notes.csv] [--images "img/level_{order}.png"] --title "Game X" --out <export>/levels.html

--difficulty  the CSV written by difficulty.py (index, local median, hard, new elements) - required: the notes use it
--notes       optional CSV with columns order,note : your designer read for key levels (tutorials, spikes, oddities);
              those cards are marked "designer read" and the rest show auto notes only
--images      optional path pattern relative to the HTML (board render or screenshot per level)

Auto notes per level: first appearance of an element (+ whether it lands on an easier-than-local level),
hard/super-hard flag, spike/valley vs local median, breather right after a hard level, first combination of two
elements, metric records. Output is one self-contained HTML file (no external scripts), light/dark aware.
On top: a zoomable curve (levelchart.py: index by tier + the first 3 metrics); clicking a bar jumps to its card.
Every card has an anchor, so levels.html#L51 opens level 51 (the report's charts link here).
--tier-names "0=normal,1=HARD,2=SUPER HARD" names the flag values.
"""
import argparse, csv, html, json, os, sys


def num(v):
    try: return float(v)
    except (TypeError, ValueError): return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", required=True); ap.add_argument("--order", required=True); ap.add_argument("--name", default="")
    ap.add_argument("--difficulty", required=True); ap.add_argument("--metrics", required=True)
    ap.add_argument("--elements", default=""); ap.add_argument("--flag"); ap.add_argument("--notes"); ap.add_argument("--images")
    ap.add_argument("--title", default="Levels"); ap.add_argument("--out", required=True)
    ap.add_argument("--tier-names", help='"0=normal,1=HARD,2=SUPER HARD"')
    a = ap.parse_args()
    rows = sorted((r for r in csv.DictReader(open(a.csv, encoding="utf-8-sig")) if num(r.get(a.order)) is not None), key=lambda r: num(r[a.order]))
    diff = {int(num(r["order"])): r for r in csv.DictReader(open(a.difficulty, encoding="utf8"))}
    notes = {int(num(r["order"])): r.get("note", "") for r in csv.DictReader(open(a.notes, encoding="utf-8-sig"))} if a.notes else {}
    metrics = [m.strip() for m in a.metrics.split(",") if m.strip()]
    elements = [e.strip() for e in a.elements.split(",") if e.strip()]
    best = {m: max((num(r.get(m)) or 0) for r in rows) for m in metrics}
    seen_combo, prev_hard, data = set(), False, []
    for r in rows:
        o = int(num(r[a.order])); d = diff.get(o, {}); idx = num(d.get("index")); loc = num(d.get("local_median"))
        hard = d.get("hard") == "1"; flag = r.get(a.flag, "") if a.flag else ""
        used = [e for e in elements if (num(r.get(e)) or 0) > 0]
        auto = []
        for e in filter(None, (d.get("new_elements") or "").split("|")):
            auto.append(f"NEW: {e}" + (" on an easier-than-local level (teach)" if idx is not None and loc is not None and idx < loc - 3 else
                                       " on a harder-than-local level" if idx is not None and loc is not None and idx > loc + 3 else ""))
        if hard: auto.append(f"hard (flag {flag})" if flag not in ("", "0", "0.0") else "hard by index")
        if idx is not None and loc is not None:
            if idx >= loc + 15: auto.append(f"spike +{idx - loc:.0f} vs local")
            elif idx <= loc - 15: auto.append(f"valley {idx - loc:.0f} vs local")
        if prev_hard and not hard: auto.append("breather after hard")
        if len(used) >= 2:
            key = "+".join(sorted(used[:2]))
            if key not in seen_combo: seen_combo.add(key); auto.append(f"first combo {key}")
        for m in metrics:
            if num(r.get(m)) == best[m] and best[m]: auto.append(f"max {m}")
        prev_hard = hard
        data.append(dict(o=o, n=r.get(a.name, "") if a.name else "", i=idx, l=loc, h=hard, f=flag,
                         m={m: r.get(m, "") for m in metrics}, e={e: r.get(e, "") for e in used},
                         auto=auto, note=notes.get(o, ""), img=a.images.format(order=o, **{k: v for k, v in r.items() if k and k.isidentifier()}) if a.images else ""))

    page = TEMPLATE.replace("__TITLE__", html.escape(a.title)).replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")) \
        .replace("__ELEMENTS__", json.dumps(elements)).replace("__METRICS__", json.dumps(metrics))
    page = page.replace("__CURVE__", curve(a, data, metrics, diff))
    open(a.out, "w", encoding="utf8").write(page)
    print(f"{len(data)} level cards, {sum(1 for d in data if d['note'])} with designer notes, {sum(1 for d in data if d['auto'])} with auto notes -> {a.out}")


def curve(a, data, metrics, diff):
    """Zoomable curve above the cards; a click jumps to the level's card."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import levelchart as lc

    def key(d):
        if not a.flag: return "1" if d["h"] else "0"
        v = num(d["f"]); return str(int(v)) if v is not None and v.is_integer() else (str(v) if v is not None else "0")
    tiers = [key(d) for d in data]
    names = {"0": "normal", "1": "hard", "2": "super hard"} if a.flag else {"0": "normal", "1": "hard (index)"}
    if a.tier_names:
        names.update({k.strip(): v.strip() for k, _, v in (p.partition("=") for p in a.tier_names.split(",") if p.strip())})
    present = sorted(set(tiers), key=lambda t: num(t) if num(t) is not None else 0)
    cols = {"order": [d["o"] for d in data], "tier": tiers, "index": [d["i"] for d in data], "local": [d["l"] for d in data]}
    panels = [{"type": "bar", "y": "index", "label": "difficulty index", "max": 100, "height": 160,
               "lines": [{"y": "local", "name": "rolling median"}]}]
    for m in metrics[:3]:
        cols[m] = [num(d["m"].get(m)) for d in data]
        panels.append({"type": "bar", "y": m, "label": m, "height": 80})
    marks = [{"at": o, "label": "+" + "+".join(filter(None, (r.get("new_elements") or "").split("|")))}
             for o, r in sorted(diff.items()) if r.get("new_elements")]
    n = len(data)
    spec = {"x": "order", "title": "Difficulty curve", "data": cols, "panels": panels, "markers": marks,
            "category": {"field": "tier", "names": {k: names.get(k, f"tier {k}") for k in present}},
            "presets": [[data[0]["o"], data[min(k, n) - 1]["o"]] for k in (30, 100) if n > k + 10],
            "link": "#L{x}", "linkTarget": "_self"}
    lc.reset()
    return lc.embed(spec)


TEMPLATE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__ Levels</title><style>
:root{--bg:#f7f7f5;--card:#fff;--ink:#1c1c1a;--mute:#6b6b66;--line:#e3e2dc;--accent:#1d4ed8;--hard:#c2410c;--new:#15803d;--note:#7c3aed}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#151514;--card:#1f1f1d;--ink:#ecebe6;--mute:#a19f97;--line:#34332f;--accent:#7aa2ff;--hard:#fb923c;--new:#4ade80;--note:#c4b5fd}}
:root[data-theme=dark]{--bg:#151514;--card:#1f1f1d;--ink:#ecebe6;--mute:#a19f97;--line:#34332f;--accent:#7aa2ff;--hard:#fb923c;--new:#4ade80;--note:#c4b5fd}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 system-ui,sans-serif}
header{position:sticky;top:0;background:var(--bg);border-bottom:1px solid var(--line);padding:12px 16px;z-index:2}
h1{font-size:18px;margin:0 0 8px}.bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
input,select{background:var(--card);color:var(--ink);border:1px solid var(--line);border-radius:6px;padding:6px 8px;font:inherit}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:12px;padding:16px}
.c{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px;min-width:0}
.c.h{border-color:var(--hard)}.top{display:flex;justify-content:space-between;align-items:baseline;gap:8px}
.lv{font-weight:700;font-size:16px}.nm{color:var(--mute);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.meter{height:6px;background:var(--line);border-radius:3px;margin:8px 0;position:relative}
.meter i{position:absolute;inset:0 auto 0 0;background:var(--accent);border-radius:3px}.meter b{position:absolute;top:-3px;width:2px;height:12px;background:var(--ink)}
.kv{display:flex;flex-wrap:wrap;gap:4px 10px;color:var(--mute);font-size:12px}.kv span b{color:var(--ink);font-weight:600}
.tag{display:inline-block;font-size:11px;border-radius:999px;padding:1px 8px;margin:6px 4px 0 0;border:1px solid var(--line)}
.tag.new{color:var(--new);border-color:var(--new)}.tag.hard{color:var(--hard);border-color:var(--hard)}
.note{margin-top:8px;padding-top:8px;border-top:1px dashed var(--line)}.note.d{color:var(--note)}
.c img{width:100%;border-radius:6px;margin-top:8px;background:var(--line)}.count{color:var(--mute)}
.curve{padding:12px 16px 0}.curve summary{cursor:pointer;color:var(--mute);margin-bottom:6px}.c.hit{outline:3px solid var(--accent);outline-offset:2px}
.lc{--lc-ink:var(--ink);--lc-ink2:var(--mute);--lc-grid:var(--line);--lc-surface:var(--card)}
</style></head><body><header><h1>__TITLE__ · level explorer</h1><div class="bar">
<input id="q" placeholder="level, name or note" size="16"><select id="t"><option value="">all tiers</option><option value="h">hard only</option><option value="n">normal only</option></select>
<select id="e"><option value="">any element</option></select><select id="k"><option value="">all cards</option><option value="new">first appearances</option><option value="note">designer read</option><option value="spike">spikes &amp; valleys</option></select>
<span class="count" id="cnt"></span></div></header><details class="curve" open><summary>Difficulty curve (zoomable)</summary>__CURVE__</details><main class="grid" id="g"></main><script>
const D=__DATA__,E=__ELEMENTS__,M=__METRICS__,g=document.getElementById('g');
E.forEach(x=>{const o=document.createElement('option');o.value=x;o.textContent=x;document.getElementById('e').append(o)});
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
function card(d){const tags=d.auto.map(a=>`<span class="tag ${a.startsWith('NEW')?'new':a.startsWith('hard')?'hard':''}">${esc(a)}</span>`).join('');
const kv=M.map(m=>`<span>${esc(m)} <b>${esc(d.m[m])}</b></span>`).join('')+Object.entries(d.e).map(([k,v])=>`<span>${esc(k)} <b>${esc(v)}</b></span>`).join('');
const meter=d.i==null?'':`<div class="meter" title="difficulty index ${d.i} (local median ${d.l})"><i style="width:${d.i}%"></i><b style="left:${d.l}%"></b></div>`;
return `<article class="c ${d.h?'h':''}" id="L${d.o}"><div class="top"><span class="lv">L${d.o}</span><span class="nm">${esc(d.n)}</span><span>${d.i==null?'':d.i}</span></div>${meter}<div class="kv">${kv}</div>${tags}`+
(d.note?`<div class="note d"><b>Designer read:</b> ${esc(d.note)}</div>`:'')+(d.img?`<img loading="lazy" src="${esc(d.img)}" alt="L${d.o}">`:'')+`</article>`}
function draw(){const q=document.getElementById('q').value.toLowerCase(),t=document.getElementById('t').value,e=document.getElementById('e').value,k=document.getElementById('k').value;
const r=D.filter(d=>(!q||(`l${d.o} ${d.n} ${d.note} ${d.auto.join(' ')}`).toLowerCase().includes(q))&&(!t||(t==='h')===d.h)&&(!e||d.e[e]!==undefined)&&
(!k||(k==='new'&&d.auto.some(a=>a.startsWith('NEW')))||(k==='note'&&d.note)||(k==='spike'&&d.auto.some(a=>/spike|valley/.test(a)))));
if(S>=r.length)S=0;g.innerHTML=r.slice(S,S+600).map(card).join('');
document.getElementById('cnt').textContent=`${r.length} of ${D.length} levels`+(r.length>600?` (showing ${S+1}-${Math.min(r.length,S+600)})`:'')}
let S=0;['q','t','e','k'].forEach(id=>document.getElementById(id).addEventListener('input',()=>{S=0;draw()}));draw();
function jump(){const m=location.hash.match(/^#L(\d+)$/);if(!m)return;const o=+m[1];let el=document.getElementById('L'+o);
if(!el){['q','t','e','k'].forEach(id=>document.getElementById(id).value='');const i=D.findIndex(d=>d.o===o);if(i<0)return;S=Math.max(0,i-300);draw();el=document.getElementById('L'+o)}
if(!el)return;el.scrollIntoView({block:'center'});el.classList.add('hit');setTimeout(()=>el.classList.remove('hit'),1800)}
addEventListener('hashchange',jump);jump();
</script></body></html>"""

if __name__ == "__main__":
    main()
