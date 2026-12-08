#!/usr/bin/env python3
"""Turn a gameplay recording into measured feedback beats: when something moved, where, for how long, plus a frame strip.

    py -3 feel.py <video.mp4> --out <dir>                       # 3x4 region grid, auto thresholds
    py -3 feel.py <video.mp4> --out <dir> --k 4                  # more sensitive (default 6)
    py -3 feel.py <video.mp4> --out <dir> --at 12.4 --at 31.0    # extra strips around these times (s)
    py -3 feel.py <video.mp4> --out <dir> --latency              # after typing touch_s into beats.csv

Needs ffmpeg + ffprobe: setup.py finds them, or installs them on first use. No numpy/PIL. ~3 s per minute of 800p video.

Casual games animate all the time (idle bobbing, passengers, sea life), so a whole-screen threshold misses the
small, fast feedback that matters (an 80 ms squash on one piece). This script therefore:
  1. splits the frame into a grid (default 3 cols x 4 rows) and measures the mean absolute frame difference
     (mafd) per region in ONE ffmpeg pass, plus the whole frame;
  2. removes each region's own ambient level (rolling median over --ambient s) and flags frames whose excess is
     above k x the region's robust noise (MAD);
  3. merges flagged frames across regions into BEATS (pauses < --min-gap s bridged). A beat = one feedback burst;
  4. records CUTS separately: single frames where the whole screen changes at once (popup appears with no tween,
     scene switch, ad). "No transition" is a feel finding too.
Outputs in <out>/:
  beats.csv    beat, kind (motion|cut), start_s, end_s, dur_ms, frames, regions (r0c1 = top row, middle col),
               peak, touch_s, latency_ms, sheet
  timeline.svg whole-frame motion with beats (orange) and cuts (red) marked
  sheets/      timestamped frame strip per beat (strongest --max-sheets). READ these images: name the interaction,
               what moves, easing (overshoot = back/elastic, slow-in/out), particles, text pops, flash, shake
  index.md     beat table with empty "interaction" and "what happens" columns for you to fill
Durations come from frame timestamps (+-1 frame). Android screenrecord is variable-frame-rate; handled.
With show-touches on (capture.py does it) the finger dot is in the strips: type its first frame time into
touch_s and run --latency to get input->response latency per beat.
"""
import argparse, csv, json, os, re, statistics, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import setup as deps  # finds a tool, or installs it when missing


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf8", errors="replace")
    if r.returncode: sys.exit(f"failed: {' '.join(cmd[:6])} ...\n{r.stderr[-1500:]}")
    return r.stdout


