---
name: jemmidk4-unity-extractor
description: Use when asked to pull a Unity mobile game from BlueStacks/an emulator/a phone over adb, extract or export its level data, reverse how a game mechanic works (targeting, spawning, tuning) from an IL2CPP build, or write a competitor teardown / comparison report from an APK.
---

# Unity game teardown (adb → APK → level data → mechanics → report)

## Overview

Every Unity Android game keeps its level content somewhere readable inside the APK: ScriptableObjects
in `sharedassets*.assets`, AssetBundles (Addressables, YooAsset, custom, sometimes XOR-obfuscated),
TextAsset JSON, or prefab/scene levels driven by a scripting framework. Class, method and field names live
in `global-metadata.dat`. This skill turns that into decoded per-level data, a mechanic write-up and a
shareable report using eight scripts. Work in the scratchpad; export the finished folder to a path the
user names, never inside their Unity project.

**The report is judged on coverage and analysis, not on the tech stack.** A page describing the engine,
SDKs and file formats with 13% of levels decoded is a failed teardown. The Definition of Done below is
mandatory.

**Assume nothing about which game is installed.** Print the package id and version before anything else.

## Phase 0 · setup (run first, every session; idempotent)

```
py -3 <skill>/scripts/setup.py          # or: python3 setup.py
```
No Python yet (Windows): run jemmidk4-level-analyst's `scripts/setup.ps1` instead; it installs Python for this user
(no admin) and then runs this setup too. Never ask the user to install Python or tools by hand.

It creates `<skill>/tools/venv` with pinned UnityPy, TypeTreeGeneratorAPI, capstone, pyelftools,
pycryptodome; finds adb (PATH, Android SDK, BlueStacks) or downloads platform-tools; downloads the
Il2CppInspectorRedux CLI for this OS into `<skill>/tools/`; writes `tools/manifest.json`; prints
`PYTHON=…`. **Run every script below with that interpreter.** On a typical Windows box there is no
`python`, `strings`, `7z`, or `unzip` that works on APKs, and Git Bash rewrites `/data/...` paths, so the
scripts call adb directly.

The Redux binary is downloaded but the assistant is not allowed to execute a downloaded binary. Setup prints
the two options: the user runs the command with the `!` prefix when asked, or adds the printed
`Bash(<exe>:*)` rule to `permissions.allow` once (offer to do that with the `update-config` skill).

## Workflow

| Phase | Command | Success looks like |
|---|---|---|
| 1 Pull | `scripts/pull_apk.py --match <word> --out <dir>` (or `--from-apks <folder>`) | package, version, Unity version, joined `sharedassets*.assets`, metadata + libil2cpp paths |
| 1b Runtime | `scripts/runtime_capture.py --check <extracted>`; if it says content can arrive at runtime (or live-ops flags exist): `scripts/runtime_capture.py --package <pkg> --out <dir> --play 90` and play through a few levels while it waits | verdict printed; new files under `<dir>/runtime/pulled/`, `runtime/logcat.txt` with the server URLs and config calls, a screenshot. Downloaded bundles/JSON go through phases 2–3 like APK files |
| 1c Remote content | only when 1b says content streams: `scripts/fetch_cdn.py --catalog <aa>/catalog.bin --settings <aa>/settings.json --local <apk bundle dir> --out <dir>/cdn_bundles` — dry run, then **ask the user**, then re-run with `--confirm` | the dry run prints the CDN base, the declared-vs-local diff and sample URLs; after `--confirm` the missing bundles are on disk and feed phases 2–3 exactly like APK ones. This is the difference between "the 30 levels in the APK" and 100% |
| 2 Locate content | `scripts/inventory.py <Data> --out <dir> --bundles <bundle dir>` and read `reference/content-systems.md` | you can name the **content system** (SO / Addressables / YooAsset / TextAsset / prefab levels) and the **ordering source** (a `Levels*` list, a `level_config.json`, a manifest) |
| 3 Export | SO: `scripts/export_mb.py … --class <LevelClass> --class <OrderClass>` · bundles: `scripts/bundles.py <dir> --out … --decrypt auto [--export --classes …] [--textassets]` | raw/JSON per level and **coverage = decoded/total printed**; anything below 100% has a listed reason per file |
| 4 Vocabulary | `scripts/strs.py <global-metadata.dat> "<mechanic words>"` | names of systems/jobs/fields; after phase 5 grep `il2cpp.cs` instead |
| 5 Dump | ask the user to run Il2CppInspectorRedux (`reference/il2cpp.md`); reuse an existing `dump/` if present | `dump/cs/il2cpp.cs` + `dump/dll/` |
| 6 Decode | `scripts/sniff.py <small.bin> --compare <other.bin>` → cursor parser; or typetree JSON from phase 3 | parser ends exactly at EOF on **every** object; an invariant holds on all of them |
| 7 Mechanics | `scripts/disasm.py --cs … --so … --find "<Target|Raycast|Spawn>"`, then the method with `--calls-only`, then the full listing around each compare | pseudocode with engine call names; inferences labelled |
| 8 Analyse | build `levels_summary.csv` (one row per level **in play order**) → `scripts/build_report.py --csv … --order … --name … --metrics … --flags …` | `report_data.html` + `.json` with bands, first appearances, heatmap, spikes; every number in prose comes from this JSON |
| 9 Report | narrative sections around the phase-8 output (`reference/report.md`), publish as an Artifact + standalone HTML in the export folder | passes the Definition of Done |

