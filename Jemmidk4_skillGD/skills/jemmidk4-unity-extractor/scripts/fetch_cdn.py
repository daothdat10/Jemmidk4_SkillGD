#!/usr/bin/env python3
"""
Fetch remote Addressables bundles a build declares but does not ship.

Most live mobile games put a playable sampler in the APK and stream the rest. The catalog names
every bundle, so once you have the CDN base you can pull the ones missing locally and take board
coverage from "the first 30 levels" to 100%.

THIS TOOL TOUCHES THE PUBLISHER'S SERVERS. It refuses to download without --confirm, which the
user has to ask for. Default behaviour is a dry run that prints exactly what would be fetched.

Typical use:
    fetch_cdn.py --catalog <extracted>/assets/aa/catalog.bin \
                 --settings <extracted>/assets/aa/settings.json \
                 --local <extracted>/assets/aa/Android/release \
                 --out <dir>/cdn_bundles
    # read the plan, get the user's go-ahead, then re-run with --confirm

Notes that cost real time if you get them wrong:
  * catalog.bin strings are LENGTH-PREFIXED (uint32 + raw bytes), not NUL-terminated. A naive
    "printable run followed by \\0" scan silently drops ~18% of entries, which quietly
    under-counts your coverage denominator. --dump-strings uses the correct framing.
  * The CDN host lives in settings.json (m_CatalogLocations[].m_InternalId) and usually also as a
    bare string in catalog.bin. The path is almost always <host>/<BuildTarget>/<profile>/<bundle>.
"""
import argparse, json, os, re, struct, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "UnityPlayer/2022.3 (UnityWebRequest/1.0, libcurl/8.5.0)"}


def catalog_strings(path):
    """Every length-prefixed ASCII string in an Addressables binary catalog."""
    d = open(path, "rb").read()
    n = len(d)
    out, i = [], 0
    while i < n - 4:
        (L,) = struct.unpack_from("<I", d, i)
        if 1 <= L <= 4096 and i + 4 + L <= n:
            b = d[i + 4:i + 4 + L]
            if all(32 <= c < 127 for c in b):
                out.append(b.decode())
                i += 4 + L
                continue
        i += 1
    return out


