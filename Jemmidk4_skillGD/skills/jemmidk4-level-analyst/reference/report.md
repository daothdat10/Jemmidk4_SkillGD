# Report: clear for a producer, deep for a designer

Build ONE source: `<export>/<Game>_Design_Teardown.html`, a standalone page (doctype, head, inline CSS, charts as
inline SVG, screenshots as small embedded JPEGs from `shots/preview/` or cropped strips; keep it under 5 MB).
Generate it from a script (`make_report.py` in the scratchpad reading the CSV/JSON outputs) so numbers are never
retyped.

Publishing (when the user wants a link; skip it when they said not to): `Artifact` quickstart (intent "other"),
load `artifact-design` and `dataviz`, then publish a copy made by the same script with the document wrapper
removed (no doctype, `<html>`, `<head>`, `<body>` tags; keep `<title>`, `<style>` and the content), with
`levels.html` as a supporting file. Never publish anything that copies the target's branding as if it were theirs.

## Structure (in this order; every section opens with one bold "so what" sentence)

0. **Header**: game, package, version, pull date, engine. Coverage line: levels decoded/total, levels played
   on device (list), screens opened. Evidence legend: `data` `code` `play` `inferred`.
1. **One-screen summary**: 5–7 findings, one sentence each with a number; then "copy 3 / avoid 3".
2. **The game in one minute**: core loop in 4–6 steps, lose condition, session length.
3. **Level anatomy**: what a designer authors per level (fields), board/goal/constraints.
4. **Elements, boosters, assists**: tables from `elements.md`.
5. **Difficulty and pacing**: zoomable curve (see Charts), levers table, rhythm, relief, intro schedule,
   onboarding table L1–30, late-game template.
6. **Level by level**: the explorer (every level) + a table of key levels with the designer read: every
   onboarding level, every later first appearance, top spikes, one sample per later band (see DoD #2).
7. **Game feel**: juice matrix, tiers, why it works, copy list, juice switched off.
8. **Features and meta**: inventory table with status and unlock level.
9. **Economy and monetization**: currencies, sources/sinks, ads, IAP, balance model, pressure points, verdict.
10. **Takeaways**: copy / do better / avoid; each item names the evidence row. If the user has their own game,
    map each item to their system or file (read-only Explore agent on their repo).
11. **Evidence and caveats**: what was played, recorded, read; what could not be verified and why.
12. **Export folder** listing.

## Easy to follow

- Lead with the answer, then the table, then the detail. No section is prose only.
- One chart per question; label axes in level numbers; mark hard levels and first appearances.
- Screenshots and frame strips beside the rows they prove (crop, do not paste 80 full screens).
- Plain words: "slots" not "docks" unless the game says docks; define each element once.
- Every number comes from a script output or a config file you can name.

## Charts

**Every chart whose x axis is levels is a zoomable `levelchart`**: 500 bars in one 900 px width cannot be read,
and a designer needs to zoom into L41–70 to see the step. It is inline JS, no CDN, so it works in the standalone
file, the explorer and the Artifact. In `make_report.py`:

```python
sys.path.insert(0, r"<skill>/scripts"); import levelchart as lc
lc.reset()                                  # once per page: the next embed inlines the library
html = lc.embed({"x": "order", "category": {"field": "difficulty", "names": {"0": "normal", "1": "HARD", "2": "SUPER HARD"}},
    "panels": [{"type": "bar", "y": "buses", "label": "buses"},
               {"type": "line", "y": ["sim_win", "sim_win_8slots"], "names": ["6 slots", "8 slots"], "format": "pct", "min": 0, "max": 1},
               {"type": "bar", "y": "lanes", "label": "lanes", "height": 70}],
    "markers": [{"at": 51, "label": "size step"}] + lc.markers_from_difficulty("difficulty.csv"),
    "ranges": [{"from": 1, "to": 50, "label": "ramp"}], "presets": [[1, 30], [41, 70], [1, 100]],
    "tooltip": [{"y": "colours", "label": "colours"}], "link": "levels.html#L{x}"}, csv_path="levels_summary.csv")
```

- One panel per lever, each in its own unit, all on one shared zoom: the panels that answer "what changes on a
  hard level" and "where the curve stops" (bars coloured by the game's tier, the sim win rate as lines).
- Markers: every first appearance and the step; ranges: short spans only (onboarding, ramp; shading the whole
  plateau greys the chart); presets: L1–30, the step, L1–100. `link` is relative to the report, and the
  explorer sits beside it in the export folder.
- Map its tokens to the report's: `.lc{--lc-ink:var(--ink);--lc-ink2:...;--lc-grid:...;--lc-surface:...;--lc-font:...}`.
- Colour: list `names` in flag order and tiers take slots 1, 2, 3 (normal blue, first hard tier orange, next
  aqua; validated for colour-blind readers); line series default to other colours. A hue keeps one meaning in the whole report: if orange is HARD in the curve, nothing else is orange.
- Check it before publishing: screenshot the page (headless Edge `--screenshot`) at the default view, and a
  test copy with `"view": [41, 70]` in the spec: labels, markers and colours must read at both zooms.
- Small categorical charts (sim per band, IAP ladder, under ~30 bars) can stay plain inline SVG with hover.
  `difficulty.py` and `explorer.py` already write zoomable curves (`difficulty.html`, the top of `levels.html`);
  `levelchart.py --csv ... --bar col --line col --out x.html` gives a quick one for any column.

## Export folder

```
<export>/levels_summary.csv  difficulty.csv/.json/.svg/.html  sim.py + sim_results.csv (if measured)
<export>/levels.html         explorer (zoomable curve on top, levels.html#L51 opens a level)   notes.csv
<export>/feel/<clip>/        events.md (filled in), events_feel.csv, beats.csv, timeline.svg, sheets/
<export>/vocab/              vocab.md/.json
<export>/shots/  rec/        screenshots (+ preview/, shots.csv) and recordings referenced by the report
<export>/<Game>_Design_Teardown.html   README.md (what each file is, coverage, gaps, how to rebuild)
<export>/[<Game>] GDD.xlsx  [<Game>] Resource Order.xlsx  docs.json (their content; see design-docs.md)
```

README.md is part of the deliverable (the user asked for the export), not an unrequested doc. Recordings run
about 30 MB per minute: say the folder size in the README and which clips the report actually cites.
