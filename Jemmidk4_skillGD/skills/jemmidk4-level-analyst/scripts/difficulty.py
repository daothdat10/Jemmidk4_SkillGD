#!/usr/bin/env python3
"""Measure the difficulty curve and the element introduction schedule from a per-level CSV in play order.

    py -3 difficulty.py --csv levels_summary.csv --order order \
        --levers "colours:+,blockers:+,slack:-,board:+" --flag difficulty \
        --elements locked,mystery,ice,crate,tunnel,bridge --out <dir>/difficulty

--levers   numeric columns that plausibly make a level harder (+) or easier (-), e.g. moves/ammo/slot slack is "-".
--flag     the game's own difficulty tier column if it has one (0 normal, 1 hard, 2 super hard ...). Optional but
           it is the ground truth: the script reports how well each lever and the composite index track it.
--elements count/0-1 columns, one per level element (blocker, booster availability, special piece).

Writes <out>.csv (order, index 0-100, rolling median, flag, new elements), <out>.json (every number below),
<out>.svg (static curve) and <out>.html (zoomable: index by tier + one panel per lever, first appearances
marked, made with levelchart.py; --tier-names "0=normal,1=HARD,2=SUPER HARD", --link "levels.html#L{x}").
Prints a summary. The index is the mean signed percentile rank of the levers, so it is
comparable across games only in shape, not in absolute value.

Reports
  * lever_vs_flag: median of each lever per flag tier + Spearman rho -> "what actually makes a hard level hard"
  * index_vs_flag: does the composite index separate the tiers (if not, a lever is missing - say so)
  * bands: median index and flag share per band (1-10, 11-20, 21-30, 31-50, then 50-wide), plus the median of
    every lever per band over all levels and over normal (non-hard) levels only -> "where the curve stops growing"
  * rhythm: gaps between hard levels (median, most common), best period p with share of hard levels on one
    residue (e.g. "every 5th level, 82%"), and the level where the rhythm starts
  * relief: index of the level after a hard level minus the local median (negative = a breather follows spikes)
  * intro: per element -> first level, index there vs local median (negative = taught on an easy level),
    levels until it reappears, first level it is combined with another element, share of levels using it per band
"""
import argparse, csv, json, os, statistics, sys
from collections import Counter


def num(v):
    try: return float(v)
    except (TypeError, ValueError): return None


def pct_ranks(xs):
    idx = sorted(range(len(xs)), key=lambda i: xs[i]); r = [0.0] * len(xs); i = 0
    while i < len(idx):
        j = i
        while j + 1 < len(idx) and xs[idx[j + 1]] == xs[idx[i]]: j += 1
        for k in range(i, j + 1): r[idx[k]] = ((i + j) / 2) / max(1, len(xs) - 1)
        i = j + 1
    return r


def spearman(a, b):
    pairs = [(x, y) for x, y in zip(a, b) if x is not None and y is not None]
    if len(pairs) < 5: return None
    ra, rb = pct_ranks([p[0] for p in pairs]), pct_ranks([p[1] for p in pairs])
    ma, mb = statistics.mean(ra), statistics.mean(rb)
    cov = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    va, vb = sum((x - ma) ** 2 for x in ra), sum((y - mb) ** 2 for y in rb)
    return round(cov / (va * vb) ** 0.5, 3) if va and vb else None


