"""Stage 1: APK / XAPK / APKS / folder -> extracted tree + manifest facts + engine / SDK detection."""
import json, os, re, shutil, struct, zipfile

from . import log

ENGINE_SIGNS = [  # (engine, lib or path fragment)
    ("Unity", "libunity.so"), ("Unreal", "libUE4.so"), ("Unreal", "libUnreal.so"), ("Godot", "libgodot_android.so"),
    ("Cocos2d-x", "libcocos2dcpp.so"), ("Cocos2d-x", "libcocos.so"), ("Cocos Creator", "assets/main/index"),
    ("libGDX", "libgdx.so"), ("Flutter", "libflutter.so"), ("React Native", "index.android.bundle"),
    ("Defold", "libdmengine.so"), ("Construct", "c3runtime"), ("GameMaker", "libyoyo.so"), ("Solar2D", "libcorona.so"),
]
SDK_SIGNS = {  # name: bytes found in classes*.dex / manifest
    "AppLovin MAX": b"com/applovin", "Google AdMob": b"com/google/android/gms/ads", "IronSource": b"com/ironsource",
    "Unity Ads": b"com/unity3d/ads", "Meta Audience Network": b"com/facebook/ads", "Facebook SDK": b"com/facebook/FacebookSdk",
    "Mintegral": b"com/mbridge", "Pangle (TikTok)": b"com/bytedance/sdk/openadsdk", "Liftoff / Vungle": b"com/vungle",
    "InMobi": b"com/inmobi", "Chartboost": b"com/chartboost", "BidMachine": b"io/bidmachine", "Fyber / DT": b"com/fyber",
    "Firebase Analytics": b"com/google/firebase/analytics", "Firebase Remote Config": b"com/google/firebase/remoteconfig",
    "Firebase Crashlytics": b"com/google/firebase/crashlytics", "Adjust": b"com/adjust/sdk", "AppsFlyer": b"com/appsflyer",
    "Singular": b"com/singular", "Tenjin": b"com/tenjin", "GameAnalytics": b"com/gameanalytics", "Unity IAP": b"com/unity/purchasing",
    "Google Play Billing": b"com/android/billingclient", "Google UMP (consent)": b"com/google/android/ump",
    "Unity Analytics": b"com/unity3d/services/analytics", "libGDX": b"com/badlogic/gdx", "Cocos": b"org/cocos2dx",
}
UNITY_MARKERS = ("libunity.so", "libil2cpp.so", "global-metadata.dat", "UnityFS", "bin/Data/")


# ------------------------------------------------------------------ binary AndroidManifest
def _u16(b, p): return struct.unpack_from("<H", b, p)[0]
def _u32(b, p): return struct.unpack_from("<I", b, p)[0]


def _pool(b, pos):
    n, _ns, flags, sstart = struct.unpack_from("<IIII", b, pos + 8)
    utf8 = bool(flags & 0x100)
    offs = struct.unpack_from(f"<{n}I", b, pos + 28)
    base = pos + sstart
    out = []
    for o in offs:
        p = base + o
        try:
            if utf8:
                l = b[p]; p += 2 if l & 0x80 else 1
                bl = b[p]; p += 1
                if bl & 0x80:
                    bl = ((bl & 0x7F) << 8) | b[p]; p += 1
                out.append(b[p:p + bl].decode("utf8", "replace"))
            else:
                l = _u16(b, p); p += 2
                if l & 0x8000:
                    l = ((l & 0x7FFF) << 16) | _u16(b, p); p += 2
                out.append(b[p:p + l * 2].decode("utf-16le", "replace"))
        except Exception:
            out.append("")
    return out