Phases 4–5 run in parallel with 3; phase 6 does not wait for 5.

## Definition of Done (check every line before publishing)

1. **Coverage**: number of levels the game ships vs number decoded, stated in the header, and where they
   came from (APK, downloaded at runtime, fetched from the CDN with the user's go-ahead, or
   unreachable private storage). If below 100%,
   the failing files and the error for each are listed, and one retry was made with the fix the error
   suggests (per-file environment, `--decrypt auto`, `--unity-version`, per-bundle subprocess).
   A streaming game where the APK holds a sampler is **not** an excuse for 2% coverage: run phase 1c's
   dry run and put the choice to the user before you write a coverage caveat into the report.
2. **Play order**: analysis is joined to the game's live ordering (list asset, config JSON, manifest), not
   asset order or level id; every ordering variant the build ships is compared.
3. **Per-level table** exists (`levels_summary.csv`) with at least: order index, id/name, one size metric,
   one variety metric, every mechanic/flag as a column, difficulty/timer flags if the game has them.
4. **Progression**: line charts and band medians over play order for every metric, plus spikes and top 10.
5. **Mechanic schedule**: first play-order appearance of every mechanic column, compared against any
   unlock/tutorial config the game has; usage per 50-level block.
6. **Difficulty levers**: what a hard/timed/featured flag changes, measured (medians flagged vs normal).
7. **Mechanic logic**: at least one core routine (targeting, matching, win/lose check) read from the
   disassembly or decoded command sequences, written as pseudocode, with "confirmed" vs "inferred" marked.
8. **Data format**: the decoded record layout with confirmed field names; what is still unlabelled.
9. **Export folder**: per-level JSON, CSV, orders, README, the scripts used, the standalone HTML.

## Decision points

- `pull_apk.py`'s protection check says the metadata is ENCRYPTED or the level packs are high-entropy
  blobs with no header → this is a **protected build**. Write the blocker report (what is readable, sizes,
  pack names, exact errors, the root/memory-dump option in `reference/il2cpp.md`) and stop after one decrypt
  pass. Do not pad the CSV or invent levels; `build_report.py` writes a stub for 0 rows.
- `read()` fails with "Expected to read N bytes" → no type tree, normal for IL2CPP player data. Use
  `sniff.py`; do not look for AssetStudio/AssetRipper GUIs.
- `inventory.py` shows no dominant game class → levels are not ScriptableObjects. Go through the table in
  `reference/content-systems.md`: bundles (`*.bundle`, any `assets/<game>/` folder with hundreds of files),
  TextAssets, prefab/scene levels. Ordering is often a JSON TextAsset even when levels are bundles.
- A bundle does not start with `UnityFS` → **first search the whole file for the magic**, do not assume
  encryption. YooAsset and several Chinese packers prepend a random prefix (seen: 24–113 bytes, varying
  per file) and leave the archive verbatim. Strip everything before the magic; you have it right when the
  archive's own declared size equals the stripped length, on every file. Only then try
  `bundles.py --decrypt auto` (single-byte / short XOR derived from the header).
- `--decrypt auto` reports a **different key for every file** → that is the heuristic fitting noise, not
  a key. Treat it as "no XOR scheme found", not as progress.
- UnityPy says `Corrupt input data` on a bundle whose header looks fine → check the archive flags before
  blaming the game. `flags & 0x200` is `kArchiveBlockInfoNeedPaddingAtStart`, which 16-byte aligns **both**
  the blocksInfo blob and the data blocks that follow it; UnityPy 1.25.3 ignores the flag and reads both
  at the unaligned offsets. Parse by hand: header → align to 16 → blocksInfo (LZ4) → align to 16 → data
  blocks. The arithmetic confirms itself — `filesize - data_start` equals the summed compressed block
  size exactly at the right offset. **This flag makes any ordinary Unity 2021+ bundle look encrypted**,
  so rule it out before writing a blocker report.
- A block's LZMA payload decodes part-way and then throws, with the decoded fraction varying wildly
  between files (0.3%–99%) → that is a handful of bytes altered at scattered positions, not a stream
  cipher: the stream runs clean until the first altered byte. Decoded output that starts with a valid
  SerializedFile header proves the container and offsets are right and the payload is the only problem.
  Feed the stream in chunks and keep what decodes; bundles that reach >95% still yield real objects.
  The key lives in the game's `IDecryptionServices`, which is a plain C# class — it will **not** appear
  in the MonoScript list, only in the dump.
