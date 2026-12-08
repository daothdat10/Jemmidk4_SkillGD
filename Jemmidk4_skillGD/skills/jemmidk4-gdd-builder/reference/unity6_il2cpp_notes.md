# Notes from the Parking Loop teardown (Unity 6000.3, IL2CPP metadata v39)

Use these when jemmidk4-unity-extractor's tools are unavailable (no Il2CppInspectorRedux, GitHub blocked,
no dotnet in the sandbox).

- **XAPK**: a zip of split APKs. Unzip every `*.apk`, merge `*.split0..N` files back into one file before
  loading with UnityPy. Data lives in `assets/bin/Data`, metadata in `assets/bin/Data/Managed/Metadata`,
  `libil2cpp.so` in the ABI split.
- **TypeTreeGeneratorAPI fails on v39** ("failed to load il2cpp"). `scripts/meta_v39.py` parses
  global-metadata v39 directly: header = triplets (offset, size, count); typedef 76 bytes; field 10 bytes
  (name u32, type u16, token u32); image 36 bytes. Output `types.json` + `dump.txt` with every class,
  field, method name, field default value and attribute strings. That is enough to name every field of a
  ScriptableObject and to read constants (`GameConstants.TOKEN_*`).
- **Field default values** are compressed ints: first byte 0x00–0x7F one byte, 0x80 two bytes, 0xC0 four
  bytes; then zig-zag (odd = negative). Byte-sized enums are stored raw (RewardTypes 10, 20, 30…).
- **ScriptableObjects without type trees**: `scripts/dump_so.py` writes the raw bytes; `scripts/dump_fields.py`
  walks them printing length-prefixed strings and ints/floats. Read them next to the class's field list.
- **ACTk obscured values**: ObscuredInt = key, hidden, inited, fakeValue, fakeActive → value = key XOR hidden
  (fakeValue usually holds the plain value). ObscuredBool: (213 if true else 181) XOR key.
- **Level payloads**: Parking Loop stores each level as Base64 → Brotli → JSON in `LevelAsset.encodedLevel`.
  Check the first decoded byte: 0x1B is Brotli, 0x78 zlib, 0x1F 0x8B gzip. Short JSON keys map 1:1 to C#
  field names in the dump (LevelData.li, PlayfieldData.cp …).
- **Remote config defaults** sit in an AB/RemoteConfig ScriptableObject as key → value lists (bool, string,
  int, float, long). JSON strings inside them hold event reward tables.
- **Localization** is in Addressables string-table bundles under `assets/aa/Android/`; UnityPy reads them
  with type trees. Obstacle names/descriptions and tutorial text come from there and from `ObstacleConfig`.
- **Sprites**: export with UnityPy `Sprite.image`; the `*_Unlock_Screen` sprites are ready-made
  illustrations for blocker cards.
