#!/usr/bin/env python3
"""Build the quantitative half of a teardown report from levels_summary.csv, so no level is left unanalysed.

    py -3 build_report.py --csv <export>/levels_summary.csv --order order --name name --title "Cube Blast" \
        --metrics cubes,colours,shooters,ammo_per_shooter --flags hard,hidden,frozen,linked --out <export>/report_data.html

Input: one CSV row per level.  --order = column with the play-order index (1..N in the live ordering, NOT
asset order); --name = display name; --metrics = numeric columns to chart; --flags = 0/1 or count columns
whose first appearance and usage per block matter (mechanics, difficulty flags). Any other columns are ignored.

Output: a self-contained HTML fragment (wrap it or paste its sections into the final artifact) with
  * stat tiles (levels, coverage, medians) and a coverage line if a `decoded` column (0/1) exists
  * one line chart per metric in play order with a rolling mean and hard-flag dots (if a flag named like hard/difficulty exists)
  * band table (1-10, 11-25, 26-50, 51-75, 76-100, then 50/100-wide) of medians per metric and flag counts
  * first-appearance table: the first play-order level where each flag/metric>0 occurs
  * usage heatmap data: levels per 50-block containing each flag
  * spikes (metric > 2x both neighbours) and top-10 per metric
plus <out>.json with all the computed numbers, so the narrative quotes exact values.
"""
import argparse, csv, json, math, statistics, html


