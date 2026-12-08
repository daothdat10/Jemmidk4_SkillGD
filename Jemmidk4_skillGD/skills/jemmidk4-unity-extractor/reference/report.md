# Analysis and report checklist

The deliverable is a report the team can act on: full coverage, play-order analysis, measured levers,
one mechanic read from code. Produce the export folder and publish the HTML as an Artifact
(load `artifact-design` and `dataviz` skills first). `scripts/build_report.py` generates the quantitative
sections and a JSON of every number; write the narrative around it, never from memory.

```
<export>/levels_json/*.json          one per level, full decoded record (or per-bundle tally row)
<export>/levels_summary.csv          one row per level in PLAY ORDER (see columns below)
<export>/level_orders.json           every ordering the game ships (A/B, IAP, featured/timed rotations)
<export>/report_data.html(.json)     build_report.py output
<export>/README.md                   what each file is, coverage, what is still unlabelled
<export>/<Game>_Level_Teardown.html  standalone report (wrap with <!doctype html><html><head>…)
```

## levels_summary.csv columns (genre-neutral)

| Column | ScriptableObject puzzle (e.g. cube blaster) | Prefab/scene level (e.g. Fungus vignette) |
|---|---|---|
| `order` | index in the live ordering list | index in `level_config` play order |
| `id`, `name` | asset name / path id | level id / bundle name |
| `decoded` | 1 | 1 if the bundle read, 0 with `error` column |
| size metric | cubes, pieces, tiles | GameObjects, scripted commands, bundle bytes |
| variety metric | colours, piece types | distinct mechanic classes, interactive objects |
| resource metric | shooters, moves, ammo, ammo per unit | draggables, clickables, timer seconds |
| one column per mechanic | hidden, linked, frozen, box types… (count) | Draggable2D, Clickable2D, Slide… (count) |
| flags | difficulty tier, loop, meteor | hot/new/featured/showTarget, levelTime |

## Report sections (in this order)

1. **Header**: game, package, version, pull date, engine; coverage `decoded/total` in the first line.
2. **Where the levels live**: content system, ordering source, obfuscation if any, decoded record layout.
3. **Progression in play order**: charts + band table (from build_report), first 10 levels called out.
4. **Difficulty and pacing levers**: flags share and cadence, what a flag changes (medians), timers, loops.
5. **Mechanic schedule**: first appearance per mechanic vs the game's unlock/tutorial config; usage heatmap.
6. **Tuning quantisation**: distributions (ammo per shooter, commands per level, colours per level).
7. **Mechanic logic**: the routine the user asked about (or the core loop's targeting / matching / win
   check) as pseudocode from disassembly or decoded command sequences; confirmed vs inferred.
8. **Segmentation / live-ops**: alternative orderings, featured rotations, remote flags; how they differ.
9. **Extremes**: top 10, spikes, anomalies (gaps in ids, retired levels, duplicates).
10. **Data format and gaps**: field names confirmed, unlabelled fields, uncracked configs, exact blockers.
11. **Export folder** listing.

## Comparison doc (when the user has their own game)

Add a second page: core loop table, overlaid progression charts for the common level range, difficulty
and pacing levers, mechanic catalogue mapped to the user's equivalents with status
(shipped / sim only / not present), the mechanic algorithm step by step, data format, and a prioritised
takeaway list naming concrete files in the user's repo. Get the user's side from their level assets and
design docs with a read-only Explore agent; produce a per-level CSV for their game too.

## Writing rules

- Every number in prose comes from `report_data.json` or the CSV; keep the script that produced it.
- Label "confirmed from dump/disassembly/decoded data" vs "inferred from names".
- State what could not be decoded, the exact error, and what would unblock it.
- Tech stack and SDK lists are one table, not a section per item.