- `bundles.py` decodes a few files then `container` is empty / rows fail → never use `env.container`;
  the script uses `env.objects` with one Environment per file. Rerun; do not accept partial coverage.
- Level = prefab/scene with scripting-framework components → metrics are component tallies per bundle
  (interactives, commands, distinct classes, characters); export the command MonoBehaviours (type trees
  usually exist in bundles) to read the level's logic.
- A naive "printable run + NUL" scan of `catalog.bin` looks like it worked but silently drops ~18% of
  entries → Addressables strings are **length-prefixed** (`uint32` then raw bytes, no terminator).
  Use `fetch_cdn.py --dump-strings`. Validate before trusting the count: every level id you already
  decoded locally must appear in the extracted set. If some do not, your coverage denominator is wrong
  and every percentage in the report is wrong with it.
- The catalog lists most bundles twice — `<group>_assets_all_<md5>.bundle` and a bare
  `<md5>.bundle` alias for the same content. Dedupe on the hash or you double the download.
- Every `MonoBehaviour` read in a level bundle fails with `File cab-… not found` → the MonoScripts
  live in a separate `*_monoscripts_*.bundle`. Pass it and the level bundle to one `UnityPy.load(...)`;
  with it, type trees resolve and you get named fields without a hand parser.
- Sprites read back as `PPtr can't deref with m_PathID == 0` → they are packed in a `SpriteAtlas`.
  Map `Sprite.m_RenderDataKey` → `SpriteAtlas.m_RenderDataMap` → `textureRect`, and crop from the
  atlas texture with `y_top = texture.height - rect.y - rect.height`. Rendering the board and
  diffing it against an adb screenshot is the cheapest proof that your layout rule is right.
- Il2CppDumper says "not a supported version[39]" → Unity 6.3 metadata; only Il2CppInspectorRedux works.
- The permission classifier denies running the downloaded binary → give the user the exact command to run
  with `!`, keep decoding by hand. Never run it through another tool to dodge the denial.
- `global-metadata.dat` has a valid magic and version but **every extracted string is garbage** (no
  `UnityEngine`, no `MonoBehaviour`, no `.cs` paths) → the string table is encrypted. A dump still gives
  structure and addresses but no names. Recover the vocabulary elsewhere: `data.unity3d` is usually left
  unprotected, and its `MonoScript` objects carry `m_ClassName`/`m_Namespace` as plain text — that is a
  full class inventory of everything deriving from MonoBehaviour/ScriptableObject, enough to map the
  architecture without the dump.
- `adb root` prints `restarting adbd as root` but `id` still says `uid=2000` → the emulator's adbd
  ignores it. On BlueStacks, root is a settings toggle plus an instance restart; `/system/xbin/su`
  appearing means the toggle took, but the shell can still be refused (`su -c id` → RC=1, no output)
  even with `service.adb.root=1`, `ro.debuggable=1`, SELinux disabled and
  `persist.sys.root_access=3`. Without root there is no `/proc/<pid>/mem`, so the memory-dump route is
  closed — say so plainly rather than retrying variants.
- `export_mb.py --dll` reports "Failed to get ref type node" → the class uses `[SerializeReference]`;
  hand parser is the route, the JSON that did succeed validates its scalar fields.
- `disasm.py --calls-only` shows compares but not what they gate → read the full listing around each
  `cmp`/`fcmp`. `ldrb w,[x,#0x130]` + `[x,#0xc8]` + type-pointer compare is an `is SomeType` check.

## Red flags — stop and go back

- "20 of 150 decoded, the rest is an artifact of this run" → fix the run; coverage is the deliverable.
- A report section list without a per-level table or a chart in play order.
- Numbers in prose that no script produced.
- "Inferred from names" on the one mechanic the user asked about, when a dump or bundle type trees exist.
- Calling queue depth "rows" or slots "docks" without reading the manager class stubs.
- Competitor assets copied under the user's `Assets/`.

## Ethics

Only for competitive analysis of publicly distributed apps the user has installed. Do not redistribute
assets, do not modify or re-sign the APK, do not touch accounts, authenticated endpoints or live-ops
services.

Fetching the build's own public content CDN (phase 1c) is the one exception, and it is **the user's
call, never yours**. Show the dry run — host, bundle count, total size — say plainly that it means
automated requests to the publisher's servers, and wait for an explicit yes. Then do it and say you
are doing it because they asked. Do not fetch "a few to check" before asking; the dry run already
tells you everything except whether you are allowed. If they decline, say what coverage is reachable
without it and deliver that instead of arguing.

## Files

- `scripts/pull_apk.py` `runtime_capture.py` `fetch_cdn.py` `inventory.py` `export_mb.py` `bundles.py` `sniff.py` `strs.py` `disasm.py` `build_report.py`
- `reference/content-systems.md` where levels live per architecture, obfuscation, prefab-level metrics
- `reference/serialization.md` byte layout rules and the hand-parser recipe
- `reference/il2cpp.md` dumper choice, reading stubs, arm64 IL2CPP idioms
- `reference/report.md` report and comparison structure, genre-neutral metrics