def parse_manifest(b):
    """{package, versionName, versionCode, permissions[], components{activity:[],...}, meta{name:value}}"""
    info = dict(package="", versionName="", versionCode="", permissions=[], activities=[], services=[], meta={}, minSdk="", targetSdk="")
    try:
        pos = _u16(b, 2); strings = []
        while pos + 8 <= len(b):
            t, hs, sz = struct.unpack_from("<HHI", b, pos)
            if sz <= 0: break
            if t == 0x0001:
                strings = _pool(b, pos)
            elif t == 0x0102:
                name_i = _u32(b, pos + 20)
                astart, asize, acount = struct.unpack_from("<HHH", b, pos + 24)
                tag = strings[name_i] if name_i < len(strings) else ""
                attrs = {}
                for i in range(acount):
                    ap = pos + 16 + astart + i * 20
                    _ns, an, raw, _sz, _r0, dt, data = struct.unpack_from("<IIIHBBI", b, ap)
                    k = strings[an] if an < len(strings) else ""
                    if dt == 3: v = strings[raw] if raw < len(strings) else ""
                    elif dt == 0x12: v = bool(data)
                    else: v = data
                    attrs[k] = v
                if tag == "manifest":
                    info["package"] = attrs.get("package", ""); info["versionName"] = str(attrs.get("versionName", ""))
                    info["versionCode"] = str(attrs.get("versionCode", ""))
                elif tag == "uses-sdk":
                    info["minSdk"] = str(attrs.get("minSdkVersion", "")); info["targetSdk"] = str(attrs.get("targetSdkVersion", ""))
                elif tag == "uses-permission": info["permissions"].append(str(attrs.get("name", "")))
                elif tag == "activity": info["activities"].append(str(attrs.get("name", "")))
                elif tag == "service": info["services"].append(str(attrs.get("name", "")))
                elif tag == "meta-data": info["meta"][str(attrs.get("name", ""))] = str(attrs.get("value", attrs.get("resource", "")))
            pos += sz
    except Exception as e:
        info["error"] = str(e)
    return info


# ------------------------------------------------------------------ input collection
def collect_apks(inputs, work):
    """Return list of .apk paths from files/folders; XAPK / APKS / ZIP bundles are opened and their inner apks copied out."""
    apk_dir = os.path.join(work, "apk"); os.makedirs(apk_dir, exist_ok=True)
    out, extras = [], []

    def add_apk(src, name=None):
        dst = os.path.join(apk_dir, name or os.path.basename(src))
        if os.path.abspath(src) != os.path.abspath(dst):
            shutil.copy2(src, dst)
        out.append(dst)

    def handle(p):
        if os.path.isdir(p):
            for r, _, fs in os.walk(p):
                for f in sorted(fs):
                    if f.lower().endswith((".apk", ".xapk", ".apks", ".zip")):
                        handle(os.path.join(r, f))
            return
        low = p.lower()
        if low.endswith(".apk"):
            add_apk(p)
        elif low.endswith((".xapk", ".apks", ".zip", ".apkm")):
            with zipfile.ZipFile(p) as z:
                names = z.namelist()
                inner = [n for n in names if n.lower().endswith(".apk")]
                for n in inner:
                    dst = os.path.join(apk_dir, os.path.basename(n))
                    with z.open(n) as s, open(dst, "wb") as d:
                        shutil.copyfileobj(s, d)
                    out.append(dst)
                obb = [n for n in names if n.lower().endswith(".obb")]
                for n in obb:
                    dst = os.path.join(work, "obb", os.path.basename(n)); os.makedirs(os.path.dirname(dst), exist_ok=True)
                    with z.open(n) as s, open(dst, "wb") as d:
                        shutil.copyfileobj(s, d)
                    extras.append(dst)
                if not inner:
                    log(f"  ! {os.path.basename(p)}: không thấy .apk bên trong")
        elif low.endswith(".obb"):
            extras.append(p)
        else:
            log(f"  ! bỏ qua {p} (không phải APK/XAPK/APKS)")

    for p in inputs:
        handle(p)
    seen, uniq = set(), []
    for a in out:
        if a not in seen:
            seen.add(a); uniq.append(a)
    return uniq, extras


def want_member(n):
    if n == "AndroidManifest.xml" or n.startswith("assets/"):
        return True
    if n.startswith("lib/"):
        base = os.path.basename(n)
        return base in ("libil2cpp.so",)
    return False


