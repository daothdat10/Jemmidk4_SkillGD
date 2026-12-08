#!/usr/bin/env python3
"""Phase 0: make every tool the teardown needs available under <skill>/tools/, idempotently.

    py -3 setup.py            # install / verify everything, print what is ready and what needs the user
    py -3 setup.py --check    # report only, download nothing
    py -3 setup.py --no-redux # skip the Il2CppInspectorRedux download

Creates:
  <skill>/tools/venv/                  Python venv (via uv, or python -m venv) with pinned packages:
                                       UnityPy TypeTreeGeneratorAPI capstone pyelftools pycryptodome
  <skill>/tools/platform-tools/        adb, only if none is found on PATH / Android SDK / BlueStacks
  <skill>/tools/Il2CppInspectorRedux/  latest CLI release for this OS (GitHub), sha256 recorded in manifest.json
  <skill>/tools/manifest.json          what is installed, versions, hashes, paths

Run every other script with the venv interpreter it prints (PYTHON=...). The Redux binary is downloaded but
the assistant is not allowed to execute downloaded binaries; the user either runs the printed command with
the `!` prefix or adds the printed permission rule once, after which the assistant can run it directly.
"""
import argparse, hashlib, json, os, platform, shutil, subprocess, sys, urllib.request, zipfile

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(SKILL, "tools")
PINS = ["UnityPy==1.25.3", "TypeTreeGeneratorAPI==0.0.10", "capstone==5.0.9", "pyelftools==0.33", "pycryptodome==3.23.0"]
WIN = platform.system() == "Windows"
PT_URL = {"Windows": "https://dl.google.com/android/repository/platform-tools-latest-windows.zip",
          "Linux": "https://dl.google.com/android/repository/platform-tools-latest-linux.zip",
          "Darwin": "https://dl.google.com/android/repository/platform-tools-latest-darwin.zip"}
REDUX_ASSET = {("Windows", "AMD64"): "win-x64", ("Linux", "x86_64"): "linux-x64", ("Linux", "aarch64"): "linux-arm64",
               ("Darwin", "arm64"): "osx-arm64", ("Darwin", "x86_64"): "osx-x64"}


def venv_python():
    return os.path.join(TOOLS, "venv", "Scripts" if WIN else "bin", "python.exe" if WIN else "python")


def find_uv():
    for c in (shutil.which("uv"), os.path.expanduser("~/.local/bin/uv.exe"), os.path.expanduser("~/.local/bin/uv")):
        if c and os.path.isfile(c): return c


def ensure_venv(check):
    py = venv_python()
    if not os.path.isfile(py):
        if check: return None, "missing"
        uv = find_uv()
        if uv:
            subprocess.run([uv, "venv", os.path.join(TOOLS, "venv"), "-q"], check=True)
        else:
            base = sys.executable
            subprocess.run([base, "-m", "venv", os.path.join(TOOLS, "venv")], check=True)
    r = subprocess.run([py, "-c", "import UnityPy,capstone,elftools,Crypto,TypeTreeGeneratorAPI;print(UnityPy.__version__,capstone.__version__)"], capture_output=True, text=True)
    if r.returncode != 0:
        if check: return py, "packages missing"
        uv = find_uv()
        if uv: subprocess.run([uv, "pip", "install", "--python", py, "-q"] + PINS, check=True)
        else: subprocess.run([py, "-m", "pip", "install", "-q"] + PINS, check=True)
        r = subprocess.run([py, "-c", "import UnityPy,capstone;print(UnityPy.__version__,capstone.__version__)"], capture_output=True, text=True)
    return py, "ok " + r.stdout.strip()


def find_adb():
    for c in ("adb", "adb.exe"):
        p = shutil.which(c)
        if p: return p
    cands = [os.path.join(TOOLS, "platform-tools", "adb.exe" if WIN else "adb"),
             os.path.join(os.environ.get("LOCALAPPDATA", ""), "Android", "Sdk", "platform-tools", "adb.exe"),
             r"C:\Program Files\BlueStacks_nxt\HD-Adb.exe", r"C:\Program Files\BlueStacks\HD-Adb.exe",
             os.path.expanduser("~/Library/Android/sdk/platform-tools/adb"), os.path.expanduser("~/Android/Sdk/platform-tools/adb")]
    for c in cands:
        if c and os.path.isfile(c): return c


