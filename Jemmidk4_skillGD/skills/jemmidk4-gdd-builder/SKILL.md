---
name: jemmidk4-gdd-builder
description: Use when Jemmidk4 wants a competitor mobile game deconstructed into Jemmidk4's GDD template set (Core Gameplay, Monetize, Remote Config, Level Design, Feature, Resource Order, Quy chuẩn) from an APK/XAPK or an installed game.
---

# Jemmidk4 game teardown → GDD template set

## What this produces

A folder `[<Game>] GDD/` with the same structure, file names and sheets as Jemmidk4's template, filled with
**everything the build contains**:

```
[<Game>] GDD/
├── [<Game>] Quy chuẩn GDD.xlsx
├── [<Game>] Design docs/
│   ├── [<Game>] Core Gameplay.xlsx
│   ├── [<Game>] Monetize.xlsx
│   └── [<Game>] Feature & Liveops/[<Game>] - <Feature>.xlsx   (one file per feature found, live or off)
├── [<Game>] Balance - Data - Config/
│   ├── [<Game>] Remote Config.xlsx
│   └── [<Game>] Level Design & Optimize.xlsx
└── [<Game>] Resource Order/[<Game>] Resource Order.xlsx
```

plus the teardown report (HTML + level explorer + `levels_summary.csv`) when the user wants it.
Write all text in Vietnamese; keep game terms in English (booster, blocker, remote config…).

## The rule that matters most: fill to the data, not to the template

**Template rows are format examples, never a limit.** A template with 2 example booster rows, 13 shop
rows, 1 feature file or 11 numbered level rows says how a row looks, not how many rows there are.
The number of rows, files and blocks is decided by what the teardown found in the APK:

- one row per booster, blocker, tutorial, level, gold sink, **product id** (never group SKUs like
  "Pack 1–9" into one row), offer, ad placement, remote-config key, UI page/popup class, animation
  sequence, animation clip, sound clip;
- one feature file per live-ops feature in the build, **including features switched off** by remote
  config (mark `Enable = False`);
- dead or unused content (config without controller, localization only) still gets its row, marked
  DEAD / ABSENT, so the team sees the whole build.

Filling stops only when `scripts/coverage.py` reports `DONE` (100% of the inventory found, no template
sample text left) or every missing item carries a `skip` reason that you repeat to the user.

## Flow cells are flowcharts

Every cell under a **Flow** header is a flowchart picture of that mechanic, not prose: Core Gameplay
win flow and lose flow, the three Heart flows, every feature's Join Feature rows (Unlock / Join / Renew)
and Mechanic rows (earn token, exchange token, any extra mechanic), plus a core-loop chart beside the
Core Loop block.

- Write each chart in Mermaid `flowchart LR` (wide cells). Start/end nodes `:::io`, decisions
  `{…}:::q` labelled with the real condition and number (level gate, price, timer, quota, remote-config
  switch), branches labelled `Có` / `Không` or the choice, outcomes `:::ok` / `:::bad`, money and ads
  `:::pay`. A branch the build does not prove gets `[inferred]` in its node.
- Render with `scripts/flowchart.py`: `render(mmd, out_dir)` → PNG (mmdc, cached), then
  `place(ws, "C3", png, text=<text version>)` puts the picture in the Flow cell, grows the row and keeps
  the text version as the cell comment. Widen the Flow columns so the picture is readable.
- One chart per Flow cell; one chart per mechanic row you add. Look at two rendered charts before delivering.

## Templates

The blank templates are in `templates/ProjectName_GDD/`. If that folder is missing (skill saved
without files), ask the user to attach the template zip once, then continue. Never edit the template
copies; load a template and save under the game's name in the output folder.

## Workflow

