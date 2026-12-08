#!/usr/bin/env python3
"""Sniff the structure of a raw Unity MonoBehaviour blob when no type tree is available.

    py -3 sniff.py <object.bin> [--ints 200] [--compare other.bin ...]

Prints:
  1. header: m_GameObject PPtr, m_Enabled, m_Script PPtr, m_Name, and the offset where the class's own fields start
  2. a float-aware dump of the following ints (offset, int, float, note) so you can see counts, Vector3s, PPtrs
  3. every [SerializeReference] registry entry (version 2 block: rid, class, namespace, assembly, payload size)
  4. with --compare: the field-start dump of several objects side by side, to spot which slots vary per object

Reading rules (details in reference/serialization.md): everything is little-endian, 4-byte aligned;
string = int32 length + utf8 + pad to 4; List<T> = int32 count + elements; PPtr = int32 fileID + int64 pathID;
Vector3Int = 3 ints; Vector3 = 3 floats; bool = 1 byte padded to 4 unless followed by more bools; enum = int32.
"""
import argparse, struct


def f32(v): return struct.unpack("<f", struct.pack("<i", v))[0]


def looks_float(v):
    if v == 0: return False
    f = f32(v); return abs(v) >= 1000000 and (1e-4 <= abs(f) <= 1e6)


def read_str(b, p):
    n = struct.unpack_from("<i", b, p)[0]
    if not (0 <= n <= 4096): return None, p
    s = b[p + 4:p + 4 + n]
    try: s = s.decode("utf8")
    except UnicodeDecodeError: return None, p
    return s, (p + 4 + n + 3) & ~3


def header(b):
    fid, pid = struct.unpack_from("<iq", b, 0); en = b[12]; sfid, spid = struct.unpack_from("<iq", b, 16)
    name, p = read_str(b, 28)
    return dict(gameobject=(fid, pid), enabled=en, script=(sfid, spid), name=name, fields_start=p)


def dump_ints(b, start, count):
    n = min(count, (len(b) - start) // 4)
    vals = struct.unpack_from("<" + "i" * n, b, start)
    for i in range(0, n, 8):
        cells = []
        for j, v in enumerate(vals[i:i + 8]):
            if v == 0: cells.append("0".rjust(11))
            elif looks_float(v): cells.append(f"{f32(v):.4g}f".rjust(11))
            elif -100000 < v < 100000: cells.append(str(v).rjust(11))
            else: cells.append(f"{v:#x}".rjust(11))
        print(f"{start + 4 * i:06x}: " + " ".join(cells))


def registry(b):
    """Find SerializeReference registry: int32 version(=2), int32 count, then per entry rid(int64), class, ns, asm strings, data."""
    out = []
    p = 0
    while True:
        p = b.find(b"\x02\x00\x00\x00", p)
        if p < 0 or p + 24 > len(b): break
        cnt = struct.unpack_from("<i", b, p + 4)[0]
        if 1 <= cnt <= 5000:
            q = p + 8; ents = []
            for _ in range(cnt):
                if q + 12 > len(b): break
                ridpos = q; rid = struct.unpack_from("<q", b, q)[0]; cls, q2 = read_str(b, q + 8)
                if not cls or not cls.replace("_", "").replace("`", "").isalnum(): break
                ns, q3 = read_str(b, q2); asm, q4 = read_str(b, q3)
                if ns is None or asm is None: break
                ents.append([rid, cls, ns, asm, q4, ridpos])
                # payload length is unknown here (no type tree): find the next entry by scanning for the class string again
                nxt = b.find((struct.pack("<i", len(cls.encode())) + cls.encode()), q4)
                q = nxt - 8 if nxt > 0 else len(b)
            if len(ents) == cnt:
                res = []
                for i, e in enumerate(ents):
                    end = ents[i + 1][5] if i + 1 < len(ents) else len(b)
                    res.append((e[0], e[1], e[2], e[3], e[4], end - e[4]))
                out.append((p, cnt, res)); p = len(b); continue
        p += 4
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("file"); ap.add_argument("--ints", type=int, default=160); ap.add_argument("--compare", nargs="*", default=[])
    a = ap.parse_args(); b = open(a.file, "rb").read()
    h = header(b); print(f"size {len(b)} bytes | name {h['name']!r} | script PPtr {h['script']} | fields start at {h['fields_start']:#x}")
    print("   (script PPtr = fileID, pathID: look the object up in mb_index.json from inventory.py to get the class name;"
          " fileID 0 = same .assets file, N = assets_file.externals[N-1])")
    print("\n== fields (int | float | hex) =="); dump_ints(b, h["fields_start"], a.ints)
    regs = registry(b)
    if regs:
        print("\n== SerializeReference registries ==")
        for p, cnt, ents in regs:
            print(f"at {p:#x}: version 2, {cnt} entries")
            for rid, cls, ns, asm, dstart, size in ents[:12]:
                print(f"   rid {rid:<6} {ns}.{cls} ({asm})  payload @ {dstart:#x}, ~{size} bytes")
            if cnt > 12: print(f"   ... {cnt - 12} more")
    if a.compare:
        print("\n== compare first 30 field ints across objects ==")
        for f in [a.file] + a.compare:
            bb = open(f, "rb").read(); hh = header(bb); n = min(30, (len(bb) - hh["fields_start"]) // 4)
            vals = struct.unpack_from("<" + "i" * n, bb, hh["fields_start"])
            print(f"{(hh['name'] or f)[:18]:18s}", [f"{f32(v):.3g}f" if looks_float(v) else v for v in vals])
    print("\nnext: guess the field list from the Il2Cpp stubs (reference/il2cpp.md) or from value patterns; validate with an invariant that must hold on every object.")


if __name__ == "__main__":
    main()