def probe(video):
    j = json.loads(run([deps.need("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,avg_frame_rate,r_frame_rate:format=duration", "-of", "json", video]))
    s = j["streams"][0]
    def rate(x):
        a, b = (x or "0/1").split("/"); return float(a) / float(b) if float(b) else 0.0
    return dict(w=s["width"], h=s["height"], fps=rate(s.get("avg_frame_rate")) or rate(s.get("r_frame_rate")),
                dur=float(j["format"].get("duration", 0)))


def esc(p): return p.replace("\\", "/").replace(":", "\\:")


def parse(path):
    pts, mafd, score = [], [], []
    for blk in open(path, encoding="utf8").read().split("frame:")[1:]:
        t = re.search(r"pts_time:([-\d.]+)", blk)
        if not t: continue
        m = re.search(r"lavfi\.scd\.mafd=([-\d.]+)", blk); s = re.search(r"lavfi\.scd\.score=([-\d.]+)", blk)
        pts.append(float(t.group(1))); mafd.append(float(m.group(1)) if m else 0.0); score.append(float(s.group(1)) if s else 0.0)
    return pts, mafd, score


def motion(video, tmp, cols, rows):
    n = cols * rows; outs = "".join(f"[s{i}]" for i in range(n))
    chains = [f"[s{r * cols + c}]crop=iw/{cols}:ih/{rows}:{c}*iw/{cols}:{r}*ih/{rows},scdet=threshold=100:sc_pass=0,"
              f"metadata=print:file='{esc(os.path.join(tmp, f'r{r}c{c}.txt'))}',nullsink"
              for r in range(rows) for c in range(cols)]
    fc = f"[0:v]split={n + 1}{outs}[w];" + ";".join(chains) + \
         f";[w]scdet=threshold=100:sc_pass=0,metadata=print:file='{esc(os.path.join(tmp, 'whole.txt'))}'[o]"
    run([deps.need("ffmpeg"), "-hide_banner", "-loglevel", "fatal", "-i", video, "-an", "-filter_complex", fc, "-map", "[o]", "-f", "null", "-"])
    pts, whole, score = parse(os.path.join(tmp, "whole.txt"))
    regions = {f"r{r}c{c}": parse(os.path.join(tmp, f"r{r}c{c}.txt"))[1] for r in range(rows) for c in range(cols)}
    for f in list(regions) + ["whole"]: os.remove(os.path.join(tmp, f + ".txt"))
    return pts, whole, score, regions


def rolling_median(xs, pts, win_s):
    out, lo, hi, n = [], 0, 0, len(xs)
    for i, t in enumerate(pts):
        while pts[lo] < t - win_s / 2: lo += 1
        while hi < n and pts[hi] <= t + win_s / 2: hi += 1
        w = sorted(xs[lo:hi]); out.append(w[len(w) // 2])
    return out


def intervals(flags, pts, min_gap):
    iv, cur = [], None
    for f, t in zip(flags, pts):
        if not f: continue
        if cur and t - cur[1] <= min_gap: cur[1] = t; cur[2] += 1
        else:
            if cur: iv.append(cur)
            cur = [t, t, 1]
    if cur: iv.append(cur)
    return iv


def svg_timeline(pts, val, beats, dur, path):
    W, H, pad = 1200, 220, 30
    vmax = max(sorted(val)[int(len(val) * 0.995)] * 1.3, 1e-6)
    X = lambda t: pad + (W - 2 * pad) * (t / dur if dur else 0)
    Y = lambda v: H - pad - (H - 2 * pad) * min(v / vmax, 1)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="sans-serif" font-size="11"><rect width="{W}" height="{H}" fill="#fff"/>']
    for b in beats:
        x0, x1 = X(b["start"]), max(X(b["end"]), X(b["start"]) + 1.5)
        col = "#e63946" if b["kind"] == "cut" else "#f4a261"
        o.append(f'<rect x="{x0:.1f}" y="{pad}" width="{x1 - x0:.1f}" height="{H - 2 * pad}" fill="{col}" opacity=".45"/>')
        o.append(f'<text x="{x0:.1f}" y="{pad - 6}" fill="#555">{b["id"]}</text>')
    step = max(1, len(pts) // 4000)
    o.append('<polyline fill="none" stroke="#264653" stroke-width="1" points="' +
             " ".join(f"{X(t):.1f},{Y(v):.1f}" for t, v in list(zip(pts, val))[::step]) + '"/>')
    for s in range(0, int(dur) + 1, max(1, int(dur // 12) or 1)):
        o.append(f'<text x="{X(s):.1f}" y="{H - 10}" fill="#555" text-anchor="middle">{s}s</text>')
    o.append(f'<text x="{W - pad}" y="{H - 2}" fill="#555" text-anchor="end">whole-frame motion · orange: feedback beats (region-detected) · red: cuts</text></svg>')
    open(path, "w", encoding="utf8").write("\n".join(o))


def sheet(video, t0, t1, fps, cols, width, path):
    n = max(1, round((t1 - t0) * fps)); rows = max(1, -(-n // cols))
    font = "C\\:/Windows/Fonts/arial.ttf" if os.name == "nt" else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    txt = f"drawtext=fontfile='{font}':text='%{{pts\\:hms\\:{t0:.3f}}}':x=4:y=4:fontsize=16:fontcolor=white:box=1:boxcolor=black@0.6"
    base = f"fps={fps},scale={width}:-2"
    cmd = [deps.need("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t0:.3f}", "-t", f"{t1 - t0:.3f}", "-i", video,
           "-an", "-vf", f"{base},{txt},tile={cols}x{rows}:padding=2:color=white", "-frames:v", "1", path]
    if subprocess.run(cmd, capture_output=True).returncode:  # no usable font: keep the strip, drop the stamps
        cmd[cmd.index("-vf") + 1] = f"{base},tile={cols}x{rows}:padding=2:color=white"; subprocess.run(cmd, capture_output=True)


def load_events(path, video_name):
    """capture.py events.csv -> [(t_in_this_video, action, note)]; rows of other segments are skipped"""
    out = []
    for r in csv.DictReader(open(path, encoding="utf8")):
        if r.get("segment") and r["segment"] != video_name: continue
        t = r.get("t_in_segment_approx") or r.get("since_start_s")
        try: out.append((float(t), r.get("action", ""), r.get("note", "")))
        except (TypeError, ValueError): pass
    return out


def detect(a, info, csv_path):
    cols, rows_ = (int(x) for x in a.grid.lower().split("x"))
    pts, whole, score, regions = motion(a.video, a.out, cols, rows_)
    if len(pts) < 10: sys.exit("too few frames decoded")
    dur = info["dur"] or pts[-1]
    dts = sorted(b - x for x, b in zip(pts, pts[1:]) if b > x); dt = dts[len(dts) // 2] if dts else 0.0
    cut_flags = [s >= a.cut and t > pts[0] + 0.1 for s, t in zip(score, pts)]  # first frame is not a cut
    tile_iv = {}
    for name, xs in regions.items():
        base = rolling_median(xs, pts, a.ambient)
        exc = [max(0.0, x - b) for x, b in zip(xs, base)]
        mad = statistics.median(exc) or 1e-3
        thr = max(a.floor, a.k * 1.4826 * mad)
        flags = [e >= thr and not c for e, c in zip(exc, cut_flags)]
        tile_iv[name] = [(s, e, n, max(exc[i] for i in range(len(pts)) if s <= pts[i] <= e))
                         for s, e, n in intervals(flags, pts, a.min_gap) if n >= a.min_frames]
    events = sorted((s, e, n, pk, name) for name, iv in tile_iv.items() for s, e, n, pk in iv)
    beats = []
    for s, e, n, pk, name in events:
        if beats and beats[-1]["kind"] == "motion" and s <= beats[-1]["end"] + a.min_gap:
            b = beats[-1]; b["end"] = max(b["end"], e); b["frames"] = max(b["frames"], n); b["peak"] = max(b["peak"], pk); b["regions"].add(name)
        else:
            beats.append(dict(kind="motion", start=s, end=e, frames=n, peak=pk, regions={name}))
    for i, c in enumerate(cut_flags):
        if c: beats.append(dict(kind="cut", start=pts[i], end=pts[i], frames=1, peak=score[i], regions={"all"}))
    beats.sort(key=lambda b: b["start"])
    for i, b in enumerate(beats, 1):
        b["id"] = i; b["end"] += dt  # a diff frame at t compares with t-dt, so motion spans one more interval
        b["energy"] = b["peak"] * (b["end"] - b["start"]) * len(b["regions"])
    # with --events the strips follow the taps; ranking by energy only picks ambient motion in busy genres
    ranked = set() if a.events else {b["id"] for b in sorted(beats, key=lambda b: -b["energy"])[: a.max_sheets]}
    jobs = []
    with open(csv_path, "w", newline="", encoding="utf8") as f:
        w = csv.writer(f); w.writerow(["beat", "kind", "start_s", "end_s", "dur_ms", "frames", "regions", "peak", "touch_s", "latency_ms", "sheet"])
        for b in beats:
            b["sheet"] = f"sheets/beat_{b['id']:03d}.png" if b["id"] in ranked else ""
            if b["sheet"]: jobs.append((b["start"] - 0.15, b["end"] + 0.25, os.path.join(a.out, b["sheet"])))
            w.writerow([b["id"], b["kind"], f"{b['start']:.3f}", f"{b['end']:.3f}", round((b["end"] - b["start"]) * 1000),
                        b["frames"], " ".join(sorted(b["regions"])), f"{b['peak']:.2f}", "", "", b["sheet"]])
    svg_timeline(pts, whole, beats, dur, os.path.join(a.out, "timeline.svg"))
    with open(os.path.join(a.out, "index.md"), "w", encoding="utf8") as f:
        f.write(f"# Beats in {os.path.basename(a.video)}\n\n{info['w']}x{info['h']}, {info['fps']:.1f} fps nominal, {dur:.1f} s, "
                f"{len(pts)} frames, grid {a.grid} (r0 = top row), k={a.k}, {sum(b['kind'] == 'motion' for b in beats)} motion beats, "
                f"{sum(b['kind'] == 'cut' for b in beats)} cuts\n\n"
                "| # | kind | start s | dur ms | regions | strip | interaction | what happens (motion, ease, particles, text, flash, shake) |\n"
                "|---|---|---|---|---|---|---|---|\n")
        for b in beats:
            f.write(f"| {b['id']} | {b['kind']} | {b['start']:.2f} | {round((b['end'] - b['start']) * 1000)} | {' '.join(sorted(b['regions']))} | "
                    f"{('[strip](' + b['sheet'] + ')') if b['sheet'] else ''} |  |  |\n")
    mot = [round((b["end"] - b["start"]) * 1000) for b in beats if b["kind"] == "motion"]
    print(f"{os.path.basename(a.video)}: {dur:.1f}s {info['w']}x{info['h']} | {len(mot)} motion beats (median {statistics.median(mot) if mot else 0} ms), "
          f"{sum(b['kind'] == 'cut' for b in beats)} cuts")
    return beats, jobs


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video"); ap.add_argument("--out", required=True)
    ap.add_argument("--events", help="capture.py rec/<label>/events.csv: one strip per logged tap + the response beat it caused")
    ap.add_argument("--grid", default="3x4", help="cols x rows of screen regions")
    ap.add_argument("--k", type=float, default=6.0, help="excess over ambient, in robust-noise units, that counts as feedback")
    ap.add_argument("--floor", type=float, default=0.4, help="minimum excess mafd per region")
    ap.add_argument("--ambient", type=float, default=1.0, help="rolling window (s) that defines a region's ambient motion")
    ap.add_argument("--cut", type=float, default=12.0, help="whole-frame scdet score that marks an instant cut")
    ap.add_argument("--min-gap", type=float, default=0.12); ap.add_argument("--min-frames", type=int, default=2)
    ap.add_argument("--sheet-fps", type=float, default=20); ap.add_argument("--cols", type=int, default=8)
    ap.add_argument("--tile-width", type=int, default=180); ap.add_argument("--max-sheets", type=int, default=60)
    ap.add_argument("--at", type=float, action="append", help="extra strip around this time (s), 1.5 s window")
    ap.add_argument("--window", type=float, default=1.2, help="--events: seconds after a logged tap in which the response beat must start")
    ap.add_argument("--redo", action="store_true", help="re-detect beats even if beats.csv exists (--at/--events otherwise reuse it)")
    ap.add_argument("--latency", action="store_true", help="recompute latency_ms from touch_s typed into beats.csv")
    a = ap.parse_args()
    os.makedirs(os.path.join(a.out, "sheets"), exist_ok=True)
    csv_path = os.path.join(a.out, "beats.csv")

    if a.latency:
        rows = list(csv.DictReader(open(csv_path, encoding="utf8")))
        for r in rows:
            if r.get("touch_s"): r["latency_ms"] = round((float(r["start_s"]) - float(r["touch_s"])) * 1000)
        with open(csv_path, "w", newline="", encoding="utf8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
        lat = [int(r["latency_ms"]) for r in rows if str(r.get("latency_ms", "")).lstrip("-").isdigit()]
        print(f"latency on {len(lat)} beats: median {statistics.median(lat) if lat else '-'} ms, max {max(lat) if lat else '-'} ms")
        return

    info = probe(a.video); dur = info["dur"]
    if (a.at or a.events) and os.path.isfile(csv_path) and not a.redo:
        beats = [dict(id=int(r["beat"]), kind=r["kind"], start=float(r["start_s"]), end=float(r["end_s"]))
                 for r in csv.DictReader(open(csv_path, encoding="utf8"))]
        jobs = []; print(f"reusing {len(beats)} beats from beats.csv (only new strips are made; --redo re-detects)")
    else:
        beats, jobs = detect(a, info, csv_path)
    for t in a.at or []:
        jobs.append((t - 0.25, t + 1.25, os.path.join(a.out, "sheets", f"at_{t:07.2f}s.png")))

    ev_rows = []
    if a.events:
        evs = load_events(a.events, os.path.basename(a.video))
        if not evs: print(f"no rows in {a.events} for {os.path.basename(a.video)} (segment column must match the file name)")
        for k, (t, action, note) in enumerate(evs, 1):
            resp = [b for b in beats if t - 0.1 <= b["start"] <= t + a.window]
            first = resp[0] if resp else None
            cut = next((b for b in resp if b["kind"] == "cut"), None)
            strip = f"sheets/ev_{k:03d}_{t:07.2f}s.png"
            jobs.append((t - 0.2, t + a.window + 0.6, os.path.join(a.out, strip)))
            ev_rows.append(dict(event=k, t_s=f"{t:.2f}", action=action, note=note,
                                beat=first["id"] if first else "", beat_kind=first["kind"] if first else "",
                                offset_ms=round((first["start"] - t) * 1000) if first else "",
                                beat_ms=round((first["end"] - first["start"]) * 1000) if first else "",
                                cut_offset_ms=round((cut["start"] - t) * 1000) if cut else "",
                                beats_in_window=len(resp), strip=strip))
    for t0, t1, p in jobs:
        sheet(a.video, max(0.0, t0), min(dur, t1), a.sheet_fps, a.cols, a.tile_width, p)

    if ev_rows:
        with open(os.path.join(a.out, "events_feel.csv"), "w", newline="", encoding="utf8") as f:
            w = csv.DictWriter(f, fieldnames=list(ev_rows[0])); w.writeheader(); w.writerows(ev_rows)
        with open(os.path.join(a.out, "events.md"), "w", encoding="utf8") as f:
            f.write(f"# Logged taps in {os.path.basename(a.video)}\n\nOne strip per tap ({a.sheet_fps:g} fps, from 0.2 s before the logged "
                    f"time). Logged times lead the screen by ~0.3-0.5 s (adb + encoder), so offset_ms compares taps with each "
                    f"other; it is not input latency. Fill the last two columns from the strips.\n\n"
                    "| # | t s | action | note | first beat | offset ms | beat ms | cut at ms | strip | interaction | what happens (motion, ease, particles, text, flash, shake) |\n"
                    "|---|---|---|---|---|---|---|---|---|---|---|\n")
            for r in ev_rows:
                f.write(f"| {r['event']} | {r['t_s']} | {r['action']} | {r['note']} | {r['beat']} {r['beat_kind']} | {r['offset_ms']} | "
                        f"{r['beat_ms']} | {r['cut_offset_ms']} | [strip]({r['strip']}) |  |  |\n")
        print(f"{len(ev_rows)} logged taps -> events.md, events_feel.csv ({sum(1 for r in ev_rows if r['beat'] != '')} with a response beat)")
    print(f"strips: {len(jobs)} -> {a.out}")


if __name__ == "__main__":
    main()
