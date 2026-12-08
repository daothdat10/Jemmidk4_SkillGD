#!/usr/bin/env python3
"""Find or install every tool the teardown needs. Safe to re-run: it installs only what is missing, for the
current user, without admin rights.

    py -3 setup.py             install what is missing, then print READY or what the user has to do
    py -3 setup.py --check     report only, install nothing
    py -3 setup.py --dry-run   print the install commands instead of running them

Windows with no Python yet: run setup.ps1 instead. It installs Python, then runs this file.

What it installs:
  openpyxl + Pillow   pip, into this Python (or <skill>/tools/venv when this Python refuses pip installs)
  ffmpeg + ffprobe    Windows: winget Gyan.FFmpeg.Essentials, else the gyan.dev zip checked against its sha256;
                      macOS: brew install ffmpeg
  adb                 Windows: winget Google.PlatformTools, else Google's platform-tools zip (all systems)
It also runs jemmidk4-unity-extractor's own setup when that skill is installed, and lists connected devices.
Set GLT_NO_WINGET=1 to skip winget, GLT_TOOLS=<dir> to put downloads somewhere other than <skill>/tools.

Other scripts call tool("ffmpeg") / need("adb"): the tool is found even when PATH was not refreshed after an
install, and installed on the spot when it is missing.
"""
import argparse
import glob
import hashlib
import importlib
import importlib.util
import json
import os
import platform
import shutil
import site
import subprocess
import sys
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
TOOLS = os.environ.get("GLT_TOOLS") or os.path.join(SKILL, "tools")
WIN, MAC = platform.system() == "Windows", platform.system() == "Darwin"
EXE = ".exe" if WIN else ""
LOCAL = os.environ.get("LOCALAPPDATA", "")
PACKAGES = {"openpyxl": "openpyxl==3.1.5", "PIL": "pillow>=10"}  # import name -> pip spec
WINGET_ID = {"ffmpeg": "Gyan.FFmpeg.Essentials", "ffprobe": "Gyan.FFmpeg.Essentials", "adb": "Google.PlatformTools"}
FFMPEG_ZIP = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"  # sha256 at FFMPEG_ZIP + ".sha256"
ADB_ZIP = {"Windows": "https://dl.google.com/android/repository/platform-tools-latest-windows.zip",
           "Darwin": "https://dl.google.com/android/repository/platform-tools-latest-darwin.zip",
           "Linux": "https://dl.google.com/android/repository/platform-tools-latest-linux.zip"}
SUB_SKILL = "jemmidk4-unity-extractor"
DRY = False
_found, _tried = {}, set()


# ---------------------------------------------------------------- finding
def candidates(name):
    """Where a tool can be, in order. Includes winget's folders, which a running shell may not have on PATH yet."""
    wg = os.path.join(LOCAL, "Microsoft", "WinGet")
    if name in ("ffmpeg", "ffprobe"):
        f = name + EXE
        return [shutil.which(name), os.path.join(wg, "Links", f), os.path.join(wg, "Packages", "Gyan.FFmpeg*", "*", "bin", f),
                os.path.join(TOOLS, "ffmpeg", "*", "bin", f), os.path.join("C:\\ffmpeg", "bin", f),
                "/opt/homebrew/bin/" + name, "/usr/local/bin/" + name, "/usr/bin/" + name]
    if name == "adb":
        f = "adb" + EXE
        return [shutil.which("adb"), os.path.join(wg, "Links", f), os.path.join(wg, "Packages", "Google.PlatformTools*", "platform-tools", f),
                os.path.join(LOCAL, "Android", "Sdk", "platform-tools", f), os.path.join(TOOLS, "platform-tools", f),
                os.path.join(os.path.dirname(SKILL), SUB_SKILL, "tools", "platform-tools", f),
                os.path.expanduser("~/Library/Android/sdk/platform-tools/adb"), os.path.expanduser("~/Android/Sdk/platform-tools/adb"),
                "/opt/homebrew/bin/adb", "/usr/local/bin/adb",
                r"C:\Program Files\BlueStacks_nxt\HD-Adb.exe", r"C:\Program Files\BlueStacks\HD-Adb.exe"]
    if name == "browser":  # headless Edge/Chrome renders the workbook previews
        return [os.environ.get("BROWSER"), r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                r"C:\Program Files\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                os.path.join(LOCAL, "Google", "Chrome", "Application", "chrome.exe"),
                "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"] + \
               [shutil.which(n) for n in ("msedge", "google-chrome", "chromium", "chromium-browser", "chrome")]
    raise ValueError(name)