| Step | Do | Done when |
|---|---|---|
| 0 Intake | One AskUserQuestion: device available or data/code only; deliverables (GDD only / GDD + report); export folder. | answers recorded |
| 1 Extract | Use **jemmidk4-unity-extractor** (pull, inventory, export, dump) when installed and its tools run. Otherwise follow `reference/unity6_il2cpp_notes.md`: merge splits, `scripts/meta_v39.py <global-metadata.dat> <out>`, `scripts/dump_so.py <Data> <out>`, `scripts/dump_fields.py <raw.bin>`, decode the level payload. | every level decoded (coverage stated), class dump, config SOs, remote-config defaults, localization, sprites, audio, animation names |
| 2 Analyse | Use **jemmidk4-level-analyst** for elements, difficulty, feel, features, economy. Minimum: `levels_summary.csv` in play order, intro schedule, lever vs hard-flag medians, economy constants. | numbers exist in JSON/CSV |
| 3 Inventory | Write `inventory.json`: every list from steps 1–2 as a category with its target workbook/sheet/column (format in `scripts/coverage.py`, full example `examples/parking_loop/build_inventory.py`). Build each list **from the extracted data** (enum values, config assets, class lists, IAP config, AB keys, literals), not from what fits the template. | every category in `reference/fill_guide.md` § Inventory has a list |
| 4 Fill | Load the **xlsx** skill. Per workbook follow `reference/fill_guide.md`. Grow every table with `table_rows(ws, style_row, first_row, n)` from `scripts/gddlib.py` (copies style + row merges, stretches data validations); `put` writes merged anchors keeping template fonts, `img` inserts sprite crops, `clear_rows` removes example values. One feature file per feature. Draw every Flow cell as a flowchart (§ Flow cells). `examples/parking_loop/fill_*.py` is the worked example: copy and adapt. | every inventory item written |
| 5 Coverage loop | `python3 scripts/coverage.py inventory.json "<out>/[<Game>] GDD"`. While it says `KEEP FILLING`: add the missing rows/files, remove leftover sample text, rerun. Add `{"name": …, "skip": "<reason>"}` only for items that truly cannot go in (and tell the user). | `COVERAGE 100% · leftovers 0 → DONE` |
| 6 Verify | `recalc.py` on every workbook (0 errors); render 2 workbooks to PDF → contact sheet and look at it. | all clean |
| 7 Deliver | Zip the folder, send it; write it to a connected folder if there is one. In 3–4 lines: the coverage line, what is inferred, what needs a 30-minute playtest. | user has the files |

## Rules

- **Every number has a source tag** in its Note/Ref cell or a cell comment: `[data]` `[code]` `[inferred]` `[play]`.
- **No invented values.** Unknown → `chưa có (cần chơi)` or `không có` + reason. Prices not in the build
  come from the public store listing and say so. A row with unknown values still exists (the item is real).
- **Keep the template intact**: same sheets, headers, merges, validations, fonts. Add rows with
  `table_rows`; extra columns only when the template has no place for a value (label them).
- **Formulas, not pasted results**, for anything derived (levels per booster, coin equivalents, totals,
  eDiff index and labels). Escape `?` in COUNTIF (`"~?"`).
- **Images**: sprite crops from the build into icon / illustration / reference columns. Never ad
  screenshots, never assets copied into the user's project.
- **Booster mapping**: template Booster 1–4 → the competitor's boosters in unlock order; if the game has
  more boosters than template slots, add columns/blocks for them instead of dropping any.
- **Remote Config**: keep Jemmidk4's key set with the competitor's equivalent values, then append **all** of
  the competitor's own keys.
- **Internal sheets** (members, roles, edit history beyond the teardown entry): leave for the team, with a note.

## Ethics

Competitive analysis of publicly distributed games only. Do not redistribute assets beyond reference
crops inside the internal GDD, do not modify or re-sign the APK, do not touch accounts, purchases or
authenticated endpoints.

## Files

- `templates/ProjectName_GDD/` Jemmidk4's blank templates
- `reference/fill_guide.md` sheet-by-sheet targets + the inventory categories each sheet must cover
- `reference/unity6_il2cpp_notes.md` decoding without external tools (metadata v39, obscured values, Brotli levels)
- `scripts/coverage.py` inventory vs filled GDD; exits 1 until everything is in
- `scripts/gddlib.py` `put`, `img`, `note`, `table_rows`, `clear_rows`, `extend_validations`
- `scripts/flowchart.py` Mermaid → PNG flowcharts for Flow cells (`render`, `place`; needs `mmdc`)
- `scripts/meta_v39.py` `dump_so.py` `dump_fields.py` extraction fallbacks
- `examples/parking_loop/` full worked example: `build_inventory.py` + `inventory.json` (1.469 items) every `fill_*.py`, reaching 100% coverage, and `flows_parkingloop.py` (52 flowcharts)

## Rule: Owner
- **Owner/tác giả luôn là `Jemmidk4`**: mọi ô Owner, Author, Edit History, "người điền" trong GDD và báo cáo ghi `Jemmidk4` (Edit History: `Jemmidk4 (teardown)`). Không ghi `Claude` hay tên model/công ty khác; thấy trong file mẫu thì đổi sang `Jemmidk4`.
