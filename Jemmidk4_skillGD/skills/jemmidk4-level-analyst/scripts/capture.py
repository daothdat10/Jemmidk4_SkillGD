#!/usr/bin/env python3
"""Record real play on an Android device/emulator for game-feel, feature and economy evidence (adb only, no root).

    py -3 capture.py --out <export> info                     # device, screenshot size, game version, VIBRATE permission
    py -3 capture.py --out <export> start --label level_007  # show-touches ON + screen recording (auto-segments every 175 s)
    py -3 capture.py --out <export> tap 540 1650 --note "booster hammer"   # inject a tap and log it with device time
    py -3 capture.py --out <export> swipe 300 1200 800 1200 --ms 250
    py -3 capture.py --out <export> key BACK                 # many games ignore it: close popups with their own X
    py -3 capture.py --out <export> shot shop_coins --note "3 coin packs"  # PNG for the report + small JPEG to read
    py -3 capture.py --out <export> stop                     # stop, pull mp4s to <export>/rec/<label>/, show-touches back
    py -3 capture.py --out <export> restore                  # put show-touches back after a crash (value found at first start)
    common: --serial emulator-5554 --package com.example.game. start: --mbps 4 (default; ~30 MB per minute at 900x1600).

--out is the export root for everything (shots/, rec/, device_info.json, device_restore.json): use the same one all
session. Tap/swipe coordinates are SCREENSHOT pixels (info prints the screenshot size; `wm size` may be landscape).
`shot` prints the JPEG preview path (<export>/shots/preview/<label>.jpg, 360 px wide, ~30 KB): read that one, not the
PNG, so a long session does not use up the image budget; the note goes to shots/shots.csv so the evidence survives.

While recording, the user (or you, via tap/swipe/key) plays. For REAL touches (the user clicking in the emulator or
touching the phone) Android draws a dot under the finger, so feel.py strips show the exact frame the tap landed:
latency = first response frame - first dot frame. Injected `input tap` events draw NO dot; they are logged in
<dir>/rec/<label>/events.csv with their time inside the segment (+-0.3 s), good for finding the beat and timing
the response, not for latency.
Screen recordings have no audio: SFX evidence comes from vocab.py's audio inventory and the code that plays it.
"""
import argparse, csv, json, os, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import setup as deps  # finds a tool, or installs it when missing

DEV_DIR = "/sdcard/gltd"
LOOP = """#!/system/bin/sh
i=0
while [ -f %(d)s/run ]; do
  date +%%s.%%N > %(d)s/seg_$(printf %%03d $i).start
  screenrecord --bit-rate %(br)d %(d)s/seg_$(printf %%03d $i).mp4 --time-limit 175
  i=$((i+1))
done
"""


def find_adb():
    return deps.need("adb")


class Dev:
    def __init__(self, serial):
        self.adb = find_adb(); self.serial = serial

    def run(self, *args, binary=False, timeout=60):
        cmd = [self.adb] + (["-s", self.serial] if self.serial else []) + list(args)
        r = subprocess.run(cmd, capture_output=True, timeout=timeout)
        return r.stdout if binary else r.stdout.decode("utf8", "replace")

    def sh(self, cmd, **kw): return self.run("shell", cmd, **kw)

    def now(self):
        try: return float(self.sh("date +%s.%N").strip())
        except ValueError: return time.time()


def state_path(out): return os.path.join(out, "capture_state.json")


def png_size(b):  # IHDR: width/height big-endian at bytes 16..24
    return (int.from_bytes(b[16:20], "big"), int.from_bytes(b[20:24], "big")) if b[:8] == b"\x89PNG\r\n\x1a\n" else None


def remember_device(d, out):
    """first time only: the device settings we will change, so stop/restore can put them back exactly"""
    p = os.path.join(out, "device_restore.json")
    if os.path.isfile(p): return json.load(open(p))
    st = dict(show_touches=d.sh("settings get system show_touches").strip() or "0", read_at=time.strftime("%Y-%m-%d %H:%M:%S"))
    json.dump(st, open(p, "w"), indent=1); print(f"device settings before capture: show_touches={st['show_touches']} (saved to {p})")
    return st