def download(url, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    print("  downloading", url)
    req = urllib.request.Request(url, headers={"User-Agent": "jemmidk4-unity-extractor-setup"})
    with urllib.request.urlopen(req, timeout=120) as r, open(dst, "wb") as f: shutil.copyfileobj(r, f)
    return hashlib.sha256(open(dst, "rb").read()).hexdigest()


def ensure_adb(check):
    adb = find_adb()
    if adb: return adb, "found"
    if check: return None, "missing"
    url = PT_URL.get(platform.system())
    if not url: return None, "no platform-tools url for this OS"
    z = os.path.join(TOOLS, "platform-tools.zip"); download(url, z)
    zipfile.ZipFile(z).extractall(TOOLS); os.remove(z)
    adb = find_adb(); return adb, "downloaded"


def ensure_redux(check):
    d = os.path.join(TOOLS, "Il2CppInspectorRedux")
    exe = next((os.path.join(r, f) for r, _, fs in os.walk(d) for f in fs if f.startswith("Il2CppInspector.Redux.CLI") and (f.endswith(".exe") or "." not in f)), None) if os.path.isdir(d) else None
    if exe: return exe, "present"
    if check: return None, "missing"
    tag = REDUX_ASSET.get((platform.system(), platform.machine()))
    if not tag: return None, f"no Redux build for {platform.system()} {platform.machine()}"
    api = json.load(urllib.request.urlopen(urllib.request.Request("https://api.github.com/repos/LukeFZ/Il2CppInspectorRedux/releases/latest", headers={"User-Agent": "jemmidk4-unity-extractor-setup"}), timeout=60))
    asset = next(a for a in api["assets"] if a["name"] == f"Il2CppInspectorRedux.CLI-{tag}.zip")
    z = os.path.join(TOOLS, asset["name"]); sha = download(asset["browser_download_url"], z)
    zipfile.ZipFile(z).extractall(d); os.remove(z)
    exe = next((os.path.join(r, f) for r, _, fs in os.walk(d) for f in fs if f.startswith("Il2CppInspector.Redux.CLI") and (f.endswith(".exe") or "." not in f)), None)
    return exe, f"downloaded {api['tag_name']} sha256 {sha[:16]}…"


def permission_rules(exe):
    """Bash allow rules for the Redux exe, covering the spellings Git Bash and PowerShell produce."""
    fwd = exe.replace("\\", "/")
    return [f"Bash({exe} *)", f'Bash("{exe}" *)', f"Bash({fwd} *)", f'Bash("{fwd}" *)']


def add_permission():
    """User-run only: merge the Redux allow rules into ~/.claude/settings.json (never replaces existing settings)."""
    man = json.load(open(os.path.join(TOOLS, "manifest.json")))
    exe = man.get("redux")
    if not exe: sys.exit("run setup.py first; no Redux exe recorded in tools/manifest.json")
    p = os.path.expanduser("~/.claude/settings.json")
    s = json.load(open(p, encoding="utf8")) if os.path.isfile(p) else {}
    allow = s.setdefault("permissions", {}).setdefault("allow", [])
    added = [r for r in permission_rules(exe) if r not in allow]; allow.extend(added)
    json.dump(s, open(p, "w", encoding="utf8"), indent=2); print(f"added {len(added)} rule(s) to {p}; {len(allow)} allow rules total. Restart Claude Code or open /permissions to reload.")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--check", action="store_true"); ap.add_argument("--no-redux", action="store_true")
    ap.add_argument("--add-permission", action="store_true", help="(run by the user) merge the Redux Bash allow rules into ~/.claude/settings.json")
    a = ap.parse_args(); os.makedirs(TOOLS, exist_ok=True)
    if a.add_permission: add_permission(); return
    py, pystat = ensure_venv(a.check); adb, adbstat = ensure_adb(a.check)
    redux, rstat = (None, "skipped") if a.no_redux else ensure_redux(a.check)
    man = dict(python=py, python_status=pystat, packages=PINS, adb=adb, adb_status=adbstat, redux=redux, redux_status=rstat, os=platform.platform())
    json.dump(man, open(os.path.join(TOOLS, "manifest.json"), "w"), indent=1)
    print("\n== jemmidk4-unity-extractor setup ==")
    print(f"PYTHON={py}   ({pystat})")
    print(f"ADB={adb}   ({adbstat})")
    print(f"REDUX={redux}   ({rstat})")
    if redux:
        print("\nThe assistant cannot execute this downloaded binary by itself. Either:")
        print(f'  a) run it yourself when asked, prefixing with ! :\n     ! "{redux}" process <libil2cpp.so> <global-metadata.dat> -o <out>/dump -s -d --unity-version <ver>')
        print("  b) allow it once in ~/.claude/settings.json (permissions.allow). The assistant cannot edit its own permissions,")
        print(f"     so run this yourself (prefix ! in the prompt):\n     ! py -3 \"{os.path.abspath(__file__)}\" --add-permission")
        print("     rules added: " + ", ".join(permission_rules(redux)))
    missing = [k for k, v in (("python", py), ("adb", adb)) if not v]
    print("\nstatus:", "READY" if not missing else "MISSING " + ", ".join(missing))
    print(f"use for every script:  {py} <skill>/scripts/<script>.py ...")


if __name__ == "__main__":
    main()