def find_base_url(settings_json, strings):
    """CDN base for remote bundles: prefer settings.json, fall back to a bare host in the catalog."""
    if settings_json and os.path.exists(settings_json):
        try:
            s = json.load(open(settings_json, encoding="utf-8"))
            for loc in s.get("m_CatalogLocations", []):
                iid = loc.get("m_InternalId", "")
                if iid.startswith("http"):
                    return iid.rsplit("/", 1)[0] + "/"
        except Exception as e:
            print(f"  (settings.json unreadable: {e})")
    for s in strings:
        if re.fullmatch(r"[a-z0-9.\-]+\.[a-z]{2,}", s) and ("cdn" in s or "content" in s or "assets" in s):
            return f"https://{s}/"
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--catalog", required=True, help="path to catalog.bin")
    ap.add_argument("--settings", help="path to aa/settings.json (gives the CDN base)")
    ap.add_argument("--local", action="append", default=[],
                    help="directory of bundles already on disk; repeatable. Skipped from the fetch.")
    ap.add_argument("--out", required=True)
    ap.add_argument("--base-url", help="override the CDN base, e.g. https://cdn.x.com/Android/release/")
    ap.add_argument("--filter", help="only bundles whose name matches this regex")
    ap.add_argument("--limit", type=int, help="stop after N bundles (use for a smoke test)")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--confirm", action="store_true",
                    help="actually download. Without it this is a dry run.")
    ap.add_argument("--dump-strings", help="write every catalog string to this JSON and exit")
    a = ap.parse_args()

    strings = catalog_strings(a.catalog)
    print(f"catalog strings (length-prefixed framing): {len(strings)}")
    if a.dump_strings:
        json.dump(sorted(set(strings)), open(a.dump_strings, "w"), indent=0)
        print("wrote", a.dump_strings)
        return

    bundles = sorted({s for s in strings if s.endswith(".bundle")})
    print(f"bundle strings in catalog            : {len(bundles)}")

    # Addressables lists most bundles twice: the descriptive filename
    # "<group>_assets_all_<md5>.bundle" and a bare "<md5>.bundle" alias. Same content - fetching
    # both doubles the traffic for nothing. Keep the descriptive form wherever a hash has one.
    named_hashes = {m.group(1) for b in bundles
                    if (m := re.search(r"([0-9a-f]{32})\.bundle$", b)) and not re.fullmatch(r"[0-9a-f]{32}\.bundle", b)}
    aliases = [b for b in bundles if re.fullmatch(r"[0-9a-f]{32}\.bundle", b) and b[:32] in named_hashes]
    if aliases:
        bundles = [b for b in bundles if b not in set(aliases)]
        print(f"  dropped {len(aliases)} bare-hash aliases of named bundles")
    print(f"distinct bundles                     : {len(bundles)}")

    local = set()
    for d in a.local:
        if os.path.isdir(d):
            local |= set(os.listdir(d))
    print(f"already present locally              : {sum(1 for b in bundles if b in local)}")

    todo = [b for b in bundles if b not in local]
    if a.filter:
        rx = re.compile(a.filter)
        todo = [b for b in todo if rx.search(b)]
        print(f"after --filter {a.filter!r}              : {len(todo)}")
    if a.limit:
        todo = todo[:a.limit]

    base = a.base_url or find_base_url(a.settings, strings)
    if not base:
        sys.exit("could not determine the CDN base URL - pass --base-url "
                 "(look at aa/settings.json m_CatalogLocations, or the http strings in the catalog)")
    print(f"CDN base                             : {base}")
    print(f"to fetch                             : {len(todo)}")

    if not todo:
        print("nothing to do.")
        return

    if not a.confirm:
        print("\n-- DRY RUN --")
        for b in todo[:12]:
            print("   ", base + b)
        if len(todo) > 12:
            print(f"    ... and {len(todo)-12} more")
        print("\nThis downloads from the publisher's servers. Ask the user before re-running")
        print("with --confirm; their answer is the authorization, not your own judgement.")
        return

    os.makedirs(a.out, exist_ok=True)
    todo = [b for b in todo
            if not (os.path.exists(os.path.join(a.out, b)) and os.path.getsize(os.path.join(a.out, b)) > 1024)]
    print(f"resuming, {len(todo)} still missing\n")
    done, got, fails = [0], [0], []

    def fetch(name):
        dst = os.path.join(a.out, name)
        for attempt in range(3):
            try:
                req = urllib.request.Request(base + name, headers=UA)
                with urllib.request.urlopen(req, timeout=60) as r:
                    data = r.read()
                if not data.startswith((b"UnityFS", b"UnityWeb", b"UnityRaw")):
                    raise ValueError(f"not a Unity bundle (starts {data[:8]!r}) - "
                                     "may be encrypted; try bundles.py --decrypt auto after")
                open(dst, "wb").write(data)
                done[0] += 1
                got[0] += len(data)
                if done[0] % 100 == 0:
                    print(f"  {done[0]}/{len(todo)}  {got[0]/1048576:.0f} MB", flush=True)
                return
            except Exception as e:
                if attempt == 2:
                    fails.append((name, f"{type(e).__name__}: {e}"))
                else:
                    time.sleep(1.5 * (attempt + 1))

    t0 = time.time()
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        list(ex.map(fetch, todo))
    print(f"\nfetched {done[0]} bundles ({got[0]/1048576:.0f} MB) in {time.time()-t0:.0f}s")
    print(f"failures: {len(fails)}")
    for n, e in fails[:40]:
        print("   ", n, e)
    if fails:
        json.dump(fails, open(os.path.join(a.out, "_failures.json"), "w"), indent=1)
    print(f"\nnext: decode these exactly like APK bundles - pass BOTH this directory and the APK's "
          f"bundle directory, so the *monoscripts* bundle is in the same UnityPy Environment "
          f"(without it every MonoBehaviour read fails with 'File cab-... not found').")


if __name__ == "__main__":
    main()