def load_state(out):
    p = state_path(out)
    return json.load(open(p)) if os.path.isfile(p) else {}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True); ap.add_argument("--serial"); ap.add_argument("--package")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("info")
    s = sub.add_parser("start"); s.add_argument("--label", default=time.strftime("rec_%H%M%S"))
    s.add_argument("--mbps", type=int, default=4, help="screenrecord bit rate; 4 = ~30 MB/min at 900x1600, plenty for feel.py")
    t = sub.add_parser("tap"); t.add_argument("x", type=int); t.add_argument("y", type=int); t.add_argument("--note", default="")
    w = sub.add_parser("swipe"); [w.add_argument(k, type=int) for k in ("x1", "y1", "x2", "y2")]; w.add_argument("--ms", type=int, default=250); w.add_argument("--note", default="")
    k = sub.add_parser("key"); k.add_argument("name", help="BACK, HOME, ... (KEYCODE_ suffix)"); k.add_argument("--note", default="")
    sh_ = sub.add_parser("shot"); sh_.add_argument("label"); sh_.add_argument("--note", default="", help="what the screen shows (logged)")
    sh_.add_argument("--preview-width", type=int, default=360)
    sub.add_parser("stop"); sub.add_parser("restore")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    d = Dev(a.serial); st = load_state(a.out)

    if a.cmd == "info":
        size = d.sh("wm size").strip(); dens = d.sh("wm density").strip()
        top = d.sh("dumpsys activity activities | grep -m1 -E 'mResumedActivity|topResumedActivity'").strip()
        shot_wh = png_size(d.run("exec-out", "screencap -p", binary=True))
        info = dict(serial=a.serial, wm_size=size, screenshot_size=f"{shot_wh[0]}x{shot_wh[1]}" if shot_wh else None,
                    tap_coordinates="screenshot pixels", density=dens, top_activity=top,
                    show_touches_now=d.sh("settings get system show_touches").strip())
        if a.package:
            pk = d.sh(f"dumpsys package {a.package}")
            info["version"] = next((l.split("=", 1)[1] for l in pk.splitlines() if "versionName=" in l), None)
            info["vibrate_permission"] = "android.permission.VIBRATE" in pk
            info["billing_permission"] = "com.android.vending.BILLING" in pk
            info["first_install"] = next((l.split("=", 1)[1] for l in pk.splitlines() if "firstInstallTime=" in l), None)
        json.dump(info, open(os.path.join(a.out, "device_info.json"), "w"), indent=1); print(json.dumps(info, indent=1))

    elif a.cmd == "start":
        if st.get("recording"): sys.exit(f"already recording '{st['label']}'; run stop first")
        prev = remember_device(d, a.out)["show_touches"]
        d.sh("settings put system show_touches 1")
        d.sh(f"rm -rf {DEV_DIR}; mkdir -p {DEV_DIR}; touch {DEV_DIR}/run")
        loop = os.path.join(a.out, "_loop.sh")
        open(loop, "w", newline="\n").write(LOOP % dict(d=DEV_DIR, br=a.mbps * 1_000_000))
        d.run("push", loop, f"{DEV_DIR}/loop.sh")
        t0 = d.now()
        # detached: the adb client must not wait for the loop
        subprocess.Popen([d.adb] + (["-s", a.serial] if a.serial else []) + ["shell", f"nohup sh {DEV_DIR}/loop.sh >/dev/null 2>&1 &"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(1.5)
        running = "screenrecord" in d.sh("ps -A 2>/dev/null || ps")
        st = dict(recording=True, label=a.label, t0=t0, prev_show_touches=prev, serial=a.serial)
        json.dump(st, open(state_path(a.out), "w"), indent=1)
        print(f"recording '{a.label}' (screenrecord running: {running}); play now, then: capture.py --out {a.out} stop")
        if not running: print("WARNING: screenrecord did not start - this device may block it; fall back to shot + manual notes")

    elif a.cmd in ("tap", "swipe", "key"):
        t = d.now()
        if a.cmd == "tap": d.sh(f"input tap {a.x} {a.y}"); what = f"tap {a.x},{a.y}"
        elif a.cmd == "key": d.sh(f"input keyevent KEYCODE_{a.name.upper()}"); what = f"key {a.name.upper()}"
        else: d.sh(f"input swipe {a.x1} {a.y1} {a.x2} {a.y2} {a.ms}"); what = f"swipe {a.x1},{a.y1}->{a.x2},{a.y2} {a.ms}ms"
        if st.get("recording"):
            p = os.path.join(a.out, "rec", st["label"]); os.makedirs(p, exist_ok=True)
            new = not os.path.isfile(os.path.join(p, "events.csv"))
            with open(os.path.join(p, "events.csv"), "a", newline="") as f:
                wr = csv.writer(f)
                if new: wr.writerow(["device_epoch", "since_start_s", "action", "note"])
                wr.writerow([f"{t:.3f}", f"{t - st['t0']:.2f}", what, a.note])
        print(what, a.note)

    elif a.cmd == "shot":
        p = os.path.join(a.out, "shots"); os.makedirs(p, exist_ok=True)
        png = d.run("exec-out", "screencap -p", binary=True)
        fp = os.path.join(p, f"{a.label}.png"); open(fp, "wb").write(png)
        pv = os.path.join(p, "preview", f"{a.label}.jpg"); os.makedirs(os.path.dirname(pv), exist_ok=True)
        ff = deps.tool("ffmpeg")
        r = subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-f", "png_pipe", "-i", "-",
                            "-vf", f"scale={a.preview_width}:-2", "-q:v", "5", pv], input=png, capture_output=True) if ff else None
        log = os.path.join(p, "shots.csv"); new = not os.path.isfile(log)
        with open(log, "a", newline="", encoding="utf8") as f:
            w = csv.writer(f)
            if new: w.writerow(["time", "label", "png", "size", "note"])
            w.writerow([time.strftime("%H:%M:%S"), a.label, f"{a.label}.png", "x".join(map(str, png_size(png) or ())), a.note])
        print(f"read: {pv}" if r is not None and not r.returncode else f"(no ffmpeg preview) read: {fp}")
        print(f"report: {fp} {len(png) // 1024} KB")

    elif a.cmd == "stop":
        if not st.get("recording"): sys.exit("not recording")
        d.sh(f"rm -f {DEV_DIR}/run"); d.sh("pkill -INT screenrecord || killall -INT screenrecord")
        time.sleep(2.5)  # let the muxer write the moov atom
        p = os.path.join(a.out, "rec", st["label"]); os.makedirs(p, exist_ok=True)
        files = [f.strip() for f in d.sh(f"ls {DEV_DIR}").split() if f.strip().endswith(".mp4")]
        segs = []
        for f in sorted(files):
            mt = d.sh(f"stat -c %Y {DEV_DIR}/{f}").strip()
            d.run("pull", f"{DEV_DIR}/{f}", os.path.join(p, f), timeout=600)
            segs.append(dict(file=f, mtime_epoch=float(mt) if mt.replace(".", "").isdigit() else None))
        for sg in segs:
            try:
                dur = float(subprocess.run([deps.need("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                            os.path.join(p, sg["file"])], capture_output=True, text=True).stdout.strip())
            except Exception: dur = None
            sg["duration_s"] = dur
            try:  # device time written just before screenrecord launched (+~0.2 s encoder start)
                sg["start_epoch_approx"] = float(d.sh(f"cat {DEV_DIR}/{sg['file'][:-4]}.start").strip()) + 0.2
            except ValueError:
                sg["start_epoch_approx"] = (sg["mtime_epoch"] - dur) if (dur and sg["mtime_epoch"]) else None
        ev = os.path.join(p, "events.csv")
        if os.path.isfile(ev) and segs:
            rows = list(csv.DictReader(open(ev)))
            for r in rows:
                e = float(r["device_epoch"]); hit = [s for s in segs if s["start_epoch_approx"] and s["start_epoch_approx"] - 1 <= e]
                s = hit[-1] if hit else segs[0]
                r["segment"] = s["file"]; r["t_in_segment_approx"] = f"{e - (s['start_epoch_approx'] or st['t0']):.2f}"
            with open(ev, "w", newline="") as f:
                wr = csv.DictWriter(f, fieldnames=list(rows[0].keys())); wr.writeheader(); wr.writerows(rows)
        d.sh(f"settings put system show_touches {st.get('prev_show_touches', '0')}"); d.sh(f"rm -rf {DEV_DIR}")
        print(f"show_touches restored to {st.get('prev_show_touches', '0')} (device_restore.json)")
        json.dump(dict(label=st["label"], segments=segs), open(os.path.join(p, "segments.json"), "w"), indent=1)
        os.remove(state_path(a.out))
        print(f"pulled {len(segs)} segment(s) -> {p}: " + ", ".join(f"{s['file']} {s['duration_s'] or '?'}s" for s in segs))
        print(f"next: py -3 feel.py {os.path.join(p, segs[0]['file']) if segs else '<mp4>'} --out {os.path.join(p, 'feel')} --events {ev}")

    elif a.cmd == "restore":
        if st.get("recording"):
            d.sh(f"rm -f {DEV_DIR}/run"); d.sh("pkill -INT screenrecord || killall -INT screenrecord")
            print(f"stopped a recording left running ('{st['label']}'); its mp4s stay in {DEV_DIR} until the next start")
            os.remove(state_path(a.out))
        p = os.path.join(a.out, "device_restore.json")
        if not os.path.isfile(p): sys.exit("no device_restore.json in --out: nothing was changed from this export folder")
        v = json.load(open(p))["show_touches"]; d.sh(f"settings put system show_touches {v}")
        print(f"show_touches = {d.sh('settings get system show_touches').strip()} (wanted {v})")


if __name__ == "__main__":
    main()
