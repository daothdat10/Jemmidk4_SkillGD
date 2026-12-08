# Recovering names and logic from an IL2CPP build

Inputs: `assets/bin/Data/Managed/Metadata/global-metadata.dat` (names) and `lib/arm64-v8a/libil2cpp.so`
(code). Both come out of `pull_apk.py`.

## Step −1 · is the metadata readable at all?

`pull_apk.py` prints a protection check. A real `global-metadata.dat` starts with `AF 1B B1 FA`
(magic `0xFAB11BAF`) followed by the int32 version. Anything else (`HTPX`, zeros, random bytes, entropy
near 8 bits/byte) means the publisher encrypts metadata at rest and `libil2cpp.so` decrypts it in memory.
Then `strs.py` returns noise and no dumper works on the file. Options, in order:

1. Say so in the report immediately (a **blocker report** is a valid deliverable) and continue with what
   is readable: bundle/prefab names, TextAssets, `AndroidManifest`, SDK list, level-pack sizes.
2. If the user can enable root on the emulator (BlueStacks: Settings → Advanced → Android Debug Bridge +
   root), the decrypted metadata can be dumped from the running process (`/proc/<pid>/maps` + `mem`,
   search for the magic; Il2CppDumper accepts a memory-dumped metadata). Offer this as the next step; do
   not attempt it without the user's go-ahead.
3. Do not brute-force AES or patch the binary; that is outside this skill's scope.

The same check applies to level packs: high-entropy blobs with no `UnityFS` header and no XOR key that
reproduces one are encrypted content (see content-systems.md).

## Step 0 · vocabulary without any tool

`scripts/strs.py global-metadata.dat "level|target|grid"` lists every type, method, field and parameter
name containing the words. Works on every metadata version. Use it to learn what systems exist
(`FindVisibleGridCellsJob`, `SolutionColumns`, `RemoteSolverClient`) and to choose search terms. It does
not tell you which class a name belongs to. On games bundling many ad/analytics SDKs the hits are
noisy; once `il2cpp.cs` exists, `grep -n "class .*Blaster" il2cpp.cs` is faster and names the owning class.

## Step 1 · dump class stubs and dummy DLLs

| Tool | Handles | Output |
|---|---|---|
| Il2CppDumper 6.7.x | metadata ≤ v31 (Unity ≤ 6.0/6.2) | `dump.cs`, `DummyDll/`, `script.json` |
| **Il2CppInspectorRedux** (LukeFZ, GitHub releases, `Il2CppInspectorRedux.CLI-win-x64.zip`) | v39 too (Unity 6.3+) | `cs/il2cpp.cs`, `dll/` |

Check the version first: bytes 4–8 of `global-metadata.dat` are the int32 version
(`py -3 -c "import struct;print(struct.unpack('<i',open('global-metadata.dat','rb').read(8)[4:])[0])"`).
"Metadata file supplied is not a supported version[39]" from Il2CppDumper means use Redux.

Redux command (single line, absolute paths; the exe path is in `<skill>/tools/manifest.json` → `redux`):

```
<skill>/tools/Il2CppInspectorRedux/.../Il2CppInspector.Redux.CLI.exe process <libil2cpp.so> <global-metadata.dat> -o <out>/dump -s -d --unity-version <6000.x.yf1>
```

**The Claude Code permission classifier blocks the assistant from executing a downloaded binary
("Code from External").** Do not try to route around it. Print the full command and ask the user to run
it with the `!` prefix in their prompt; continue with Step 0 and the hand parser meanwhile.

## Step 2 · read the stubs

`il2cpp.cs` is one file (~12 MB). Fields appear in declaration order with byte offsets; each method line
ends with `// 0xSTART-0xEND` (its RVA range). Grep for `class Foo ` to find a type, then read until
`// Methods`. Enums list their values. Nested compiler classes (`<Foo>d__12`, `<>c`) hold coroutine
state machines and lambdas: `MoveNext` of `_ShootingCoroutine_d__131` is the coroutine body.

Serialized field list for the hand parser = the `public`/`[SerializeField]` instance fields of the class
in that order, minus the unserializable ones (see serialization.md §3).

## Step 3 · disassemble the interesting methods

```
py -3 scripts/disasm.py --cs dump/cs/il2cpp.cs --so lib/arm64-v8a/libil2cpp.so --find "TryFindTarget|Raycast"
py -3 scripts/disasm.py --cs ... --so ... BlasterController.TryFindTarget --calls-only
```

`--calls-only` keeps calls, compares, branches, float math and field loads. It shows *that* a compare
happens, not what it gates: for every `cmp`/`fcmp` you intend to describe, read the following `b.xx`
target in the full disassembly to learn whether it is an early accept, a skip, or the loop edge.

Reading arm64 IL2CPP output:

- `bl #addr ; -> Class.Method` is a direct call; Unity engine calls resolve to names like
  `Transform.InverseTransformPoint`, `Camera.ViewportToWorldPoint`, `JobHandle.Complete`.
- `ldr x9,[x8,#0x1d8]` … `blr x9` is a virtual call. Slot size is 16 bytes; slots follow the declaration
  order of virtual/abstract members in the class hierarchy. Find one known slot (a getter called where the
  stub tells you) and count forward: 0x198 IsTargetable, 0x1a8 next virtual, 0x1b8 next …
- `adrp xN` + `ldr xN,[xN,#off]` + `ldr w,[x,#0xe4]; cbnz` is IL2CPP type-init boilerplate; ignore.
- `ldrb w,[x,#0x130]` + `ldr [x,#0xc8]` + compare against a type pointer is an `is SomeType` check.
- Instance fields sit at the offsets printed in the stubs (`// 0x160`); `ldr w8,[x20,#0x160]` reads
  that field of `this`.
- Floats: `scvtf` converts an int (a grid cell) to float; `fmul/fadd` triplets are dot/distance products;
  `fcmp` + `b.pl` is a `<` comparison; `0x7f800000` in a register is `+inf` (min-search seed).
- `<Foo>k__BackingField` in metadata = auto-property `Foo`.
- Singleton access is a `bl` into a getter followed by field loads on the result.

Write the recovered routine as pseudocode with the call names, then cross-check it against a data
invariant (e.g. "shooter colour must equal target colour" appears as `cmp w8,w9` of two colour fields).

## Step 4 · Burst / jobs

`lib_burst_generated.so` contains the Burst-compiled jobs with mangled type names. If a game job
(`FindVisibleGridCellsJob`) is absent from `strs.py lib_burst_generated.so "Job"`, the job runs without
Burst. `IJobParallelFor.Execute(int)` bodies are small DDA/loops you can read with `disasm.py`.