def find(name):
    for c in candidates(name):
        if not c:
            continue
        for p in (sorted(glob.glob(c), reverse=True) if "*" in c else [c]):
            if os.path.isfile(p):
                return p
    return None


def tool(name, install_missing=True):
    """Path of ffmpeg / ffprobe / adb / browser; installs a missing one (not the browser) unless told not to."""
    if not _found.get(name):
        _found[name] = find(name)
        if not _found[name] and install_missing and name != "browser" and name not in _tried:
            _tried.add(name)  # one install attempt per run, however often the tool is asked for
            _found[name] = install(name)
    return _found[name]


def need(name):
    """Like tool(), but stops the calling script with a plain message when the tool cannot be had."""
    p = tool(name)
    if not p:
        sys.exit(f"{name} is missing and could not be installed automatically. Run: py -3 \"{os.path.abspath(__file__)}\" "
                 "and follow what it prints.")
    return p


# ---------------------------------------------------------------- installing
def run(cmd, **kw):
    print("  $ " + " ".join(f'"{c}"' if " " in str(c) else str(c) for c in cmd), flush=True)
    if DRY:
        return 0
    try:
        return subprocess.run(cmd, **kw).returncode
    except OSError as e:
        print(f"  failed: {e}")
        return 1


def download(url, dst):
    print(f"  downloading {url}", flush=True)
    if DRY:
        return
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "jemmidk4-level-analyst-setup"})
    with urllib.request.urlopen(req, timeout=600) as r, open(dst + ".part", "wb") as f:
        shutil.copyfileobj(r, f, 1 << 20)
    os.replace(dst + ".part", dst)


def unzip(z, dst):
    if DRY:
        return
    with zipfile.ZipFile(z) as zf:
        zf.extractall(dst)
    os.remove(z)
    if not WIN:  # zipfile drops the executable bit
        for p in glob.glob(os.path.join(dst, "**", "*"), recursive=True):
            if os.path.isfile(p) and os.path.basename(p) in ("adb", "fastboot", "ffmpeg", "ffprobe"):
                os.chmod(p, 0o755)


def winget(pkg):
    wg = shutil.which("winget") or os.path.join(LOCAL, "Microsoft", "WindowsApps", "winget.exe")
    if not WIN or os.environ.get("GLT_NO_WINGET") or not os.path.isfile(wg):
        return False
    run([wg, "install", "-e", "--id", pkg, "--silent", "--accept-package-agreements", "--accept-source-agreements", "--disable-interactivity"])
    return True  # an "already installed" exit code is not a failure: the caller looks for the tool again


def install(name):
    """Install ffmpeg/ffprobe or adb for this user; return the path or None."""
    print(f"installing {name} (one time, no admin needed) ...", flush=True)
    if winget(WINGET_ID[name]) and find(name):
        return find(name)
    if name in ("ffmpeg", "ffprobe"):
        if MAC and shutil.which("brew"):
            run(["brew", "install", "ffmpeg"])
        elif WIN:
            z = os.path.join(TOOLS, "ffmpeg.zip")
            download(FFMPEG_ZIP, z)
            if not DRY:
                want = urllib.request.urlopen(FFMPEG_ZIP + ".sha256", timeout=60).read().decode().split()[0].lower()
                got = hashlib.sha256(open(z, "rb").read()).hexdigest()
                if want != got:
                    os.remove(z)
                    print(f"  ffmpeg download did not match its checksum ({got[:12]} vs {want[:12]}); deleted it")
                    return None
            unzip(z, os.path.join(TOOLS, "ffmpeg"))
    elif name == "adb" and platform.system() in ADB_ZIP:
        z = os.path.join(TOOLS, "platform-tools.zip")
        download(ADB_ZIP[platform.system()], z)
        unzip(z, TOOLS)
    return find(name)


def missing_packages(py=None):
    """Import names from PACKAGES that `py` (default: this Python, checked in a fresh process) cannot import."""
    code = "import importlib.util as u,sys;print(','.join(m for m in sys.argv[1:] if u.find_spec(m) is None))"
    try:
        r = subprocess.run([py or sys.executable, "-c", code, *PACKAGES], capture_output=True, text=True, timeout=120)
    except OSError:
        return list(PACKAGES)
    return [m for m in r.stdout.strip().split(",") if m] if r.returncode == 0 else list(PACKAGES)


