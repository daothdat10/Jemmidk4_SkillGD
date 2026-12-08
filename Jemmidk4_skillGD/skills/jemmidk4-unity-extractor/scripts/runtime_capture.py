#!/usr/bin/env python3
"""Decide whether the game must run before its level data exists on the device, then capture what a run produces.

    py -3 runtime_capture.py --check <out>/extracted                    # static: does this build fetch content at runtime?
    py -3 runtime_capture.py --package <pkg> --out <out> --play 90        # launch, wait 90 s (play a few levels), pull + logcat
    py -3 runtime_capture.py --package <pkg> --out <out> --play 0 --no-launch   # just snapshot the data dirs now

--check greps the unpacked APK for remote-content signals (remote Addressables catalog, YooAsset host,
hot-update code, http(s) URLs, live-ops SDKs) and prints a verdict. --play does: snapshot of
/sdcard/Android/data/<pkg>/{files,cache} and /sdcard/Android/obb/<pkg> (file list + sizes) -> launch ->
wait -> snapshot again -> pull every new/changed file into <out>/runtime/pulled/ -> save filtered logcat
(<out>/runtime/logcat.txt: Unity, http, level/catalog/bundle keywords) and a screenshot. Files that appear
only after the run are the downloaded content; feed folders of bundles to bundles.py and JSON to the analysis.
Does not use root; /data/data/<pkg> is out of reach without it (say so in the report).
"""
import argparse, os, re, subprocess, sys, time


def find_adb():
    import shutil
    for c in ("adb", "adb.exe"):
        p = shutil.which(c)
        if p: return p
    for c in (os.path.join(os.environ.get("LOCALAPPDATA", ""), "Android", "Sdk", "platform-tools", "adb.exe"), r"C:\Program Files\BlueStacks_nxt\HD-Adb.exe"):
        if os.path.isfile(c): return c
    sys.exit("adb not found")


def sh(adb, serial, *args, check=False, binary=False):
    cmd = [adb] + (["-s", serial] if serial else []) + list(args)
    r = subprocess.run(cmd, capture_output=True, text=not binary)
    if check and r.returncode: sys.exit(f"adb failed: {' '.join(cmd)}\n{r.stderr}")
    return r.stdout


def snapshot(adb, serial, pkg):
    out = {}
    for d in (f"/sdcard/Android/data/{pkg}/files", f"/sdcard/Android/data/{pkg}/cache", f"/sdcard/Android/obb/{pkg}"):
        # one quoted string: adb joins list args with spaces, so the remote shell would split "%s %Y %n"
        txt = sh(adb, serial, "shell", f"find {d} -type f -exec stat -c '%s %Y %n' {{}} + 2>/dev/null")
        for line in txt.splitlines():
            m = re.match(r"(\d+) (\d+) (.+)", line.strip())
            if m: out[m.group(3)] = (int(m.group(1)), int(m.group(2)))
    return out


