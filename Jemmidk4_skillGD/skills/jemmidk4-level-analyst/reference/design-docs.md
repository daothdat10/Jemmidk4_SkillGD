# GDD and Resource Order workbooks

Two Excel files in the team's format, beside the report in the export folder:

- `[<Game>] GDD.xlsx`: Edit History, Overview, Core Gameplay, Core Mechanic, Color List, Blocker, Booster,
  Hệ thống Heart, Progress, Design Rule, Tutorial.
- `[<Game>] Resource Order.xlsx`: Overview, Element Order, Color List, Screen Order, Booster, Blocker,
  AnimFX Order, SoundFX Order.

They restate the teardown as a design document and an art/anim/sound order list, ready for a team building
a game like the target. `scripts/design_docs.py` copies the template's sheet names, headers, colours,
dropdowns, frozen rows and image layout. You write the content once in a JSON file. Never format a
workbook by hand.

## Steps

```
D=<skill>/scripts/design_docs.py
py -3 $D draft --export <export> --game "<Game>"          # writes <export>/docs.json: every key, TODO markers
py -3 $D sheet <export>/shots --out <scratch>/sheet.jpg   # every screenshot with its name and capture note
py -3 $D ruler <export>/shots/x.png --out <scratch>/r.jpg [--box x0,y0,x1,y1]   # grid for crop boxes
#   fill docs.json (every TODO); a script that loads, fills and saves it can be re-run after fixes
py -3 $D build <export>/docs.json --out <export>
py -3 $D check "<export>/[<Game>] GDD.xlsx" "<export>/[<Game>] Resource Order.xlsx"
py -3 $D preview "<export>/[<Game>] GDD.xlsx" --out <scratch>/gdd.html             # + one JPEG set per sheet
```

The script needs openpyxl and Pillow and installs them itself on first use (`setup.py` does the same).
`build` stops on an unknown key and names the keys it allows. `check` must print `ok` for every sheet: no
TODO cells and no empty sheets.

`preview` renders every sheet with headless Edge or Chrome and prints the JPEGs to read. Cells are clipped
to their row height, as Excel clips them. Read every JPEG and check:

- every image sits in its own row and shows what the row names;
- no image covers the Note or Status column;
- no text is cut off.

Budget the writing: in a `vi` workbook every designer read becomes a translated `levels` entry. That is the
largest part of the work, about half of it. Write the entries alongside phase 7's notes when you can.

## Language and wording

- `"lang": "vi"` (the default) gives the template's headers. Write every cell in the same language as the
  headers.
- Name elements, boosters and screens the way the game does ("Clear", "Lock + Key"). Quote on-screen text
  exactly, in the game's language.
- Use the teardown's numbers, with their source in a note or an evidence cell: `data`, `code`, `play`,
  `sim`.
- A value nobody observed stays blank, or says so: "chưa thấy trên máy (L9 not played)". Never guess a
  price, a text or a tracking event.

## What goes in each sheet

| Sheet (key) | From the teardown | Rule |
|---|---|---|
| RO Element Order (`elements`) | Level anatomy, every board piece, HUD widget, combo text | One row per thing an artist draws. `art` = look + behaviour; `refs` = a crop |
| Color List (`colors`) | colour names and ids from the colour config (vocab config tables); hex from the extracted sprites, else sampled from screenshots (say so) | one row per palette colour + `#RRGGBB`; the cell is filled with that colour |
| RO Screen Order (`screens`) | every screen opened in phase 4 | `parts` = layout top to bottom, `texts` = exact strings, `refs` = 1–3 screenshots |
| RO Booster / Blocker | Element catalogue | `icon` = crop of the in-game icon or element; `asset` = what to draw |
| RO AnimFX Order (`animfx`) | Juice matrix, one row per interaction | `detail` keeps every timing (s, ease, scale); `assign` Dev (tween), 2D (VFX, spine), 3D (model) |
| RO SoundFX Order (`sfx`) | sfx names in code, moments without sound | `sfx_name` = the game's file/key; a moment with no sound gets a row with status Backlog |
| GDD Overview | the report's summary, core loop, meta, monetization | one cell per label, 1–4 lines each |
| Core Gameplay | Game in one minute, win/lose rules, revive, rewards | `params` = every number of a win or a fail (reward per tier, streak, revive cost and reward) |
| Core Mechanic | Level anatomy + rules | elements with crops; one mechanic per verb or rule, each with its anim/fx/sfx |
| GDD Blocker / Booster | Element catalogue, prices, ad gates | every column the template has; the Monet columns come from the economy tables |
| Hệ thống Heart (`lives`) | Lives/energy economy | sections → rows; `items` for lists. If the game has no lives, write one row saying so |
| Progress | `levels_summary.csv`, `difficulty.csv`, designer reads | auto rows for every level; `levels` overrides give intention, feature and monetization unlocks |
| Design Rule | Difficulty findings, assists, the intro pattern | rule, evidence (number + tag), impact; confidence High = data/code, Mid = play/sim, Low = inferred |
| Tutorial | first appearances, cards, finger guides | one row per tutorial moment; `text` = exact card text; `popup` = its screenshot |

Status: `To do` for every asset the order asks for. `Backlog` for things that are absent, dead or optional.
`resource_order.requests` (the RO Overview log) is optional. Without it, the script writes one row per
filled sheet.

## Images

Image keys:

| Workbook | Sheet | Key |
|---|---|---|
| RO | Element Order, Screen Order, AnimFX Order | `refs` |
| RO | Screen Order | `wireframe` |
| RO | Booster, Blocker | `icon` |
| GDD | Booster | `icon` |
| GDD | Blocker | `image` (above the `idea` text) |
| GDD | Core Mechanic | `screen`; `image` on each element and mechanic |
| GDD | Core Gameplay | `core_loop.image`; `image` on each flow step |
| GDD | Heart | `image` on each row |
| GDD | Tutorial | `popup` |

Each takes a path, a crop, or a list of them.

- `"shots/x.png"` takes a whole screen. `{"path": "shots/x.png", "crop": [x0, y0, x1, y1]}` takes a crop, in
  screenshot pixels. Paths are relative to `root` (the export folder).
- Find screens with `sheet`. The draft's `_shots` list carries capture.py's note for each shot. Popups
  caught mid-level often sit among the tap frames (`L004_t15`), so run `sheet` once without `--skip`.
- Pick crop boxes on `ruler` output, zooming with `--box`. Then confirm each crop in the preview.
- Use game screens only. Never use ad creatives, store pages or other third-party content.
- Several images in one cell shrink to fit the cell. Use 1–2 per cell; three or more become too small to read.

## Progress options

```json
"progress": {"csv": "levels_summary.csv", "order": "order", "id": "level_id", "flag": "difficulty",
  "flag_names": {"1": "HARD", "2": "SUPER HARD"}, "execution": {"buses": "xe", "lanes": "làn"},
  "difficulty": "difficulty.csv", "element_names": {"lock": "Lock + Key"},
  "levels": {"11": {"intention": "...", "monetization": "Interstitial từ đây"}}}
```

- `notes` (a CSV with columns `order,note`) fills Intention. Use it only when the notes are in the
  workbook's language. Otherwise put a translated `levels` entry for every level that has a designer read.
