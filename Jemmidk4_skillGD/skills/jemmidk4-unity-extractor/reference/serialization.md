# Reading Unity MonoBehaviour bytes without a type tree

IL2CPP players ship no type trees, so `UnityPy` `obj.read()` raises
`Expected to read N bytes, but only read M bytes`. That is normal. The bytes are still fully regular
and can be decoded by hand with the rules below. Run `scripts/sniff.py file.bin --compare other.bin`
first; it applies rules 1–3 for you and finds the SerializeReference registry.

## 1. Layout rules (little-endian, 4-byte aligned)

| Type | Bytes | Notes |
|---|---|---|
| int, enum, float, uint | 4 | enum = underlying int; float looks like a huge int (use the sniffer's float column) |
| bool | 1 | padded to the next 4-byte boundary unless followed by another bool |
| string | 4 + n, padded to 4 | int32 length, UTF-8 bytes, `(p+3)&~3` |
| List\<T\>, T[] | 4 + n·sizeof(T) | int32 count then elements; element arrays of structs are NOT padded between elements |
| PPtr\<T\> (object reference) | 12 | int32 fileID + int64 pathID. fileID 0 = same file; else `assets_file.externals[fileID-1]` |
| Vector3 / Vector3Int / Color | 12 / 12 / 16 | plain floats or ints |
| Bounds | 24 | center Vector3 + extents Vector3 |
| Quaternion | 16 | |
| nested [Serializable] class | inline | fields in declaration order, recursively |
| [SerializeReference] field | 8 | int64 rid pointing into the registry at the end of the object |

## 2. Object header (always identical for MonoBehaviour)

```
0x00  PPtr<GameObject> m_GameObject   (12 bytes)   zeros for ScriptableObjects
0x0c  u8 m_Enabled + 3 pad            (4)
0x10  PPtr<MonoScript> m_Script       (12)          resolve to the class name via inventory.py's mb_index
0x1c  string m_Name                                 then the class's own fields start at the aligned end
```

## 3. Fields come in C# declaration order

Get the field list from the IL2CPP dump (`reference/il2cpp.md`) and walk it top to bottom. Skip fields
that Unity cannot serialize: static, readonly, properties, `[NonSerialized]`, jagged arrays (`T[][]`),
dictionaries, interfaces without `[SerializeReference]`. A class implementing
`ISerializationCallbackReceiver` usually has a private `serialized*` field that replaces the unserializable
one; that private field IS in the bytes.

## 4. SerializeReference registry (managed references)

Appears once at the end of the object: `int32 version (=2)`, `int32 count`, then per entry
`int64 rid`, `string class`, `string namespace`, `string assembly`, then the referenced object's own fields.
Payload lengths are not stored, so parse each payload with its class field list; a payload containing
`List<T>` of references holds int64 rids of other entries (e.g. linked/connected groups). Fields elsewhere
that hold a reference are just the int64 rid. Rids usually start at 1000 within one object.

## 5. Hand-parser recipe (what worked on a 787-level game)

1. Export one small and one medium object of the class (`export_mb.py`), sniff both.
2. Header floats/ints before the first big array are the scalar fields; match them to the stub's field list.
3. Arrays of small ints in triplets are `Vector3Int[]` cell positions; a count preceding them is the list length.
4. A list of structs = `count` then repeated `{scalar fields, nested count, elements}`; find the struct size
   by locating where the pattern repeats.
5. Unknown middle regions: sniff with `--compare` across objects whose lead ints differ; every distinct
   list index that is non-zero somewhere is a separate list field.
6. Write the parser as a cursor class (`i32 / i64 / f32 / str`) and **assert the cursor lands exactly on
   `len(bytes)`** for every object. One byte off anywhere means a wrong field size.

## 6. Validate the decode with invariants, not screenshots

Pick something the game must guarantee and test it on every object:

- conservation laws (total ammo per colour == total cube HP per colour; total reward == sum of parts)
- first appearance of each optional field aligns with the level where the game's own unlock table (a
  `*Config`/`*So` MonoBehaviour) says the mechanic unlocks
- references resolve (every PPtr pathID exists; every rid exists in the registry)
- counts match names (`Levels_*` list of 750 refs all resolve to level objects; no orphans)

If an invariant fails on a subset, that subset uses a field you have mislabelled — inspect those objects.

## 7. Typetree route (try first, expect it to partially fail)

With dummy DLLs from Il2CppInspectorRedux (`-d`) or Il2CppDumper, `export_mb.py --dll <dir>
--unity-version X` asks UnityPy's `TypeTreeGenerator` to build trees and dumps JSON. Classes with
`[SerializeReference]` fail with `Failed to get ref type node`; plain data classes work. Use the JSON to
confirm your hand parser on the classes that do work.
