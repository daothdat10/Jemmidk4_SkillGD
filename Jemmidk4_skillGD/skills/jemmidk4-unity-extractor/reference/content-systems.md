# Where Unity games keep level content, and how to read each kind

`inventory.py` on `assets/bin/Data` finds levels only when they are ScriptableObjects in the player
data files. Check every row of this table before deciding where the levels are; games often use two.

| System | Tell-tale files | How levels look | Read with |
|---|---|---|---|
| ScriptableObjects in player data | `sharedassets*.assets`, `resources.assets`; one game-assembly MonoBehaviour class dominates by bytes | one MonoBehaviour per level, an ordering list class | `inventory.py` → `export_mb.py` → `sniff.py` |
| Addressables | `assets/aa/catalog.json|bin`, `settings.json`, `assets/aa/Android/*.bundle` | `.bundle` per group; may be art only — verify | `bundles.py <aa dir>`; names via catalog strings |
| YooAsset / Addressables-like custom | `assets/<game>/<Package>/*.bundle` + a manifest (`*.bytes`, `PackageManifest_*`) | one bundle per level prefab/scene, manifest maps paths→bundles | `bundles.py --decrypt auto`; `strs.py manifest "Level"` for the path list |
| StreamingAssets / TextAsset JSON, CSV, bytes | `assets/*.json`, `TextAsset` rows in inventory, `.bytes`, `.csv` | plain data, often the ordering/config even when levels are elsewhere | `export_mb.py --class TextAsset` is not needed: `inventory.py` lists them; dump with UnityPy `obj.read().m_Script` |
| Scene / prefab levels (Fungus, PlayMaker, Bolt, custom MonoBehaviours) | level bundles contain `GameObject`, `Transform`, many MonoBehaviours of a scripting framework | a level is a hierarchy; content = component tallies + command sequences | `bundles.py --tally` per bundle → per-level counts by class; export the command MonoBehaviours (type trees usually present in bundles) |
| Remote levels / hot update | `runtime_capture.py --check` flags a remote Addressables catalog, YooAsset, HybridCLR, `DownloadManifest`, `LoadLevelExternally`, wire/Live names; empty local level lists | fetched at runtime into `Application.persistentDataPath` = `/sdcard/Android/data/<pkg>/files` (YooAsset `yoo/`, Addressables `com.unity.addressables/`, `UnityCache/`), reachable without root | `runtime_capture.py --package <pkg> --play 90` while playing → `runtime/pulled/`; then `bundles.py` / JSON parsing on those files. `/data/data/<pkg>` needs root: report as unreachable |
| Live-ops variants | `Satori`, `RemoteConfig`, Firebase RC, Nakama URLs in metadata; several ordering lists / config variants in the APK | which variant a device gets is decided by the server at launch | `runtime/logcat.txt` shows the `/v1/flag`, `/v1/experiment`, `remoteconfig` calls; name the variant the report's numbers describe |

## Obfuscated bundles

A real bundle starts with `UnityFS\0` (or `UnityWeb`, `UnityRaw`). If a `.bundle` does not:

1. **Single-byte XOR**: `key = data[0] ^ ord('U')`; check that `data[i] ^ key` reproduces `UnityFS` for
   the first 7 bytes. `bundles.py --decrypt auto` does this.
2. **Repeating-key XOR**: XOR the first 8 bytes against `UnityFS\0` to get key bytes; if the key repeats
   with a short period, apply it. Longer keys: look in `global-metadata.dat` / `il2cpp.cs` for the class that
   loads bundles (`AssetBundle.LoadFromMemory`, `DecryptServices`, `IDecryptionServices` for YooAsset) and its
   string constants.
3. **Offset / header-scrubbed**: some games leave the body intact but zero the version string; UnityPy
   then needs the Unity version passed explicitly (`UnityPy.load(path); env.set_fallback_version(...)` or the
   `--unity-version` flag of `bundles.py`).
4. **AES / real encryption**: symptoms are high entropy everywhere and `Rijndael`/`Aes`/`CryptoStream`
   in metadata. Find key material in the decryption class (stub fields, `stringliteral`), or report as
   blocked. Do not spend more than one pass on it before reporting.
5. **UnityCN-encrypted bundles**: UnityPy raises "The BundleFile is encrypted…". It ships
   `UnityPy.helpers.ArchiveStorageManager.set_aes_key(key)` / `brute_force_key()`; both need
   `pycryptodome` (in the setup line). Only worth trying when the key is a short known string.
6. **Encrypted level packs** (a YooAsset "rawfile" or custom pack with entropy > 7.9 and no header): the
   decrypt routine is in the game assembly (`IDecryptionServices`, `Decrypt`, `LoadRawFile`). Without a
   readable metadata/dump you cannot get the key from the APK alone → write the blocker report (sizes,
   pack names, index layout) and stop. With a dump, read the decrypt class's constants and implement it.

## Reading many bundles reliably

Load **one `UnityPy.Environment` per bundle file** and iterate `env.objects`, never `env.container`
(the container index is empty for most bundles and after many loads in one process). `bundles.py`
does this and writes one JSON row per bundle with: type counts, MonoBehaviour class tally, TextAsset
names, GameObject names, and (with `--export`) the decoded MonoBehaviours whose type tree exists.
If a bundle fails, record the error in the row and continue; coverage must be reported as
`decoded / total` in the report.

## Turning prefab/scene levels into metrics

For scripting-framework levels there is no "cube count". Use genre-neutral metrics, all countable from
the tally rows: interactive objects (draggables, clickables, buttons), scripted commands, distinct
mechanic classes, characters/animations, timers or time limits from config, hint/skip flags, and the
level's byte size. Join them to the **play order** from the ordering config, then run the same
progression analysis as for any game (bands, first appearance of each class by play order, spikes).