def num(v):
    try: return float(v)
    except (TypeError, ValueError): return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True); ap.add_argument("--order", required=True); ap.add_argument("--name", required=True)
    ap.add_argument("--metrics", required=True); ap.add_argument("--flags", default=""); ap.add_argument("--title", default="Level teardown")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rows = [r for r in csv.DictReader(open(a.csv, encoding="utf8")) if num(r.get(a.order)) is not None]
    rows.sort(key=lambda r: num(r[a.order]))
    metrics = [m.strip() for m in a.metrics.split(",") if m.strip()]; flags = [f.strip() for f in a.flags.split(",") if f.strip()]
    N = len(rows)
    if N == 0:
        json.dump(dict(title=a.title, levels=0, decoded=0, note="no rows with a numeric order column; the report is a blocker report"), open(a.out + ".json", "w"), indent=1)
        open(a.out, "w", encoding="utf8").write(f"<title>{html.escape(a.title)} Teardown</title><p>No decoded levels. State the blocker and the exact errors in the report instead of charts.</p>")
        print("levels_summary.csv has 0 usable rows -> wrote a blocker stub; do not fabricate progression sections"); return
    hardcol = next((f for f in flags if f.lower() in ("hard", "difficulty", "is_hard", "hardflag")), None)
    dec = [r for r in rows if r.get("decoded") in (None, "", "1", "True", "true")]

    def col(m, rs=None): return [num(r.get(m)) for r in (rs or rows)]

    def med(xs):
        xs = [x for x in xs if x is not None]; return statistics.median(xs) if xs else None

    def fmt(x): return "–" if x is None else (f"{x:,.0f}" if abs(x) >= 100 or float(x).is_integer() else f"{x:.2f}")

    bands = [(1, 10), (11, 25), (26, 50), (51, 75), (76, 100)]
    hi = 100
    while hi < N:
        step = 50 if hi < 300 else 100; bands.append((hi + 1, min(N, hi + step))); hi += step
    bands = [(lo, h) for lo, h in bands if lo <= N]
    band_rows = []
    for lo, h in bands:
        rs = rows[lo - 1:h]
        band_rows.append(dict(band=f"{lo}–{h}", n=len(rs), **{m: med(col(m, rs)) for m in metrics}, **{f"{f}_levels": sum(1 for r in rs if (num(r.get(f)) or 0) > 0) for f in flags}))
    first = {}
    for f in flags + metrics:
        for r in rows:
            v = num(r.get(f))
            if v is not None and v > 0: first[f] = (int(num(r[a.order])), r[a.name]); break
    blocks = [(i * 50 + 1, min(N, i * 50 + 50)) for i in range(math.ceil(N / 50))]
    heat = {f: [sum(1 for r in rows[lo - 1:h] if (num(r.get(f)) or 0) > 0) for lo, h in blocks] for f in flags}
    spikes = {}; top = {}
    for m in metrics:
        xs = col(m); sp = []
        for i in range(1, N - 1):
            if xs[i] and xs[i - 1] and xs[i + 1] and xs[i] > 2 * max(xs[i - 1], xs[i + 1]): sp.append((int(num(rows[i][a.order])), rows[i][a.name], xs[i]))
        spikes[m] = sp[:20]
        top[m] = sorted([(xs[i], int(num(rows[i][a.order])), rows[i][a.name]) for i in range(N) if xs[i] is not None], reverse=True)[:10]
    hard_stats = None
    if hardcol:
        groups = {}
        for r in rows: groups.setdefault(int(num(r.get(hardcol)) or 0), []).append(r)
        hard_stats = {k: dict(n=len(v), **{m: med(col(m, v)) for m in metrics}) for k, v in sorted(groups.items())}
    data = dict(title=a.title, levels=N, decoded=len(dec), medians={m: med(col(m)) for m in metrics}, max={m: max([x for x in col(m) if x is not None], default=None) for m in metrics},
                bands=band_rows, first_appearance=first, heat=dict(blocks=blocks, values=heat), spikes=spikes, top=top, hard_stats=hard_stats,
                flag_totals={f: sum(1 for r in rows if (num(r.get(f)) or 0) > 0) for f in flags})
    json.dump(data, open(a.out + ".json", "w"), indent=1, default=str)

    series = [dict(i=int(num(r[a.order])), n=r[a.name], **{m: num(r.get(m)) for m in metrics}, h=int(num(r.get(hardcol)) or 0) if hardcol else 0) for r in rows]
    E = html.escape
    tiles = f"<div class='stat'><div class='v'>{N}</div><div class='l'>levels in play order</div></div>"
    if len(dec) != N or "decoded" in rows[0]: tiles += f"<div class='stat'><div class='v'>{len(dec)}/{N}</div><div class='l'>levels decoded</div></div>"
    for m in metrics: tiles += f"<div class='stat'><div class='v'>{fmt(data['medians'][m])}</div><div class='l'>median {E(m)}</div></div>"
    for f in flags[:3]: tiles += f"<div class='stat'><div class='v'>{data['flag_totals'][f]}</div><div class='l'>levels with {E(f)}</div></div>"
    charts = "".join(f"<div class='chart' id='c-{i}'><h3>{E(m)} per level</h3><div class='cap'>Play order 1–{N}; thick line = rolling mean over 31 levels" + (f"; dots = {E(hardcol)}" if hardcol else "") + "</div></div>" for i, m in enumerate(metrics))
    bh = "".join(f"<th class='num'>{E(m)}</th>" for m in metrics) + "".join(f"<th class='num'>{E(f)}</th>" for f in flags)
    bt = "".join("<tr><td>" + b["band"] + "</td>" + "".join(f"<td class='num'>{fmt(b[m])}</td>" for m in metrics) + "".join(f"<td class='num'>{b[f + '_levels']}</td>" for f in flags) + "</tr>" for b in band_rows)
    ft = "".join(f"<tr><td>{E(k)}</td><td class='num'>{v[0]}</td><td>{E(v[1])}</td></tr>" for k, v in first.items())
    hh = "".join(f"<th class='num'>{lo}–{h}</th>" for lo, h in blocks)
    ht = "".join(f"<tr><td>{E(f)}</td>" + "".join(f"<td class='num' style='background:rgba(42,120,214,{min(1, v / max(1, (h - lo + 1))) * 0.6:.2f})'>{v}</td>" for v, (lo, h) in zip(heat[f], blocks)) + "</tr>" for f in flags)
    st = "".join(f"<tr><td>{E(m)}</td><td>" + ("; ".join(f"#{i} {E(n)} ({fmt(v)})" for i, n, v in spikes[m]) or "none") + "</td></tr>" for m in metrics)
    tt = "".join(f"<tr><td>{E(m)}</td><td>" + "; ".join(f"#{i} {E(n)} ({fmt(v)})" for v, i, n in top[m][:6]) + "</td></tr>" for m in metrics)
    hs = ""
    if hard_stats:
        hs = "<h3>What the " + E(hardcol) + " flag changes (medians)</h3><div class='tw'><table><thead><tr><th>" + E(hardcol) + "</th><th class='num'>levels</th>" + "".join(f"<th class='num'>{E(m)}</th>" for m in metrics) + "</tr></thead><tbody>" + "".join(f"<tr><td>{k}</td><td class='num'>{v['n']}</td>" + "".join(f"<td class='num'>{fmt(v[m])}</td>" for m in metrics) + "</tr>" for k, v in hard_stats.items()) + "</tbody></table></div>"

    page = f"""<title>{E(a.title)} Teardown</title>
<style>
:root{{--bg:#f3f4f6;--panel:#fff;--ink:#16181d;--ink2:#4b505a;--muted:#7a8090;--line:#d9dce3;--s1:#2a78d6;--hard:#e34948;--grid:#e6e8ee}}
@media (prefers-color-scheme: dark){{:root:not([data-theme="light"]){{--bg:#15171b;--panel:#1d2026;--ink:#f1f2f5;--ink2:#c4c7cf;--muted:#8b909c;--line:#2e323a;--s1:#3987e5;--hard:#e66767;--grid:#272a31}}}}
:root[data-theme="dark"]{{--bg:#15171b;--panel:#1d2026;--ink:#f1f2f5;--ink2:#c4c7cf;--muted:#8b909c;--line:#2e323a;--s1:#3987e5;--hard:#e66767;--grid:#272a31}}
body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,sans-serif;padding-block:24px 56px;padding-inline:clamp(16px,4vw,48px)}} .wrap{{max-width:1080px;margin:0 auto}}
h1{{font-size:32px;margin:0 0 8px}} h2{{font-size:22px;margin-top:40px;padding-top:14px;border-top:2px solid var(--ink)}} h3{{font-size:16px;margin:22px 0 6px}}
.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:1px;background:var(--line);border:1px solid var(--line);margin-top:18px}}
.stat{{background:var(--panel);padding:14px 16px}} .stat .v{{font-size:26px;font-weight:700;font-variant-numeric:tabular-nums}} .stat .l{{font-size:12.5px;color:var(--muted)}}
table{{border-collapse:collapse;width:100%;font-size:13.5px;font-variant-numeric:tabular-nums}} .tw{{overflow-x:auto;margin-top:10px}}
th{{text-align:left;font-size:11.5px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);padding:6px 8px;border-bottom:1px solid var(--ink)}} td{{padding:6px 8px;border-bottom:1px solid var(--line);vertical-align:top}} .num{{text-align:right}}
.chart{{background:var(--panel);border:1px solid var(--line);padding:12px 14px 6px;margin-top:14px;position:relative}} .chart h3{{margin:0}} .cap{{font-size:12px;color:var(--muted);margin-bottom:4px}} .chart svg{{width:100%;height:auto;display:block}}
.tip{{position:absolute;pointer-events:none;background:var(--ink);color:var(--bg);font:12px monospace;padding:5px 8px;border-radius:4px;white-space:nowrap;display:none}}
</style>
<div class="wrap"><h1>{E(a.title)}: level data</h1><div class="stats">{tiles}</div>
<h2>Progression in play order</h2>{charts}
<h2>Bands (medians; flags = levels in band using it)</h2><div class="tw"><table><thead><tr><th>Levels</th>{bh}</tr></thead><tbody>{bt}</tbody></table></div>
{hs}
<h2>First appearance in play order</h2><div class="tw"><table><thead><tr><th>Field</th><th class="num">Level</th><th>Name</th></tr></thead><tbody>{ft}</tbody></table></div>
<h2>Usage per 50-level block</h2><div class="tw"><table><thead><tr><th>Flag</th>{hh}</tr></thead><tbody>{ht}</tbody></table></div>
<h2>Spikes (> 2× both neighbours)</h2><div class="tw"><table><tbody>{st}</tbody></table></div>
<h2>Largest levels</h2><div class="tw"><table><tbody>{tt}</tbody></table></div></div>
<script id="S" type="application/json">{json.dumps(series, separators=(',', ':'))}</script>
<script>
const S=JSON.parse(document.getElementById('S').textContent),M={json.dumps(metrics)},css=v=>getComputedStyle(document.documentElement).getPropertyValue(v).trim();
function el(t,a={{}},...k){{const e=document.createElementNS('http://www.w3.org/2000/svg',t);for(const q in a)e.setAttribute(q,a[q]);k.forEach(c=>e.append(c));return e}}
M.forEach((m,idx)=>{{const host=document.getElementById('c-'+idx),W=1000,H=280,L=56,R=12,T=12,B=30,N=S.length;const ys=S.map(d=>d[m]??0),ymax=Math.max(1,...ys)*1.05;
const x=i=>L+(i/Math.max(1,N-1))*(W-L-R),y=v=>T+(1-v/ymax)*(H-T-B);const svg=el('svg',{{viewBox:`0 0 ${{W}} ${{H}}`}});
for(let i=0;i<=5;i++){{const v=ymax*i/5;svg.append(el('line',{{x1:L,x2:W-R,y1:y(v),y2:y(v),stroke:css('--grid')}}));svg.append(el('text',{{x:L-6,y:y(v)+4,'text-anchor':'end',fill:css('--muted'),'font-size':11}},Math.round(v).toLocaleString()))}}
const ticks=N<=60?[1,10,20,30,40,50,60].filter(v=>v<=N):[1,...Array.from({{length:Math.floor(N/100)}},(_,i)=>(i+1)*100),N];ticks.forEach(v=>svg.append(el('text',{{x:x(v-1),y:H-10,'text-anchor':'middle',fill:css('--muted'),'font-size':11}},v)));
const w=15,roll=ys.map((_,i)=>{{const a=ys.slice(Math.max(0,i-w),Math.min(N,i+w+1));return a.reduce((p,q)=>p+q,0)/a.length}});
svg.append(el('path',{{d:'M'+ys.map((v,i)=>`${{x(i).toFixed(1)}},${{y(v).toFixed(1)}}`).join('L'),fill:'none',stroke:css('--s1'),'stroke-width':1,'stroke-opacity':.5}}));
svg.append(el('path',{{d:'M'+roll.map((v,i)=>`${{x(i).toFixed(1)}},${{y(v).toFixed(1)}}`).join('L'),fill:'none',stroke:css('--s1'),'stroke-width':2.5}}));
S.forEach((d,i)=>{{if(d.h)svg.append(el('circle',{{cx:x(i),cy:y(d[m]??0),r:3.5,fill:css('--hard'),stroke:css('--panel'),'stroke-width':1.5}}))}});
const cross=el('line',{{y1:T,y2:H-B,stroke:css('--ink'),'stroke-dasharray':'3 3',opacity:0}});svg.append(cross);host.appendChild(svg);const tip=document.createElement('div');tip.className='tip';host.appendChild(tip);
svg.addEventListener('pointermove',e=>{{const r=svg.getBoundingClientRect();let i=Math.round((e.clientX-r.left)/r.width*W-L)/(W-L-R)*(N-1);i=Math.max(0,Math.min(N-1,Math.round(i)));const d=S[i];cross.setAttribute('x1',x(i));cross.setAttribute('x2',x(i));cross.setAttribute('opacity',1);tip.style.display='block';tip.textContent=`#${{d.i}} ${{d.n}} · ${{m}} ${{(d[m]??0).toLocaleString()}}`+(d.h?' · flagged':'');const hr=host.getBoundingClientRect();tip.style.left=Math.min(e.clientX-hr.left+12,hr.width-tip.offsetWidth-8)+'px';tip.style.top=(e.clientY-hr.top-34)+'px'}});
svg.addEventListener('pointerleave',()=>{{cross.setAttribute('opacity',0);tip.style.display='none'}});}});
</script>
"""
    open(a.out, "w", encoding="utf8").write(page)
    print(f"wrote {a.out} and {a.out}.json — levels {N}, decoded {len(dec)}, medians {data['medians']}")


if __name__ == "__main__":
    main()
