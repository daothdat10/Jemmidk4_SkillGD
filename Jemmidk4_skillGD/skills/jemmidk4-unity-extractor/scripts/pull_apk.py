#!/usr/bin/env python3
"""Pull a Unity Android game from an adb device (BlueStacks, emulator, phone) and unpack it.

    py -3 pull_apk.py --match cube --out ./teardown
    py -3 pull_apk.py --package com.foo.bar --out ./teardown --serial emulator-5554

What it does (all steps print what they found):
  1. finds adb.exe (PATH, Android SDK, BlueStacks) and connects to 127.0.0.1:5555 if no device is listed
  2. lists third-party packages, picks the one matching --match (or --package)
  3. prints version, install dates, and the public data dirs (/sdcard/Android/data|obb/<pkg>)
  4. pulls base.apk and every split apk into <out>/apk/
  5. extracts assets/, lib/ from all apks into <out>/extracted/ and joins Unity's *.splitN chunks
  6. reports where global-metadata.dat, libil2cpp.so, sharedassets*.assets and Addressables live

Never invokes anything through a shell, so MSYS/Git-Bash path mangling of /data/... cannot happen.
"""
import argparse, os, re, shutil, subprocess, sys, zipfile


def find_adb():
    for c in ("adb", "adb.exe"):
        p = shutil.which(c)
        if p:
            return p
    cands = [
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Android", "Sdk", "platform-tools", "adb.exe"),
        r"C:\Program Files\BlueStacks_nxt\HD-Adb.exe",
        r"C:\Program Files\BlueStacks\HD-Adb.exe",
        os.path.expanduser("~/Library/Android/sdk/platform-tools/adb"),
        os.path.expanduser("~/Android/Sdk/platform-tools/adb"),
    ]
    for c in cands:
        if c and os.path.isfile(c):
            return c
    sys.exit("adb not found. Install Android platform-tools or pass --adb PATH")


def run(adb, *args, serial=None, check=True):
    cmd = [adb] + (["-s", serial] if serial else []) + list(args)
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf8", errors="replace")
    if check and r.returncode != 0:
        print("adb error:", " ".join(cmd), "\n", r.stdout, r.stderr)
        sys.exit(r.returncode)
    return r.stdout


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--match", help="case-insensitive substring of the package name (e.g. cube)")
    ap.add_argument("--package", help="exact package id")
    ap.add_argument("--serial", help="adb device serial (default: first device)")
    ap.add_argument("--connect", default="127.0.0.1:5555", help="host:port to adb connect if no device is attached")
    ap.add_argument("--out", required=True)
    ap.add_argument("--adb")
    ap.add_argument("--launch", action="store_true", help="also launch the app (monkey LAUNCHER intent)")
    ap.add_argument("--from-apks", help="skip adb: unpack .apk files already in this folder (e.g. from a previous pull or an APK mirror)")
    a = ap.parse_args()
    apk_dir = os.path.join(a.out, "apk"); os.makedirs(apk_dir, exist_ok=True)
    if a.from_apks:
        for f in os.listdir(a.from_apks):
            if f.endswith(".apk"): shutil.copy(os.path.join(a.from_apks, f), apk_dir)
        print("using apks:", sorted(os.listdir(apk_dir)))
        unpack(a, apk_dir); return
    adb = a.adb or find_adb()
    print("adb:", adb)

    devs = [l.split()[0] for l in run(adb, "devices").splitlines()[1:] if l.strip() and "\tdevice" in l]
    if not devs and a.connect:
        print(run(adb, "connect", a.connect, check=False).strip())
        devs = [l.split()[0] for l in run(adb, "devices").splitlines()[1:] if l.strip() and "\tdevice" in l]
    if not devs:
        sys.exit("no adb device. Start BlueStacks/emulator or enable ADB in its settings.")
    serial = a.serial or devs[0]
    print("device:", serial, "(all:", devs, ")")

    pkgs = [l.split(":", 1)[1].strip() for l in run(adb, "shell", "pm", "list", "packages", "-3", serial=serial).splitlines() if l.startswith("package:")]
    if a.package:
        pkg = a.package
    else:
        if not a.match:
            print("\n".join(sorted(pkgs))); sys.exit("pass --match or --package")
        hits = [p for p in pkgs if a.match.lower() in p.lower()]
        if len(hits) != 1:
            print("candidates:", hits or sorted(pkgs)); sys.exit("need exactly one match; use --package")
        pkg = hits[0]
    print("package:", pkg)

    info = run(adb, "shell", "dumpsys", "package", pkg, serial=serial)
    for key in ("versionName", "versionCode", "firstInstallTime", "lastUpdateTime", "codePath"):
        m = re.search(rf"{key}=(\S+)", info)
        if m: print(f"  {key}: {m.group(1)}")
    for d in (f"/sdcard/Android/data/{pkg}/files", f"/sdcard/Android/obb/{pkg}"):
        print(f"  {d}:", run(adb, "shell", "ls", "-la", d, serial=serial, check=False).strip().replace("\n", "\n    ")[:600])

    paths = [l.split(":", 1)[1].strip() for l in run(adb, "shell", "pm", "path", pkg, serial=serial).splitlines() if l.startswith("package:")]
    for p in paths:
        dst = os.path.join(apk_dir, os.path.basename(p))
        print("pull", p, "->", dst)
        run(adb, "pull", p, dst, serial=serial)
    if a.launch:
        run(adb, "shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1", serial=serial, check=False)
    unpack(a, apk_dir)