def static_check(ext):
    signals = []
    for root, _, files in os.walk(ext):
        for f in files:
            fp = os.path.join(root, f); rel = os.path.relpath(fp, ext)
            if f == "settings.json" and os.sep + "aa" + os.sep in fp:
                t = open(fp, encoding="utf8", errors="replace").read()
                if "http" in t: signals.append(("Addressables remote catalog", rel, re.findall(r"https?://[^\"\s]+", t)[:3]))
            if f in ("global-metadata.dat", "libil2cpp.so") or f.endswith((".so",)) and "il2cpp" in f:
                b = open(fp, "rb").read()
                urls = sorted(set(m.decode("ascii", "replace") for m in re.findall(rb"https?://[A-Za-z0-9._/\-]{6,120}", b)))
                urls = [u for u in urls if not re.search(r"schemas\.|w3\.org|unity3d\.com|google|facebook|apple|adjust|applovin|firebase|onesignal|ironsrc|mintegral|vungle|pangle|bytedance|inmobi|chartboost|moloco|unityads|github|microsoft|opentelemetry|nuget|json\.org|purl\.org|xmlsoap", u, re.I)]
                if urls: signals.append(("URLs in " + f, rel, urls[:12]))
                for kw in (b"YooAsset", b"HybridCLR", b"hotfix", b"HotUpdate", b"RemoteCatalog", b"LoadLevelExternally", b"LevelDataWire", b"Satori", b"RemoteConfig", b"DownloadManifest", b"IDecryptionServices"):
                    if kw in b: signals.append((kw.decode(), rel, []))
            if "yoo" in rel.lower() and f.lower().startswith("packagemanifest"): signals.append(("YooAsset package manifest", rel, []))
            if re.search(r"hot|patch|dll\.bytes|\.rawfile$", f, re.I) and os.path.getsize(fp) > 100_000: signals.append(("hot-update / raw pack", rel, []))
    print("== remote-content check ==")
    if not signals: print("  no remote-content signals: levels are most likely all in the APK (verify with inventory.py)")
    for name, where, extra in signals: print(f"  {name:32s} {where}" + (f"  {extra}" if extra else ""))
    content = [s for s in signals if s[0].startswith(("Addressables remote", "YooAsset", "hot-update", "HybridCLR", "DownloadManifest", "LoadLevelExternally", "LevelDataWire"))]
    liveops = [s for s in signals if s[0] in ("Satori", "RemoteConfig") or s[0].startswith("URLs in")]
    if content:
        print("verdict: CONTENT CAN ARRIVE AT RUNTIME -> run the game (--play), pull the data dirs, then inventory the APK AND the pulled files; state in the report which levels came from where")
    elif liveops:
        print("verdict: levels are probably all in the APK; live-ops/remote-config present -> run once (--play) to capture which variant/flags this device is served")
    else:
        print("verdict: runtime capture optional (behaviour observation only)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", metavar="EXTRACTED_DIR"); ap.add_argument("--package"); ap.add_argument("--serial"); ap.add_argument("--out")
    ap.add_argument("--play", type=int, default=60, help="seconds to wait after launch (play levels during this time)")
    ap.add_argument("--no-launch", action="store_true"); ap.add_argument("--adb")
    a = ap.parse_args()
    if a.check: static_check(a.check)
    if not a.package: return
    if not a.out: sys.exit("--out required with --package")
    adb = a.adb or find_adb(); serial = a.serial
    if not serial:
        devs = [l.split()[0] for l in sh(adb, None, "devices").splitlines()[1:] if "\tdevice" in l]
        if not devs: sys.exit("no adb device");
        serial = devs[0]
    rd = os.path.join(a.out, "runtime"); os.makedirs(rd, exist_ok=True)
    before = snapshot(adb, serial, a.package); print(f"before: {len(before)} files in the app's shared data dirs")
    sh(adb, serial, "logcat", "-c")
    if not a.no_launch:
        sh(adb, serial, "shell", "monkey", "-p", a.package, "-c", "android.intent.category.LAUNCHER", "1"); print("launched; play now" if a.play else "launched")
    if a.play:
        for t in range(a.play, 0, -15):
            print(f"  waiting {t}s ..."); time.sleep(min(15, t))
    after = snapshot(adb, serial, a.package)
    new = {p: v for p, v in after.items() if before.get(p) != v}
    print(f"after: {len(after)} files; new/changed: {len(new)}")
    pulled = os.path.join(rd, "pulled"); os.makedirs(pulled, exist_ok=True)
    total = 0
    for p, (size, _) in sorted(new.items(), key=lambda kv: -kv[1][0]):
        dst = os.path.join(pulled, p.split(a.package + "/", 1)[-1].replace("/", os.sep)); os.makedirs(os.path.dirname(dst), exist_ok=True)
        sh(adb, serial, "pull", p, dst); total += size
        print(f"  pulled {size:>11,d}  {p}")
    open(os.path.join(rd, "files_after.txt"), "w", encoding="utf8").write("\n".join(f"{v[0]:>12d} {p}" for p, v in sorted(after.items())))
    log = sh(adb, serial, "logcat", "-d", "-v", "time")
    keep = [l for l in log.splitlines() if re.search(r"Unity|http|catalog|bundle|level|Level|download|Download|json|manifest|Addressables|YooAsset|Satori|RemoteConfig", l) and not re.search(r"chatty|ActivityManager|WindowManager", l)]
    open(os.path.join(rd, "logcat.txt"), "w", encoding="utf8", errors="replace").write("\n".join(keep))
    urls = sorted(set(m for l in keep for m in re.findall(r"https?://[^\s\"']+", l)))
    png = sh(adb, serial, "exec-out", "screencap", "-p", binary=True)
    if png[:4] == b"\x89PNG": open(os.path.join(rd, "screen.png"), "wb").write(png)
    print(f"\nlogcat: {len(keep)} relevant lines -> {rd}/logcat.txt; URLs seen: {urls[:10]}")
    print(f"pulled {total:,} bytes of new/changed files -> {pulled}")
    print("next: bundles/JSON under runtime/pulled/ are the downloaded content; run bundles.py / inventory-style parsing on them. /data/data/<pkg> (private) is not reachable without root.")


if __name__ == "__main__":
    main()
