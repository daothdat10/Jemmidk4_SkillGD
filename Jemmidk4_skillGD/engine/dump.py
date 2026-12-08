"""Stage 3: Il2CppInspectorRedux dump (class stubs + enums) and metadata string tables."""
import glob, os, struct, subprocess

from . import ROOT, log

SEARCH = [os.path.join(ROOT, "tools", "Il2CppInspectorRedux"), r"D:\SkillGD\unity-game-teardown\tools\Il2CppInspectorRedux",
          r"D:\SkillJemmidk4\jemmidk4-unity-extractor\tools\Il2CppInspectorRedux"]


def find_redux():
    for base in SEARCH:
        hits = glob.glob(os.path.join(base, "**", "Il2CppInspector.Redux.CLI.exe"), recursive=True)
        if hits:
            return hits[0]
    return None


def run_dump(info, out_dir, timeout=1500):
    cs = os.path.join(out_dir, "cs", "il2cpp.cs")
    if os.path.exists(cs) and os.path.getsize(cs) > 100000:
        log(f"Dùng lại dump cũ: {cs}"); return cs
    if not (info.get("metadata") and info.get("libil2cpp")):
        log("Không có global-metadata.dat / libil2cpp.so — bỏ qua dump IL2CPP."); return None
    if not str(info.get("metadata_status", "")).startswith("OK"):
        log("Metadata bị mã hoá — không dump được, dùng từ vựng khả dụng (blocker report)."); return None
    exe = find_redux()
    if not exe:
        log("Chưa có Il2CppInspectorRedux (tools/Il2CppInspectorRedux). Bỏ qua dump."); return None
    os.makedirs(out_dir, exist_ok=True)
    cmd = [exe, "process", info["libil2cpp"], info["metadata"], "-o", out_dir, "-s", "-d"]
    if info.get("unity_version"):
        cmd += ["--unity-version", info["unity_version"]]
    log("Dump IL2CPP: " + os.path.basename(exe) + " (có thể mất vài phút) …")
    import time, socket
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()   # Redux CLI also starts a web host: avoid port 5000 clashes
    env = dict(os.environ, ASPNETCORE_URLS=f"http://127.0.0.1:{port}", DOTNET_CLI_TELEMETRY_OPTOUT="1")
    p = None
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf8", errors="replace", env=env,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        t0 = time.time()
        for line in p.stdout:
            line = line.rstrip()
            if line and not line.startswith(("[", " ", "Generating")):
                log("  " + line[:140])
            if "Export finished" in line:
                break                                  # the CLI keeps serving after export; we are done
            if time.time() - t0 > timeout:
                log("  ! dump quá thời gian"); break
    except Exception as e:
        log(f"  ! không chạy được Redux: {e}")
    finally:
        if p and p.poll() is None:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
    return cs if os.path.exists(cs) else None


def metadata_literals(path):
    """String literals of global-metadata.dat (product ids, URLs, config keys …). Returns [] when unreadable."""
    try:
        b = open(path, "rb").read()
        if struct.unpack_from("<I", b, 0)[0] != 0xFAB11BAF:
            return []
        if struct.unpack_from("<i", b, 4)[0] >= 39:
            return _literals_v39(b)
        lit_off, lit_size, dat_off, dat_size = struct.unpack_from("<IIII", b, 8)
        if not (0 < lit_off < len(b) and 0 < dat_off < len(b) and lit_size % 8 == 0):
            return []
        out = []
        for i in range(lit_size // 8):
            ln, idx = struct.unpack_from("<II", b, lit_off + i * 8)
            if 0 < ln < 400 and idx + ln <= dat_size:
                s = b[dat_off + idx: dat_off + idx + ln].decode("utf8", "replace")
                out.append(s)
        return out
    except Exception:
        return []


def _literals_v39(b):
    """v39 (Unity 6.3+): header[2]=offset table position, header[3]=its byte size (u32 start offsets, cumulative, last = data size).
    The header no longer names the data block directly, so pick the header value where the slices decode as printable text."""
    # NOT SOLVED: the u32 table at header[2] splits the text mid-word (tested on Unity 6000.3 builds), so literal boundaries are unknown.
    # Returning [] is honest; garbage product ids / config keys would be worse. See summary blocker "metadata v39 literals".
    return []
    hdr = struct.unpack_from("<64I", b, 0)
    tab, size = hdr[2], hdr[3]
    n = size // 4
    if not (0 < tab < len(b) and n > 10):
        return []
    offs = struct.unpack_from(f"<{n}I", b, tab)
    if offs[0] != 0 or any(offs[i] > offs[i + 1] for i in range(0, min(n - 1, 400))):
        return []
    step = max(1, (n - 1) // 400)

    def score(d):
        ok = tot = 0
        for i in range(0, n - 1, step):
            s = b[d + offs[i]: d + offs[i + 1]]
            if s:
                tot += 1; ok += all(32 <= c < 127 for c in s)
        return ok / max(1, tot)

    cands = [h for h in set(hdr) if 0 < h < len(b) - offs[-1]]
    best = max(cands, key=score, default=None)
    if best is None or score(best) < 0.6:
        return []
    return [b[best + offs[i]: best + offs[i + 1]].decode("utf8", "replace") for i in range(n - 1) if 0 < offs[i + 1] - offs[i] < 400]


def metadata_identifiers(path, minlen=4):
    """Identifier-like NUL-terminated strings (class / method / field names) — fallback when no dump."""
    import re
    try:
        b = open(path, "rb").read()
    except OSError:
        return []
    return sorted({m.decode("ascii") for m in re.findall(rb"[A-Za-z_][A-Za-z0-9_.`<>]{%d,60}(?=\x00)" % (minlen - 1), b)})
