#!/usr/bin/env python3
"""Disassemble IL2CPP methods by name with call targets resolved to C# method names.

    py -3 disasm.py --cs <dump>/cs/il2cpp.cs --so <lib/arm64-v8a/libil2cpp.so> BlasterController.TryFindTarget GridManager.Raycast
    py -3 disasm.py --cs ... --so ... --range 0x01FF87DC-0x01FF8B68:ShootingCoroutine.MoveNext
    py -3 disasm.py ... --calls-only          # only bl/blr/cmp/float ops -> the algorithm skeleton in 40 lines

Needs the C# stub file written by Il2CppInspectorRedux (-s) where each method line ends in
`// 0xSTART-0xEND`, plus the arm64 libil2cpp.so from the split APK.   uv pip install capstone pyelftools

How to read the output (see reference/il2cpp.md):
  bl  #addr ; -> Class.Method          direct call
  blr xN  after  ldr xN,[x8,#0x1d8]    virtual call; slot offset / 16 = index in the vtable (declaration order)
  adrp/ldr of a type-info slot followed by a class check = `is SomeType`
  fmul/fadd/fcmp sequences = the arithmetic (distance, thresholds); scvtf = int->float (grid cells)
"""
import argparse, bisect, os, re, sys
from elftools.elf.elffile import ELFFile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM


def index_methods(cs_path):
    addr = {}; ranges = {}; cls = None; outer = None
    for l in open(cs_path, encoding="utf8", errors="replace"):
        m = re.search(r"^\t(?:public|internal|private|protected)?\s*(?:abstract |sealed |static |readonly |partial )*(?:class|struct|interface|enum)\s+(\w+)", l)
        if m: cls = outer = m.group(1); continue
        m = re.search(r"^\t\t(?:public|internal|private|protected)?\s*(?:abstract |sealed |static |readonly |partial )*(?:class|struct)\s+(\w+)", l)
        if m: cls = m.group(1); continue      # nested class: methods below belong to it until its closing brace
        if l.rstrip("\r\n") == "\t\t}": cls = outer; continue
        for m in re.finditer(r"(\w+)\s*\([^;]*\);\s*// 0x([0-9A-Fa-f]+)-0x([0-9A-Fa-f]+)", l):
            n = f"{cls}.{m.group(1)}"; a, b = int(m.group(2), 16), int(m.group(3), 16); addr[a] = n; ranges.setdefault(n, (a, b))
        for m in re.finditer(r"(\w+)\s*\{[^}]*\}\s*// 0x([0-9A-Fa-f]+)-0x([0-9A-Fa-f]+)(?:\s+0x([0-9A-Fa-f]+)-0x([0-9A-Fa-f]+))?", l):
            a = int(m.group(2), 16); addr[a] = f"{cls}.get_{m.group(1)}"; ranges.setdefault(f"{cls}.get_{m.group(1)}", (a, int(m.group(3), 16)))
            if m.group(4): a2 = int(m.group(4), 16); addr[a2] = f"{cls}.set_{m.group(1)}"; ranges.setdefault(f"{cls}.set_{m.group(1)}", (a2, int(m.group(5), 16)))
    return addr, ranges


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--cs", required=True); ap.add_argument("--so", required=True)
    ap.add_argument("methods", nargs="*"); ap.add_argument("--range", action="append", default=[], help="0xSTART-0xEND:label")
    ap.add_argument("--calls-only", action="store_true"); ap.add_argument("--find", help="list method names matching this regex and exit")
    a = ap.parse_args()
    addr, ranges = index_methods(a.cs); keys = sorted(addr)
    if a.find:
        rx = re.compile(a.find, re.I); print("\n".join(f"{n}  {s:#x}-{e:#x}" for n, (s, e) in ranges.items() if rx.search(n))); return

    def name(x):
        i = bisect.bisect_right(keys, x) - 1
        if i < 0: return hex(x)
        k = keys[i]
        if x - k > 0x1000: return f"{x:#x} (no stub nearby: il2cpp runtime / generic helper)"
        return addr[k] + ("" if k == x else f"+{x - k:#x}")

    f = open(a.so, "rb"); elf = ELFFile(f)
    segs = [(s["p_vaddr"], s["p_offset"], s["p_filesz"]) for s in elf.iter_segments() if s["p_type"] == "PT_LOAD"]

    def read(rva, n):
        for va, off, sz in segs:
            if va <= rva < va + sz: f.seek(off + rva - va); return f.read(n)
        sys.exit(f"rva {rva:#x} not in a PT_LOAD segment")

    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    jobs = [(ranges[m], m) for m in a.methods if m in ranges]
    for m in a.methods:
        if m not in ranges:
            near = [k for k in ranges if k.lower().endswith(m.split(".")[-1].lower())][:8]
            print(f"NOT FOUND {m}; similar: {near}")
    for r in a.range:
        se, _, label = r.partition(":"); s, e = se.split("-"); jobs.append(((int(s, 16), int(e, 16)), label or se))
    for (s, e), label in jobs:
        print(f"\n#### {label}  {s:#x}-{e:#x} ({e - s} bytes)")
        for ins in md.disasm(read(s, e - s), s):
            if ins.mnemonic == "nop": continue
            line = f"{ins.address:#x}: {ins.mnemonic:6s} {ins.op_str}"
            if ins.mnemonic in ("bl", "b") and ins.op_str.startswith("#"):
                line += f"    ; -> {name(int(ins.op_str[1:], 16))}"
            if a.calls_only:
                keep = (ins.mnemonic in ("bl", "blr", "b", "ret", "cbz", "cbnz", "tbz", "tbnz")
                        or ins.mnemonic.startswith(("b.", "fcmp", "fmul", "fdiv", "fadd", "fsub", "scvtf", "cmp", "ccmp", "csel", "fcsel"))
                        or (ins.mnemonic in ("ldr", "ldp") and ins.op_str.startswith("x9,") and "[x8, #0x" in ins.op_str)   # vtable slot load before blr
                        or (ins.mnemonic in ("ldr", "ldrb", "ldrh", "str") and re.search(r"\[x\d+, #0x[0-9a-f]{2,3}\]$", ins.op_str) and not ins.op_str.startswith(("x9,", "x8,"))))  # field access
                if not keep: continue
            print(line)


if __name__ == "__main__":
    main()