def band_of(o):
    for lo, hi in ((1, 10), (11, 20), (21, 30), (31, 50)):
        if lo <= o <= hi: return f"{lo}-{hi}"
    lo = 51 + ((o - 51) // 50) * 50
    return f"{lo}-{lo + 49}"


def tk(t):  # tier key: 0, 1, 2 (never '1.0')
    return str(int(t)) if float(t).is_integer() else str(t)


def med(xs):
    xs = [x for x in xs if x is not None]
    return round(statistics.median(xs), 2) if xs else None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", required=True); ap.add_argument("--order", required=True)
    ap.add_argument("--levers", required=True); ap.add_argument("--flag"); ap.add_argument("--elements", default="")
    ap.add_argument("--window", type=int, default=11, help="rolling window for the local median (odd)")
    ap.add_argument("--tier-names", help='names for the flag values in the zoomable chart, e.g. "0=normal,1=HARD,2=SUPER HARD"')
    ap.add_argument("--link", help='zoomable chart: clicking a level opens this, e.g. "levels.html#L{x}"')
    ap.add_argument("--title", default="Difficulty curve")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rows = [r for r in csv.DictReader(open(a.csv, encoding="utf-8-sig")) if num(r.get(a.order)) is not None]
    rows.sort(key=lambda r: num(r[a.order])); N = len(rows)
    if N < 10: raise SystemExit(f"only {N} rows; need the full per-level table in play order")
    order = [int(num(r[a.order])) for r in rows]
    levers = []
    for spec in a.levers.split(","):
        name, _, sign = spec.strip().partition(":"); levers.append((name, -1 if sign.strip() == "-" else 1))
    missing = [n for n, _ in levers if n not in rows[0]]
    if missing: raise SystemExit(f"lever columns not in CSV: {missing}")
    elements = [e.strip() for e in a.elements.split(",") if e.strip()]
    flag = [num(r.get(a.flag)) or 0.0 for r in rows] if a.flag else None

    # composite index: mean signed percentile rank of the levers, 0-100
    ranks = {}
    for name, sign in levers:
        col = [num(r.get(name)) or 0 for r in rows]
        pr = pct_ranks(col); ranks[name] = pr if sign > 0 else [1 - x for x in pr]
    index = [round(100 * statistics.mean(ranks[n][i] for n, _ in levers), 1) for i in range(N)]
    h = a.window // 2
    local = [statistics.median(index[max(0, i - h): i + h + 1]) for i in range(N)]

    res = dict(levels=N, levers=[f"{n}:{'+' if s > 0 else '-'}" for n, s in levers], window=a.window)
    if flag is not None:
        tiers = sorted(set(flag))
        res["flag_share"] = {tk(t): round(sum(1 for f in flag if f == t) / N, 3) for t in tiers}
        res["lever_vs_flag"] = {n: dict(rho=spearman([num(r.get(n)) for r in rows], flag),
                                        median_by_tier={tk(t): med([num(r.get(n)) for r, f in zip(rows, flag) if f == t]) for t in tiers})
                                for n, _ in levers}
        res["index_vs_flag"] = dict(rho=spearman(index, flag), median_by_tier={tk(t): med([x for x, f in zip(index, flag) if f == t]) for t in tiers})
        hard = [i for i in range(N) if flag[i] > 0]
    else:
        hard = [i for i in range(N) if index[i] >= local[i] + 15]
        res["hard_rule"] = "no flag column: hard = index at least 15 points above the local median"

    bands = {}
    for i, o in enumerate(order):
        b = bands.setdefault(band_of(o), dict(idx=[], hard=0, n=0, rows=[])); b["idx"].append(index[i]); b["n"] += 1
        b["hard"] += i in hard; b["rows"].append((rows[i], i in hard))
    res["bands"] = {k: dict(levels=v["n"], median_index=med(v["idx"]), hard_share=round(v["hard"] / v["n"], 2),
                            lever_medians={n: med([num(r.get(n)) for r, _ in v["rows"]]) for n, _ in levers},
                            lever_medians_normal={n: med([num(r.get(n)) for r, h in v["rows"] if not h]) for n, _ in levers})
                    for k, v in bands.items()}

    gaps = [order[j] - order[i] for i, j in zip(hard, hard[1:])]
    rhythm = dict(hard_levels=len(hard), first_hard=order[hard[0]] if hard else None,
                  gap_median=med(gaps), gap_most_common=Counter(gaps).most_common(3))
    best = None
    for p in range(3, 16):
        if len(hard) < 4: break
        c = Counter(order[i] % p for i in hard); r, n = c.most_common(1)[0]
        on = [o for o in order if o % p == r]; hit = sum(1 for o in on if order.index(o) in set(hard)) / max(1, len(on))
        score = n / len(hard) * hit
        if not best or score > best["score"]: best = dict(period=p, residue=r, share_of_hard=round(n / len(hard), 2), hit_rate=round(hit, 2), score=round(score, 3))
    rhythm["best_period"] = best
    res["rhythm"] = rhythm
    rel = [index[i + 1] - local[i + 1] for i in hard if i + 1 < N and (i + 1) not in hard]
    res["relief"] = dict(after_hard_median_delta=med(rel), n=len(rel),
                         hard_median_delta=med([index[i] - local[i] for i in hard]))

    intro, seen_first = {}, {}
    for e in elements:
        col = [num(r.get(e)) or 0 for r in rows]
        uses = [i for i in range(N) if col[i] > 0]
        if not uses: intro[e] = dict(first=None); continue
        f = uses[0]; seen_first[e] = f
        combo = next((i for i in uses if any((num(rows[i].get(o)) or 0) > 0 for o in elements if o != e)), None)
        per_band = {}
        for i in range(N):
            b = per_band.setdefault(band_of(order[i]), [0, 0]); b[1] += 1; b[0] += col[i] > 0
        intro[e] = dict(first=order[f], index_at_first=index[f], local_median=round(local[f], 1),
                        intro_delta=round(index[f] - local[f], 1), hard_at_first=bool(f in hard),
                        reappears_after=(order[uses[1]] - order[f]) if len(uses) > 1 else None,
                        uses_in_first_20_after=sum(1 for i in uses if order[f] <= order[i] < order[f] + 20),
                        first_combined=order[combo] if combo is not None else None,
                        share_by_band={k: round(v[0] / v[1], 2) for k, v in per_band.items()}, total_levels=len(uses))
    res["intro"] = intro
    res["intro_sequence"] = [[e, order[i]] for e, i in sorted(seen_first.items(), key=lambda kv: kv[1])]

    newat = {}
    for e, i in seen_first.items(): newat.setdefault(i, []).append(e)
    with open(a.out + ".csv", "w", newline="", encoding="utf8") as fh:
        w = csv.writer(fh); w.writerow(["order", "index", "local_median", "flag", "hard", "new_elements"])
        for i in range(N):
            w.writerow([order[i], index[i], round(local[i], 1), flag[i] if flag else "", int(i in hard), "|".join(newat.get(i, []))])
    json.dump(res, open(a.out + ".json", "w", encoding="utf8"), indent=1)

    W, H, pad = 1200, 300, 40
    X = lambda o: pad + (W - 2 * pad) * (o - order[0]) / max(1, order[-1] - order[0]); Y = lambda v: H - pad - (H - 2 * pad) * v / 100
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="sans-serif" font-size="11"><rect width="{W}" height="{H}" fill="#fff"/>']
    s.append('<polyline fill="none" stroke="#cbd5e1" stroke-width="1" points="' + " ".join(f"{X(o):.1f},{Y(v):.1f}" for o, v in zip(order, index)) + '"/>')
    s.append('<polyline fill="none" stroke="#1d4ed8" stroke-width="2" points="' + " ".join(f"{X(o):.1f},{Y(v):.1f}" for o, v in zip(order, local)) + '"/>')
    s += [f'<circle cx="{X(order[i]):.1f}" cy="{Y(index[i]):.1f}" r="2.5" fill="#dc2626"/>' for i in hard]
    for k, (i, es) in enumerate(sorted(newat.items())):
        y = pad + 4 + 12 * (k % 6)  # stagger: introductions often land a few levels apart
        s.append(f'<line x1="{X(order[i]):.1f}" x2="{X(order[i]):.1f}" y1="{pad}" y2="{H - pad}" stroke="#16a34a" stroke-dasharray="3 3"/>'
                 f'<text x="{X(order[i]) + 3:.1f}" y="{y}" fill="#16a34a">{"+".join(es)} L{order[i]}</text>')
    for v in (0, 50, 100): s.append(f'<text x="{pad - 6}" y="{Y(v) + 4:.1f}" text-anchor="end" fill="#555">{v}</text>')
    step = max(1, (order[-1] - order[0]) // 10)
    for o in range(order[0], order[-1] + 1, step): s.append(f'<text x="{X(o):.1f}" y="{H - 14}" text-anchor="middle" fill="#555">L{o}</text>')
    s.append(f'<text x="{W - pad}" y="{H - 2}" text-anchor="end" fill="#555">grey: index per level · blue: rolling median ({a.window}) · red: hard · green: first appearance</text></svg>')
    open(a.out + ".svg", "w", encoding="utf8").write("\n".join(s))
    write_zoomable(a, order, index, local, flag, hard, levers, rows, newat)

    print(f"{N} levels | hard {len(hard)} ({len(hard) / N:.0%}) first at L{rhythm['first_hard']} | gap median {rhythm['gap_median']} most common {rhythm['gap_most_common']}")
    if best: print(f"best period: every {best['period']} (residue {best['residue']}) covers {best['share_of_hard']:.0%} of hard levels, hit rate {best['hit_rate']:.0%}")
    print(f"relief after hard: {res['relief']['after_hard_median_delta']} vs local median (hard levels themselves {res['relief']['hard_median_delta']})")
    if flag is not None:
        print("index vs flag rho", res["index_vs_flag"]["rho"], res["index_vs_flag"]["median_by_tier"])
        for n, v in res["lever_vs_flag"].items(): print(f"  lever {n}: rho {v['rho']} medians {v['median_by_tier']}")
    names = [n for n, _ in levers]
    print("lever medians per band, normal (non-hard) levels only:")
    print(f"{'band':<9} {'index':>6} {'hard':>5} | " + " ".join(f"{n[:10]:>10}" for n in names))
    for k, v in res["bands"].items():
        print(f"{k:<9} {v['median_index'] or 0:>6} {v['hard_share']:>5.0%} | " + " ".join(f"{(v['lever_medians_normal'][n] if v['lever_medians_normal'][n] is not None else '-'):>10}" for n in names))
    for e, o in res["intro_sequence"]:
        d = intro[e]; print(f"  {e}: first L{o} (delta {d['intro_delta']:+}, hard={d['hard_at_first']}), back after {d['reappears_after']}, combined at L{d['first_combined']}")


def write_zoomable(a, order, index, local, flag, hard, levers, rows, newat):
    """<out>.html: the curve as a zoomable levelchart, one synced panel per lever (each in its own unit)."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import levelchart as lc
    N, hs = len(order), set(hard)
    tiers = [tk(f) for f in flag] if flag is not None else ["1" if i in hs else "0" for i in range(N)]
    if a.tier_names:
        names = {k.strip(): v.strip() for k, _, v in (p.partition("=") for p in a.tier_names.split(",") if p.strip())}
    else:
        names = {"0": "normal", "1": "hard", "2": "super hard"} if flag is not None else {"0": "normal", "1": "hard (index)"}
    present = list(dict.fromkeys(sorted(set(tiers), key=lambda t: float(t))))
    names = {k: names.get(k, f"tier {k}") for k in present}
    data = {"order": order, "tier": tiers, "index": index, "local": [round(x, 1) for x in local]}
    panels = [{"type": "bar", "y": "index", "label": "difficulty index", "max": 100, "height": 220,
               "lines": [{"y": "local", "name": f"rolling median ({a.window})"}]}]
    for n, sgn in levers[:8]:
        data[n] = [num(r.get(n)) for r in rows]
        panels.append({"type": "bar", "y": n, "label": n + (" (more = easier)" if sgn < 0 else ""), "height": 110})
    spec = {"x": "order", "title": a.title, "data": data, "category": {"field": "tier", "names": names},
            "panels": panels, "markers": [{"at": order[i], "label": "+" + "+".join(es)} for i, es in sorted(newat.items())],
            "presets": [[order[0], order[min(k, N) - 1]] for k in (30, 100) if N > k + 10]}
    if a.link: spec["link"] = a.link
    lc.reset()
    open(a.out + ".html", "w", encoding="utf8").write(lc.page(a.title, lc.embed(spec)))
    print(f"zoomable chart ({len(panels)} panels) -> {a.out}.html")


if __name__ == "__main__":
    main()