def venv_python():
    return os.path.join(TOOLS, "venv", "Scripts" if WIN else "bin", "python" + EXE)


def refresh_imports():
    """Make packages that pip just put in the user site importable in this running process."""
    try:
        site.addsitedir(site.getusersitepackages())
    except Exception:
        pass
    importlib.invalidate_caches()


def ensure_packages(check=False):
    """openpyxl + Pillow. Returns (python that has them or None, status)."""
    miss = missing_packages()
    if not miss:
        return sys.executable, "ok"
    vp = venv_python()
    if os.path.isfile(vp) and not missing_packages(vp):
        return vp, "ok (in tools/venv)"
    if check:
        return None, "missing " + ", ".join(PACKAGES[m] for m in miss)
    print(f"installing {', '.join(PACKAGES[m] for m in miss)} (one time) ...", flush=True)
    pip = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "-q"]
    if run([sys.executable, "-m", "pip", "--version"], capture_output=True) != 0:
        run([sys.executable, "-m", "ensurepip", "--user"], capture_output=True)
    # plain pip: it falls back to the user folder by itself when this Python's site-packages is not writable
    if run(pip + [PACKAGES[m] for m in miss], capture_output=True) == 0 and (DRY or not missing_packages()):
        refresh_imports()
        return sys.executable, "installed"
    # This Python refuses pip installs (e.g. an "externally managed" macOS/Linux Python): use a private venv.
    if not os.path.isfile(vp):
        run([sys.executable, "-m", "venv", os.path.join(TOOLS, "venv")])
    run([vp, "-m", "pip", "install", "--disable-pip-version-check", "-q"] + list(PACKAGES.values()))
    if DRY or (os.path.isfile(vp) and not missing_packages(vp)):
        return vp, "installed (in tools/venv)"
    return None, "install failed"


def run_with_packages(script):
    """For scripts that need openpyxl/Pillow: install them if missing; re-run the script under tools/venv when
    that is where they ended up. Returns only when this process can import them."""
    py, status = ensure_packages()
    if py is None:
        sys.exit(f"openpyxl/Pillow could not be installed ({status}). Run: py -3 \"{os.path.abspath(__file__)}\" and follow what it prints.")
    if os.path.normcase(os.path.abspath(py)) != os.path.normcase(os.path.abspath(sys.executable)):
        sys.exit(subprocess.run([py, os.path.abspath(script)] + sys.argv[1:]).returncode)
    refresh_imports()


# ---------------------------------------------------------------- sub-skill and device
def find_skill(name):
    roots = [os.path.dirname(SKILL), os.path.expanduser("~/.claude/skills"), os.path.join(os.getcwd(), ".claude", "skills")]
    for r in roots:
        if os.path.isfile(os.path.join(r, name, "SKILL.md")):
            return os.path.join(r, name)
    for pat in ("~/.claude/skills/*/" + name, "~/.claude/skills/*/*/" + name, "~/.claude/plugins/*/skills/" + name,
                "~/.claude/plugins/cache/*/*/*/skills/" + name, "~/.claude/plugins/marketplaces/*/plugins/*/skills/" + name):
        for d in glob.glob(os.path.expanduser(pat)):
            if os.path.isfile(os.path.join(d, "SKILL.md")):
                return d
    return None


def sub_skill_setup(d, check, adb):
    """Run the sub-skill's own setup (its Python venv, adb, IL2CPP dumper). Returns (ok, summary lines)."""
    s = os.path.join(d, "scripts", "setup.py")
    if not os.path.isfile(s):
        return True, []
    env = dict(os.environ)
    if adb:  # so it reuses our adb instead of downloading another copy
        env["PATH"] = os.path.dirname(adb) + os.pathsep + env.get("PATH", "")
    cmd = [sys.executable, s] + (["--check"] if check else [])
    print(f"running {SUB_SKILL} setup ...", flush=True)
    if DRY:
        run(cmd)
        return True, []
    r = subprocess.run(cmd, capture_output=True, text=True, env=env, encoding="utf-8", errors="replace")
    lines = [l for l in (r.stdout + r.stderr).splitlines() if l.startswith(("PYTHON=", "ADB=", "REDUX=", "status:"))]
    return r.returncode == 0 and any(l.startswith("status: READY") for l in lines), lines