def unpack(inputs, work):
    ext = os.path.join(work, "extracted"); os.makedirs(ext, exist_ok=True)
    apks, extras = collect_apks(inputs, work)
    if not apks:
        raise SystemExit("Không tìm thấy file .apk nào để phân tích.")
    log(f"APK ({len(apks)}): " + ", ".join(os.path.basename(a) for a in apks))
    all_names, sdk_hits, manifests, libs = set(), set(), [], set()
    for apk in apks:
        with zipfile.ZipFile(apk) as z:
            names = z.namelist(); all_names.update(names)
            for n in names:
                if n.startswith("lib/"): libs.add(n)
            members = [n for n in names if want_member(n) and not n.endswith("/")]
            # prefer arm64 libil2cpp; skip other ABIs
            have64 = any("arm64-v8a/libil2cpp.so" in n for n in names)
            members = [n for n in members if not (n.endswith("libil2cpp.so") and have64 and "arm64-v8a" not in n)]
            log(f"  {os.path.basename(apk)}: {len(members)} file cần thiết / {len(names)}")
            for n in members:
                if n == "AndroidManifest.xml":
                    mb = z.read(n); manifests.append((apk, parse_manifest(mb)))
                    sdk_hits |= {k for k, sig in SDK_SIGNS.items() if sig in mb}
                    continue
                dst = os.path.join(ext, n.replace("/", os.sep))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with z.open(n) as s, open(dst, "wb") as d:
                    shutil.copyfileobj(s, d)
            for n in names:
                if re.fullmatch(r"classes\d*\.dex", n):
                    data = z.read(n)
                    sdk_hits |= {k for k, sig in SDK_SIGNS.items() if sig in data}
    # join Unity .splitN pieces
    for root, _, files in os.walk(ext):
        bases = sorted({re.sub(r"\.split\d+$", "", f) for f in files if re.search(r"\.split\d+$", f)})
        for b in bases:
            parts = sorted([f for f in files if re.fullmatch(re.escape(b) + r"\.split\d+", f)], key=lambda f: int(f.rsplit("split", 1)[1]))
            with open(os.path.join(root, b), "wb") as out:
                for p in parts:
                    with open(os.path.join(root, p), "rb") as i: shutil.copyfileobj(i, out)
                    os.remove(os.path.join(root, p))
            log(f"  nối {b} từ {len(parts)} mảnh")
    # base manifest = the one with a package + versionName
    man = next((m for _, m in manifests if m.get("package") and m.get("versionName")), manifests[0][1] if manifests else {})
    low = {n.lower() for n in all_names}
    libnames = {os.path.basename(n) for n in libs}
    engine = "Native / không rõ"
    for eng, sign in ENGINE_SIGNS:
        if sign in libnames or any(sign.lower() in n for n in low):
            engine = eng; break
    if engine == "Native / không rõ" and any("bin/data/" in n for n in low):
        engine = "Unity"
    il2cpp = ("libil2cpp.so" in libnames) or any(n.endswith("global-metadata.dat") for n in all_names)
    info = dict(package=man.get("package", ""), version=man.get("versionName", ""), version_code=man.get("versionCode", ""),
                min_sdk=man.get("minSdk", ""), target_sdk=man.get("targetSdk", ""), engine=engine,
                scripting="IL2CPP" if il2cpp else ("Mono" if engine == "Unity" else ""),
                abis=sorted({n.split("/")[1] for n in libs if n.count("/") >= 2}), sdks=sorted(sdk_hits),
                permissions=man.get("permissions", []), meta=man.get("meta", {}), activities=man.get("activities", [])[:40],
                apks=[os.path.basename(a) for a in apks], obb=[os.path.basename(e) for e in extras],
                asset_files=sum(1 for n in all_names if n.startswith("assets/") and not n.endswith("/")))
    data_dir = None
    for root, dirs, files in os.walk(ext):
        if os.path.basename(root) == "Data" and os.path.basename(os.path.dirname(root)) == "bin":
            data_dir = root; break
    info["unity_data_dir"] = data_dir
    meta = next((os.path.join(r, "global-metadata.dat") for r, _, fs in os.walk(ext) if "global-metadata.dat" in fs), None)
    so = next((os.path.join(r, "libil2cpp.so") for r, _, fs in os.walk(ext) if "libil2cpp.so" in fs), None)
    info["metadata"], info["libil2cpp"] = meta, so
    info["metadata_status"] = metadata_status(meta)
    json.dump(info, open(os.path.join(work, "app_info.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log(f"Package: {info['package']}  ·  v{info['version']} ({info['version_code']})  ·  Engine: {engine} {info['scripting']}")
    log(f"SDK phát hiện: {', '.join(info['sdks']) or 'không thấy'}")
    log(f"Metadata: {info['metadata_status']}")
    return info


def metadata_status(path):
    if not path or not os.path.exists(path):
        return "không có"
    b = open(path, "rb").read(16)
    if len(b) < 8 or struct.unpack_from("<I", b, 0)[0] != 0xFAB11BAF:
        return "BỊ MÃ HOÁ / bảo vệ (không có magic FAB11BAF)"
    return f"OK (version {struct.unpack_from('<i', b, 4)[0]})"