def entropy(b):
    import math
    if not b: return 0.0
    counts = [0] * 256
    for x in b: counts[x] += 1
    return -sum(c / len(b) * math.log2(c / len(b)) for c in counts if c)


def protection_check(ext):
    """Say up front whether the metadata and bundles are readable, so nobody spends hours on an encrypted build."""
    import struct
    print("\n== protection check ==")
    for root, _, files in os.walk(ext):
        for f in files:
            fp = os.path.join(root, f)
            if f == "global-metadata.dat":
                b = open(fp, "rb").read(65536); magic = struct.unpack_from("<I", b, 0)[0]; ver = struct.unpack_from("<i", b, 4)[0]
                if magic == 0xFAB11BAF:
                    tool = "Il2CppDumper or Il2CppInspectorRedux" if ver <= 31 else "Il2CppInspectorRedux only (metadata v%d)" % ver
                    print(f"  metadata: OK  magic FAB11BAF version {ver} -> {tool}")
                else:
                    print(f"  metadata: ENCRYPTED/PROTECTED  header {b[:4]!r} entropy {entropy(b):.2f} bits/byte -> strs.py and dumpers will fail; see reference/il2cpp.md 'Encrypted metadata'")
            elif f.endswith((".bundle", ".unity3d", ".ab")) or (os.sep + "aa" + os.sep in fp):
                pass
    bundles = [os.path.join(r, f) for r, _, fs in os.walk(ext) for f in fs if f.endswith((".bundle", ".unity3d", ".ab"))]
    if bundles:
        plain = sum(1 for p in bundles if open(p, "rb").read(8)[:5] in (b"Unity",))
        print(f"  bundles: {len(bundles)} files, {plain} start with a Unity header, {len(bundles) - plain} do not (try bundles.py --decrypt auto; high entropy + no header = encrypted)")
    big = [(os.path.getsize(os.path.join(r, f)), os.path.join(r, f)) for r, _, fs in os.walk(ext) for f in fs if not f.endswith((".so", ".assets", ".resource", ".resS", ".bundle", ".png", ".jpg", ".ogg", ".mp3", ".mp4", ".ttf", ".otf"))]
    for sz, p in sorted(big, reverse=True)[:8]:
        if sz < 20000: break
        b = open(p, "rb").read(65536); e = entropy(b)
        print(f"  {os.path.relpath(p, ext):60s} {sz:>11,d}  entropy {e:.2f}  {'(likely encrypted/compressed blob)' if e > 7.9 else ''}")


def unpack(a, apk_dir):
    ext = os.path.join(a.out, "extracted")
    for apk in sorted(os.listdir(apk_dir)):
        with zipfile.ZipFile(os.path.join(apk_dir, apk)) as z:
            names = [n for n in z.namelist() if n.startswith(("assets/", "lib/"))]
            print(f"extract {apk}: {len(names)} asset/lib entries")
            z.extractall(ext, members=names)

    # join Unity split files: foo.split0, foo.split1 ... -> foo
    data_dir = None
    for root, dirs, files in os.walk(ext):
        bases = sorted({re.sub(r"\.split\d+$", "", f) for f in files if re.search(r"\.split\d+$", f)})
        for b in bases:
            parts = sorted([f for f in files if re.fullmatch(re.escape(b) + r"\.split\d+", f)], key=lambda f: int(f.rsplit("split", 1)[1]))
            with open(os.path.join(root, b), "wb") as out:
                for p in parts:
                    with open(os.path.join(root, p), "rb") as i: shutil.copyfileobj(i, out)
                    os.remove(os.path.join(root, p))
            print(f"joined {b} from {len(parts)} parts")
        if os.path.basename(root) == "Data" and "globalgamemanagers" in files:
            data_dir = root

    protection_check(ext)
    print("\n== layout ==")
    print("Unity data dir:", data_dir)
    for root, dirs, files in os.walk(ext):
        for f in files:
            if f in ("global-metadata.dat", "libil2cpp.so", "catalog.json", "catalog.bin", "settings.json") or f.endswith(".bundle") or f.startswith(("sharedassets", "resources.assets", "level")):
                fp = os.path.join(root, f); print(f"  {os.path.relpath(fp, ext):70s} {os.path.getsize(fp):>12,d}")
    if data_dir:
        try:
            import UnityPy
            env = UnityPy.load(os.path.join(data_dir, "globalgamemanagers"))
            ver = getattr(env.file, "unity_version", None) or [f.unity_version for f in env.files.values()][0]
            print("Unity version:", ver)
        except Exception as e:
            print("Unity version: install UnityPy to detect (", e, ")")
    print("\nnext: py -3 inventory.py", data_dir or "<Data dir>", "--out", a.out)


if __name__ == "__main__":
    main()