def devices(adb):
    try:
        out = subprocess.run([adb, "devices"], capture_output=True, text=True, timeout=60).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    return [tuple(l.split("\t")[:2]) for l in out.splitlines()[1:] if "\t" in l]


def device_status(adb, check):
    d = devices(adb)
    if not any(s == "device" for _, s in d) and not check and not DRY:
        try:  # BlueStacks and most emulators listen here once ADB is switched on
            subprocess.run([adb, "connect", "127.0.0.1:5555"], capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired):
            pass
        d = devices(adb)
    return d


# ---------------------------------------------------------------- main
def main():
    global DRY
    ap = argparse.ArgumentParser(description="Find or install everything the jemmidk4-level-analyst scripts need.")
    ap.add_argument("--check", action="store_true", help="report only, install nothing")
    ap.add_argument("--dry-run", action="store_true", help="print the install commands instead of running them")
    ap.add_argument("--no-sub-skill", action="store_true", help=f"do not run {SUB_SKILL}'s setup")
    ap.add_argument("--no-device", action="store_true", help="skip the device check (data-only teardown)")
    a = ap.parse_args()
    DRY = a.dry_run
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    if sys.version_info < (3, 9):
        sys.exit(f"Python {platform.python_version()} is too old; 3.9 or newer is needed. On Windows run setup.ps1, which installs it.")
    os.makedirs(TOOLS, exist_ok=True)
    rows, user = [], []  # (state, what, detail); plain sentences for the person at the keyboard

    py, pst = ensure_packages(a.check)
    rows.append(("ok" if py else "MISSING", "openpyxl + Pillow", pst))
    for n in ("ffmpeg", "ffprobe", "adb"):
        p = tool(n, install_missing=not a.check)
        rows.append(("ok" if p else "MISSING", n, p or ("not found" if a.check else "could not be installed")))
    br = tool("browser")
    rows.append(("ok" if br else "optional", "Edge/Chrome", br or "not found: workbook previews will be HTML only"))
    W = 20

    sk = find_skill(SUB_SKILL)
    if not sk:
        rows.append(("MISSING", SUB_SKILL, "skill not installed: needed for Unity games (level data)"))
        user.append(f"This skill works together with the '{SUB_SKILL}' skill, which is not installed. Please ask the "
                    "person who shared this skill to share that one too.")
    elif not a.no_sub_skill:
        ok, lines = sub_skill_setup(sk, a.check, _found.get("adb"))
        rows.append(("ok" if ok else "MISSING", SUB_SKILL, "its setup: READY" if ok else "its setup: " + ("; ".join(lines) or "failed")))

    adb = _found.get("adb")
    if adb and not a.no_device:
        d = device_status(adb, a.check)
        live = [s for s, st in d if st == "device"]
        rows.append(("ok" if live else "-", "device", ", ".join(f"{s} ({st})" for s, st in d) or "none connected"))
        if not live:
            user.append("To record the game: open BlueStacks with the game installed, then in BlueStacks go to "
                        "Settings > Advanced and switch on 'Android Debug Bridge (ADB)'. "
                        "A phone also works: plug it in by USB and allow USB debugging when it asks.")

    use = py if py and py != sys.executable else sys.executable
    if not DRY:
        json.dump({"python": use, "packages": pst, **{n: _found.get(n) for n in ("ffmpeg", "ffprobe", "adb", "browser")},
                   SUB_SKILL: sk, "os": platform.platform()}, open(os.path.join(TOOLS, "manifest.json"), "w"), indent=1)

    print("\n== jemmidk4-level-analyst setup ==")
    print(f"  {'ok':8} {'Python ' + platform.python_version():{W}} {sys.executable}")
    for state, what, detail in rows:
        print(f"  {state:8} {what:{W}} {detail}")
    print(f"\nPY={use}")
    print('Use this Python wherever the skill says "py -3" (a fresh install is not on PATH until Claude Code restarts).')
    required = [r for r in rows if r[0] == "MISSING" and r[1] != SUB_SKILL]
    if user:
        print("\nFOR THE USER (say this in plain words):")
        for u in user:
            print("  - " + u)
    print("\nstatus:", "READY" if not required else "MISSING " + ", ".join(r[1] for r in required))
    return 0 if not required else 1


if __name__ == "__main__":
    sys.exit(main())
